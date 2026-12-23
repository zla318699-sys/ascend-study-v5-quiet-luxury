"""Mission Planner: the weekly plan, daily missions and earned achievements.

Plans are rebuilt from live evidence, so missed work simply appears again. Missions and achievements move only
when graded evidence arrives through an event; no endpoint can set their progress.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from datetime import date, datetime, time, timedelta
from typing import Any, cast
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert

from ascend_api.core.context import Ctx
from ascend_api.core.events import ConceptCompleted, EvidenceRecorded, ExamGraded, LabCompleted, MasteryChanged
from ascend_api.core.http import ApiError, refusal
from ascend_api.core.query import find_mine, mine, within
from ascend_api.core.reasons import Reason, ReasonCode, why
from ascend_api.modules.academic import service as academic
from ascend_api.modules.assessment import service as assessment
from ascend_api.modules.identity import service as identity
from ascend_api.modules.learning import service as learning
from ascend_api.modules.memory import service as memory

from . import engine, schemas
from .models import Achievement, Availability, Mission, PlanItem

RECALL_MILESTONES = (10, 25, 50, 100, 250, 500, 1000)
EXAM_BANDS = (60, 75, 90)


# ------------------------------------------------------------------ availability
def availability(ctx: Ctx) -> schemas.Availability:
    rows = ctx.db.scalars(mine(ctx, Availability).order_by(Availability.weekday, Availability.start_minute))
    names = schemas.AvailabilitySpan.model_fields
    return schemas.Availability(
        spans=[schemas.AvailabilitySpan(**{name: getattr(row, name) for name in names}) for row in rows]
    )


def replace_availability(ctx: Ctx, new: schemas.Availability) -> schemas.Availability:
    ctx.db.execute(
        delete(Availability).where(Availability.tenant_id == ctx.tenant_id, Availability.learner_id == ctx.member_id)
    )
    ctx.db.add_all(
        Availability(tenant_id=ctx.tenant_id, id=uuid.uuid4(), learner_id=ctx.member_id, **span.model_dump())
        for span in new.spans
    )
    ctx.db.flush()
    return availability(ctx)


# ------------------------------------------------------------------ what needs doing
def _needs(ctx: Ctx, today: date, days: int, moved: set[uuid.UUID]) -> list[engine.Need]:
    horizon = today + timedelta(days=days - 1)
    exams = {item.subject_id: item for item in assessment.exam_dates(ctx) if item.exam_on > today}
    known, concepts = learning.mastery(ctx), academic.concepts(ctx)
    ready = learning.ready_concepts(ctx, known)
    questions = assessment.concept_question_counts(ctx)
    needs: list[engine.Need] = []

    def deadline(subject_id: uuid.UUID, margin: int) -> date | None:
        exam = exams.get(subject_id)
        return max(today, exam.exam_on - timedelta(days=margin)) if exam else None

    def urgency(subject_id: uuid.UUID) -> tuple[float, list[Reason]]:
        exam = exams.get(subject_id)
        if exam is None:
            return 1.0, []
        left = (exam.exam_on - today).days
        soon = [why(ReasonCode.EXAM_SOON, days=left)] if left <= 21 else []
        return 0.85 + 0.15 * exam.priority, soon

    waiting: dict[tuple[uuid.UUID, date], int] = Counter()
    for item in memory.items(ctx):
        if item.due_on <= horizon:
            waiting[item.concept.subject_id, max(today, item.due_on)] += 1
    for (subject_id, day), count in waiting.items():
        factor, soon = urgency(subject_id)
        needs.append(
            engine.Need(
                "review",
                str(subject_id),
                min(30, max(10, 5 * -(-3 * count // 5))),
                factor * (1.5 + 0.1 * count),
                not_before=day,
                reasons=(why(ReasonCode.DUE_TODAY, count=count), *soon),
            )
        )

    order: dict[uuid.UUID, int] = defaultdict(int)
    for concept in concepts:
        if not questions.get(concept.id):
            continue
        view = known.get(concept.id)
        state = view.state if view else "unseen"
        factor, soon = urgency(concept.subject_id)
        extra = [why(ReasonCode.MOVED_FORWARD)] if concept.id in moved else []
        if state == "weak" and view:
            reasons = (why(ReasonCode.WEAK_CONCEPT, percent=round(100 * view.score)), *soon, *extra)
            limit = deadline(concept.subject_id, 2)
            needs.append(
                engine.Need(
                    "practice", str(concept.subject_id), 15, 1.6 * factor, str(concept.id), None, limit, reasons
                )
            )
        elif state in {"unseen", "learning"} and concept.id in ready:
            position = order[concept.subject_id]
            order[concept.subject_id] += 1
            reasons = (
                why(ReasonCode.PREREQUISITES_READY),
                *([why(ReasonCode.HIGH_YIELD)] if concept.importance >= 4 else []),
                *soon,
                *extra,
            )
            weight = factor * (0.6 + concept.importance / 5) / (1 + 0.25 * position)
            limit = deadline(concept.subject_id, 3)
            needs.append(
                engine.Need(
                    "learn", str(concept.subject_id), concept.minutes, weight, str(concept.id), None, limit, reasons
                )
            )
        if concept.lab_id and state in {"learning", "weak"}:
            needs.append(
                engine.Need(
                    "lab",
                    str(concept.subject_id),
                    15,
                    0.8 * factor,
                    str(concept.id),
                    reasons=(why(ReasonCode.LAB_AVAILABLE),),
                )
            )
    for subject_id, exam in exams.items():
        if exam.exam_on <= horizon + timedelta(days=7):
            start = max(today, exam.exam_on - timedelta(days=6))
            needs.append(
                engine.Need(
                    "exam",
                    str(subject_id),
                    30,
                    1.3,
                    None,
                    start,
                    exam.exam_on - timedelta(days=1),
                    (why(ReasonCode.EXAM_SOON, days=(exam.exam_on - today).days),),
                )
            )
    return needs


# ------------------------------------------------------------------ plan
def _items(ctx: Ctx, start: date, days: int) -> list[PlanItem]:
    end = start + timedelta(days=days)
    return list(
        ctx.db.scalars(
            mine(ctx, PlanItem)
            .where(PlanItem.plan_on >= start, PlanItem.plan_on < end)
            .order_by(PlanItem.plan_on, PlanItem.start_minute)
        )
    )


def _item_views(ctx: Ctx, rows: Sequence[PlanItem]) -> list[schemas.PlanItemView]:
    subjects = academic.subject_titles(ctx)
    titles = {i.id: i.title for i in academic.concepts(ctx, ids={row.concept_id for row in rows if row.concept_id})}
    return [
        schemas.PlanItemView(
            id=row.id,
            plan_on=row.plan_on,
            start_minute=row.start_minute,
            minutes=row.minutes,
            kind=cast(schemas.PlanKind, row.kind),
            subject_id=row.subject_id,
            subject_title=subjects.get(row.subject_id) if row.subject_id else None,
            concept_id=row.concept_id,
            concept_title=titles.get(row.concept_id) if row.concept_id else None,
            reasons=[Reason.model_validate(item) for item in row.reasons],
            status=cast(Any, row.status),
            pinned=row.pinned,
        )
        for row in rows
    ]


def plan(ctx: Ctx, start: date | None, days: int, overload_minutes: int = 0) -> schemas.Plan:
    today = identity.local_today(ctx)
    first = start or today
    grouped: dict[date, list[schemas.PlanItemView]] = defaultdict(list)
    for item in _item_views(ctx, _items(ctx, first, days)):
        grouped[item.plan_on].append(item)
    study = select(func.count()).where(
        Availability.tenant_id == ctx.tenant_id, Availability.learner_id == ctx.member_id, Availability.kind == "study"
    )
    return schemas.Plan(
        today=today,
        days=[
            schemas.PlanDay(
                on=day,
                items=grouped[day],
                study_minutes=sum(item.minutes for item in grouped[day] if item.kind != "break"),
            )
            for day in (first + timedelta(days=offset) for offset in range(days))
        ],
        needs_availability=not ctx.db.scalar(study),
        overload_minutes=overload_minutes,
    )


def has_plan(ctx: Ctx, today: date) -> bool:
    ahead = select(func.count()).where(
        PlanItem.tenant_id == ctx.tenant_id,
        PlanItem.learner_id == ctx.member_id,
        PlanItem.plan_on >= today,
        PlanItem.status == "planned",
    )
    return bool(ctx.db.scalar(ahead))


def generate(ctx: Ctx, days: int) -> schemas.Plan:
    settings = identity.preferences(ctx)
    local = ctx.now.astimezone(ZoneInfo(settings.time_zone))
    today = local.date()
    spans = [
        engine.Span(row.weekday, row.start_minute, row.end_minute, cast(Any, row.kind), cast(Any, row.energy))
        for row in ctx.db.scalars(mine(ctx, Availability))
    ]
    # What was planned earlier and never happened moves forward quietly.
    overdue = ctx.db.scalars(mine(ctx, PlanItem).where(PlanItem.plan_on < today, PlanItem.status == "planned")).all()
    moved = {row.concept_id for row in overdue if row.concept_id}
    for row in overdue:
        row.status = "skipped"
    kept, end = [], today + timedelta(days=days)
    for row in _items(ctx, today, days):
        if row.status == "planned" and not row.pinned:
            ctx.db.delete(row)
        elif row.status != "skipped":
            kept.append(row)
    ctx.db.flush()
    fixed = [engine.Fixed(row.plan_on, row.start_minute, row.minutes, cast(Any, row.kind)) for row in kept]
    if elapsed := local.hour * 60 + local.minute:
        fixed.append(engine.Fixed(today, 0, elapsed, "break"))
    done = {(row.kind, row.concept_id) for row in kept if row.concept_id}
    needs = [
        need
        for need in _needs(ctx, today, days, moved)
        if not need.concept or (need.kind, uuid.UUID(need.concept)) not in done
    ]
    limits = engine.Limits(settings.daily_minutes, settings.session_minutes, settings.break_minutes)
    slots = engine.plan(today, days, spans, needs, limits, fixed)
    ctx.db.add_all(
        PlanItem(
            tenant_id=ctx.tenant_id,
            id=uuid.uuid4(),
            learner_id=ctx.member_id,
            plan_on=slot.day,
            start_minute=slot.start,
            minutes=slot.minutes,
            kind=slot.kind,
            subject_id=uuid.UUID(slot.subject) if slot.subject else None,
            concept_id=uuid.UUID(slot.concept) if slot.concept else None,
            reasons=[reason.model_dump(mode="json") for reason in slot.reasons],
            status="planned",
            pinned=False,
        )
        for slot in slots
        if slot.day < end
    )
    ctx.db.flush()
    return plan(ctx, today, days, engine.overload(needs, slots))


def edit_item(ctx: Ctx, item_id: uuid.UUID, change: schemas.PlanItemUpdate) -> schemas.PlanItemView:
    row = find_mine(ctx, PlanItem, item_id, lock=True)
    values = change.model_dump(exclude_unset=True)
    if any(value is None for value in values.values()):
        raise refusal("item", "missing")
    if {"plan_on", "start_minute", "minutes"} & values.keys():
        values.setdefault("pinned", True)  # a slot the learner moved by hand survives the next rebuild
    for name, value in values.items():
        setattr(row, name, value)
    if row.start_minute + row.minutes > 1440 or (row.plan_on < identity.local_today(ctx) and "plan_on" in values):
        raise refusal("start_minute", "outside_day")
    if "status" in values:
        row.completed_at = ctx.now if row.status == "done" else None
    overlap = mine(ctx, PlanItem).where(
        PlanItem.plan_on == row.plan_on,
        PlanItem.id != row.id,
        PlanItem.status == "planned",
        PlanItem.kind != "break",
        PlanItem.start_minute < row.start_minute + row.minutes,
        PlanItem.start_minute + PlanItem.minutes > row.start_minute,
    )
    if "pinned" in values and row.status == "planned" and ctx.db.scalars(overlap).first():
        raise ApiError("schedule_conflict")
    ctx.db.flush()
    return _item_views(ctx, [row])[0]


def _complete_items(ctx: Ctx, kind: str, *, subject_id: uuid.UUID, concept_id: uuid.UUID | None = None) -> None:
    """The matching slot of today is ticked by the work itself."""
    statement = update(PlanItem).where(
        PlanItem.tenant_id == ctx.tenant_id,
        PlanItem.learner_id == ctx.member_id,
        PlanItem.plan_on == identity.local_today(ctx),
        PlanItem.kind == kind,
        PlanItem.status == "planned",
        PlanItem.subject_id == subject_id,
    )
    if concept_id:
        statement = statement.where(PlanItem.concept_id == concept_id)
    ctx.db.execute(statement.values(status="done", completed_at=ctx.now))


# ------------------------------------------------------------------ missions
def missions(ctx: Ctx) -> schemas.Missions:
    today = identity.local_today(ctx)
    rows = list(ctx.db.scalars(mine(ctx, Mission).where(Mission.mission_on == today).order_by(Mission.slot)))
    if not rows:
        _issue_missions(ctx, today)
        rows = list(ctx.db.scalars(mine(ctx, Mission).where(Mission.mission_on == today).order_by(Mission.slot)))
    titles = {i.id: i.title for i in academic.concepts(ctx, ids={row.concept_id for row in rows if row.concept_id})}
    return schemas.Missions(
        on=today,
        items=[
            schemas.MissionView(
                id=row.id,
                slot=row.slot,
                kind=cast(schemas.MissionKind, row.kind),
                subject_id=row.subject_id,
                concept_id=row.concept_id,
                concept_title=titles.get(row.concept_id) if row.concept_id else None,
                target=row.target,
                progress=row.progress,
                reasons=[Reason.model_validate(item) for item in row.reasons],
                completed_at=row.completed_at,
            )
            for row in rows
        ],
    )


def next_concept(ctx: Ctx) -> tuple[uuid.UUID, uuid.UUID, list[Reason]] | None:
    """(concept, subject, reasons) of the most useful thing to understand next."""
    needs = [need for need in _needs(ctx, identity.local_today(ctx), 1, set()) if need.kind == "learn" and need.concept]
    if not needs:
        return None
    best = max(needs, key=lambda need: (need.weight, need.concept or ""))
    return uuid.UUID(cast(str, best.concept)), uuid.UUID(best.subject), list(best.reasons)


def _issue_missions(ctx: Ctx, today: date) -> None:
    issued: list[dict[str, Any]] = []
    if following := next_concept(ctx):
        concept_id, subject_id, reasons = following
        issued.append(
            {"kind": "understand", "concept_id": concept_id, "subject_id": subject_id, "target": 1, "reasons": reasons}
        )
    due = len(memory.due(ctx))
    reasons = [why(ReasonCode.DUE_TODAY, count=due)] if due else [why(ReasonCode.INTERLEAVED)]
    issued.append({"kind": "recall", "target": min(8, max(3, due)), "reasons": reasons})
    trouble = learning.mistakes(ctx).items
    if trouble:
        worst = trouble[0]
        issued.append(
            {
                "kind": "repair",
                "concept_id": worst.concept_id,
                "subject_id": worst.subject_id,
                "target": 2,
                "reasons": [why(ReasonCode.WRONG_AGAIN, times=worst.occurrences)],
            }
        )
    else:
        issued.append({"kind": "apply", "target": 1, "reasons": [why(ReasonCode.LAB_AVAILABLE)]})
    for slot, mission in enumerate(issued, 1):
        body = {**mission, "reasons": [reason.model_dump(mode="json") for reason in mission["reasons"]]}
        ctx.db.execute(
            insert(Mission)
            .values(
                tenant_id=ctx.tenant_id,
                id=uuid.uuid4(),
                learner_id=ctx.member_id,
                mission_on=today,
                slot=slot,
                progress=0,
                created_at=ctx.now,
                **body,
            )
            .on_conflict_do_nothing()
        )


def _advance_missions(
    ctx: Ctx, kinds: Iterable[str], at: datetime, *, concept_id: uuid.UUID | None = None, by: int = 1
) -> None:
    rows = ctx.db.scalars(
        mine(ctx, Mission)
        .where(
            Mission.mission_on == identity.local_today(ctx),
            Mission.kind.in_(list(kinds)),
            Mission.completed_at.is_(None),
            Mission.created_at <= at,
        )
        .with_for_update()
    )
    for row in rows:
        if row.concept_id and row.concept_id != concept_id:
            continue
        row.progress = min(row.target, row.progress + by)
        if row.progress == row.target:
            row.completed_at = ctx.now
    ctx.db.flush()


# ------------------------------------------------------------------ achievements
def _award(
    ctx: Ctx,
    kind: schemas.AchievementKind,
    code: str,
    evidence: dict[str, Any],
    *,
    subject_id: uuid.UUID | None = None,
    concept_id: uuid.UUID | None = None,
) -> None:
    ctx.db.execute(
        insert(Achievement)
        .values(
            tenant_id=ctx.tenant_id,
            id=uuid.uuid4(),
            learner_id=ctx.member_id,
            kind=kind,
            code=code,
            subject_id=subject_id,
            concept_id=concept_id,
            evidence=evidence,
            earned_at=ctx.now,
        )
        .on_conflict_do_nothing()
    )


def achievements(ctx: Ctx, learner_id: uuid.UUID | None = None) -> schemas.Achievements:
    rows = ctx.db.scalars(
        within(ctx, Achievement)
        .where(Achievement.learner_id == (learner_id or ctx.member_id))
        .order_by(Achievement.earned_at.desc(), Achievement.code)
    ).all()
    subjects = academic.subject_titles(ctx)
    titles = {i.id: i.title for i in academic.concepts(ctx, ids={row.concept_id for row in rows if row.concept_id})}
    return schemas.Achievements(
        items=[
            schemas.AchievementView(
                id=row.id,
                kind=cast(schemas.AchievementKind, row.kind),
                code=row.code,
                subject_id=row.subject_id,
                concept_id=row.concept_id,
                title=titles.get(row.concept_id)
                if row.concept_id
                else (subjects.get(row.subject_id) if row.subject_id else None),
                evidence=row.evidence,
                earned_at=row.earned_at,
            )
            for row in rows
        ]
    )


# ------------------------------------------------------------------ events
def on_evidence(ctx: Ctx, event: EvidenceRecorded) -> None:
    if event.origin == "exam" and event.at < ctx.now - timedelta(days=1):
        return  # a teacher graded an old answer: it changes mastery, not today's missions
    if event.result == "correct":
        _advance_missions(ctx, ("recall",), event.at)
        _advance_missions(ctx, ("repair",), event.at, concept_id=event.concept_id)
        total = sum(
            1
            for fact in learning.attempt_facts(ctx, datetime.min.replace(tzinfo=ctx.now.tzinfo))
            if fact.result == "correct"
        )
        if total in RECALL_MILESTONES:
            _award(ctx, "milestone", f"milestone:recall-{total}", {"correct": total})
    if event.origin == "practice":
        zone = ZoneInfo(identity.preferences(ctx).time_zone)
        midnight = datetime.combine(identity.local_today(ctx), time.min, zone)
        done = sum(1 for fact in learning.attempt_facts(ctx, midnight) if fact.concept_id == event.concept_id)
        if done >= 3:
            _complete_items(ctx, "practice", subject_id=event.subject_id, concept_id=event.concept_id)
    if not any(item.concept.subject_id == event.subject_id for item in memory.due(ctx)):
        _complete_items(ctx, "review", subject_id=event.subject_id)


def on_completed(ctx: Ctx, event: ConceptCompleted) -> None:
    _advance_missions(ctx, ("understand",), event.at, concept_id=event.concept_id)
    _complete_items(ctx, "learn", subject_id=event.subject_id, concept_id=event.concept_id)


def on_mastery(ctx: Ctx, event: MasteryChanged) -> None:
    if event.after != "mastered":
        return
    concept = academic.concept(ctx, event.concept_id)
    known = learning.mastery(ctx)
    view = known[event.concept_id]
    proof = {"correct": view.correct, "days": view.distinct_days, "score": view.score}
    _award(ctx, "crystal", f"crystal:{concept.code}", proof, subject_id=event.subject_id, concept_id=event.concept_id)
    outline = academic.outline(ctx, event.subject_id)
    mastered = {concept_id for concept_id, item in known.items() if item.state == "mastered"}
    for chapter in outline.chapters:
        inside = {item.id for item in chapter.concepts}
        if event.concept_id in inside and inside <= mastered:
            details = {"chapter": chapter.title.ar, "concepts": len(inside)}
            _award(ctx, "collection", f"collection:{chapter.id}", details, subject_id=event.subject_id)
    whole = {item.id for chapter in outline.chapters for item in chapter.concepts}
    if whole and whole <= mastered:
        _award(ctx, "summit", f"summit:{outline.subject.code}", {"concepts": len(whole)}, subject_id=event.subject_id)


def on_exam(ctx: Ctx, event: ExamGraded) -> None:
    _complete_items(ctx, "exam", subject_id=event.subject_id)
    for band in EXAM_BANDS:
        if event.percent >= band:
            code = f"record:{event.subject_id}:{band}"
            _award(ctx, "record", code, {"percent": event.percent, "band": band}, subject_id=event.subject_id)


def on_lab(ctx: Ctx, event: LabCompleted) -> None:
    if event.predictions_total == 0:
        return  # watching an animation is not applying anything
    _advance_missions(ctx, ("apply",), event.at)
    proof = {
        "scenario": event.scenario_id,
        "predictions": event.predictions_total,
        "correct": event.predictions_correct,
    }
    _award(ctx, "badge", f"badge:lab-{event.lab_id}", proof)
    for subject in academic.subjects(ctx):
        if subject.lab_id == event.lab_id:
            _complete_items(ctx, "lab", subject_id=subject.id)
