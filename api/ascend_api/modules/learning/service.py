"""Learning: evidence, mastery, Mistake DNA and the guided session.

Every claim about knowledge comes from recall_attempts, which only this module writes. The attempt row is stored
before the answer key is read; the database will not return the key in any other order.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any, cast
from zoneinfo import ZoneInfo

from pydantic import TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from ascend_api.core.context import Ctx
from ascend_api.core.events import ConceptCompleted, EvidenceRecorded, ExamAnswerGraded, MasteryChanged, Origin, Result
from ascend_api.core.http import ApiError
from ascend_api.core.query import find_mine, mine, within
from ascend_api.core.reasons import Reason, ReasonCode, why
from ascend_api.modules.academic import service as academic
from ascend_api.modules.academic.schemas import ConceptBrief, ConceptLink, ExplanationView
from ascend_api.modules.assessment import service as assessment
from ascend_api.modules.assessment.schemas import Answer, FeedbackView, PracticeAnswer, QuestionView
from ascend_api.modules.identity import service as identity

from . import machine, schemas
from .diagnosis import APPLIED_KINDS, REMEDIES, MistakeKind, Symptoms, suspects
from .mastery import UNSEEN, Evidence, Mastery, State, assess, remaining_for_mastery
from .models import MasteryState, Mistake, RecallAttempt, StudySession

ANSWER: TypeAdapter[Answer] = TypeAdapter(Answer)
RETEACH = ("alternate", "analogy", "mnemonic")
IDLE = timedelta(minutes=15)
OPEN = ("suspected", "confirmed")
RESOLVED_AFTER = 2


# ------------------------------------------------------------------ recording evidence
@dataclass(frozen=True, slots=True)
class Outcome:
    attempt: RecallAttempt
    graded: assessment.Graded


def record_answer(
    ctx: Ctx, question_id: uuid.UUID, sent: PracticeAnswer, origin: Origin, session_id: uuid.UUID | None = None
) -> Outcome:
    """Store, grade, announce. Repeating the same idempotency key returns the first outcome unchanged."""
    known = mine(ctx, RecallAttempt).where(RecallAttempt.idempotency_key == sent.idempotency_key)
    if row := ctx.db.scalars(known).one_or_none():
        if row.question_id != question_id:
            raise ApiError("conflict")
        return Outcome(row, assessment.grade_answer(ctx, question_id, ANSWER.validate_python(row.answer)))
    if assessment.has_running_exam(ctx):
        raise ApiError("exam_in_progress")
    asked = assessment.question(ctx, question_id)
    row = RecallAttempt(
        tenant_id=ctx.tenant_id,
        id=uuid.uuid4(),
        learner_id=ctx.member_id,
        question_id=question_id,
        concept_id=asked.concept_id,
        subject_id=asked.subject_id,
        session_id=session_id,
        origin=origin,
        answer=sent.answer.model_dump(mode="json"),
        confidence=sent.confidence,
        response_ms=sent.response_ms,
        difficulty=asked.difficulty,
        wording_flagged=sent.wording_flagged,
        idempotency_key=sent.idempotency_key,
        at=ctx.now,
    )
    ctx.db.add(row)
    try:
        ctx.db.flush()
    except IntegrityError as error:  # the same tap arrived twice at once; the client retries and gets the outcome
        raise ApiError("conflict") from error
    graded = assessment.grade_answer(ctx, question_id, sent.answer)
    _finish(ctx, row, graded.grade.result, graded.grade.score, graded.grade.tags, graded.grade.note)
    _announce(ctx, row, asked.payload.kind, asked.expected_seconds * 1000)
    return Outcome(row, graded)


def _finish(ctx: Ctx, row: RecallAttempt, result: Result, score: float, tags: Iterable[str], note: str | None) -> None:
    row.result, row.score = result, score
    row.feedback = {"tags": list(tags), "note": note}
    ctx.db.flush()


def _announce(ctx: Ctx, row: RecallAttempt, kind: str, expected_ms: int) -> None:
    ctx.app.bus.publish(
        ctx,
        EvidenceRecorded(
            attempt_id=row.id,
            learner_id=row.learner_id,
            question_id=row.question_id,
            concept_id=row.concept_id,
            subject_id=row.subject_id,
            origin=cast(Origin, row.origin),
            result=cast(Result, row.result),
            score=row.score or 0,
            difficulty=row.difficulty,
            confidence=row.confidence,
            response_ms=row.response_ms,
            expected_ms=expected_ms,
            at=row.at,
            question_kind=kind,
            error_tags=tuple((row.feedback or {}).get("tags", [])),
            wording_flagged=row.wording_flagged,
        ),
    )


def on_exam_answer(ctx: Ctx, event: ExamAnswerGraded) -> None:
    row = RecallAttempt(
        tenant_id=ctx.tenant_id,
        id=uuid.uuid4(),
        learner_id=ctx.member_id,
        question_id=event.question_id,
        concept_id=event.concept_id,
        subject_id=event.subject_id,
        exam_attempt_id=event.exam_attempt_id,
        origin="exam",
        answer=event.answer,
        confidence=event.confidence,
        difficulty=event.difficulty,
        idempotency_key=f"exam-{event.exam_attempt_id.hex}-{event.question_id.hex}",
        wording_flagged=False,
        at=event.at,
    )
    ctx.db.add(row)
    _finish(ctx, row, event.result, event.score, event.tags, None)
    _announce(ctx, row, event.question_kind, event.expected_ms)


def catch_up(ctx: Ctx) -> None:
    """Bring in what happened while the learner was away: exams that timed out and answers a teacher graded."""
    assessment.close_overdue(ctx)
    waiting = {
        (row.exam_attempt_id, row.question_id): row
        for row in ctx.db.scalars(
            mine(ctx, RecallAttempt).where(RecallAttempt.origin == "exam", RecallAttempt.result == "needs_review")
        )
        if row.exam_attempt_id
    }
    for grade in assessment.human_grades(ctx, waiting):
        row = waiting[grade.exam_attempt_id, grade.question_id]
        asked = assessment.question(ctx, row.question_id)
        _finish(ctx, row, grade.result, grade.score, (row.feedback or {}).get("tags", []), "graded_by_teacher")
        _announce(ctx, row, asked.payload.kind, asked.expected_seconds * 1000)


# ------------------------------------------------------------------ mastery
def on_evidence(ctx: Ctx, event: EvidenceRecorded) -> None:
    if event.result == "needs_review":
        return
    _track_mistakes(ctx, event)
    _update_mastery(ctx, event)


def _state(row: MasteryState | None) -> Mastery:
    if row is None:
        return UNSEEN
    return Mastery(
        cast(State, row.state),
        row.score,
        row.attempts,
        row.correct,
        row.distinct_days,
        cast(Result, row.last_result),
        row.last_attempt_at,
    )


def _update_mastery(ctx: Ctx, event: EvidenceRecorded) -> None:
    zone = ZoneInfo(identity.preferences(ctx).time_zone)
    history = [
        Evidence(
            cast(Result, row.result),
            row.score or 0,
            row.difficulty,
            cast(Origin, row.origin),
            row.at,
            row.at.astimezone(zone).date(),
        )
        for row in ctx.db.scalars(
            mine(ctx, RecallAttempt)
            .where(RecallAttempt.concept_id == event.concept_id, RecallAttempt.result.is_not(None))
            .order_by(RecallAttempt.at, RecallAttempt.created_at)
        )
    ]
    known = ctx.db.scalars(mine(ctx, MasteryState).where(MasteryState.concept_id == event.concept_id)).one_or_none()
    before = _state(known)
    blocked = ctx.db.scalar(
        select(func.count()).where(
            Mistake.tenant_id == ctx.tenant_id,
            Mistake.learner_id == ctx.member_id,
            Mistake.concept_id == event.concept_id,
            Mistake.status.in_(OPEN),
            Mistake.occurrences >= 2,
        )
    )
    after = assess(history, was_mastered=bool(known and known.mastered_at), blocked=bool(blocked))
    if after.state == "unseen":
        return
    mastered_at = known.mastered_at if known else None
    values = {
        "state": after.state,
        "score": after.score,
        "attempts": after.attempts,
        "correct": after.correct,
        "distinct_days": after.distinct_days,
        "last_result": after.last_result,
        "last_attempt_at": after.last_attempt_at,
        "mastered_at": mastered_at or (event.at if after.state == "mastered" else None),
        "updated_at": ctx.now,
    }
    ctx.db.execute(
        insert(MasteryState)
        .values(
            tenant_id=ctx.tenant_id,
            id=uuid.uuid4(),
            learner_id=ctx.member_id,
            concept_id=event.concept_id,
            subject_id=event.subject_id,
            **values,
        )
        .on_conflict_do_update(index_elements=["tenant_id", "learner_id", "concept_id"], set_=values)
    )
    if known:
        ctx.db.refresh(known)
    if before.state != after.state:
        ctx.app.bus.publish(
            ctx,
            MasteryChanged(
                event.learner_id,
                event.concept_id,
                event.subject_id,
                before.state,
                after.state,
                after.score,
                event.at,
            ),
        )


def _mastery_view(concept_id: uuid.UUID, row: MasteryState | None) -> schemas.MasteryView:
    value = _state(row)
    return schemas.MasteryView(
        concept_id=concept_id,
        state=value.state,
        score=value.score,
        attempts=value.attempts,
        correct=value.correct,
        distinct_days=value.distinct_days,
        last_attempt_at=value.last_attempt_at,
        mastered_at=row.mastered_at if row else None,
        missing=remaining_for_mastery(value),
    )


def mastery(ctx: Ctx, learner_id: uuid.UUID | None = None) -> dict[uuid.UUID, schemas.MasteryView]:
    """Only concepts with evidence. Row security decides whose progress a teacher may read."""
    rows = ctx.db.scalars(within(ctx, MasteryState).where(MasteryState.learner_id == (learner_id or ctx.member_id)))
    return {row.concept_id: _mastery_view(row.concept_id, row) for row in rows}


def concept_mastery(ctx: Ctx, concept_id: uuid.UUID) -> schemas.MasteryView:
    row = ctx.db.scalars(mine(ctx, MasteryState).where(MasteryState.concept_id == concept_id)).one_or_none()
    return _mastery_view(concept_id, row)


def world_stage(mastered: int, total: int) -> int:
    """0 before the first verified concept, 4 only when every concept of the subject is mastered."""
    return 0 if not mastered or not total else 1 + (3 * mastered) // total


def progress(ctx: Ctx, learner_id: uuid.UUID | None = None) -> list[schemas.SubjectProgress]:
    who = learner_id or ctx.member_id
    known = mastery(ctx, who)
    states: dict[uuid.UUID, Counter[str]] = defaultdict(Counter)
    for concept in academic.concepts(ctx):
        states[concept.subject_id][known[concept.id].state if concept.id in known else "unseen"] += 1
    recent: dict[uuid.UUID, list[str]] = defaultdict(list)
    rows = ctx.db.execute(
        select(RecallAttempt.subject_id, RecallAttempt.result)
        .where(
            RecallAttempt.tenant_id == ctx.tenant_id,
            RecallAttempt.learner_id == who,
            RecallAttempt.result.in_(["correct", "partial", "incorrect"]),
        )
        .order_by(RecallAttempt.at.desc())
    )
    for subject_id, outcome in rows:
        recent[subject_id].append(outcome or "")
    result = []
    for subject in academic.subjects(ctx):
        count, last = states[subject.id], recent[subject.id][:40]
        total = sum(count.values())
        result.append(
            schemas.SubjectProgress(
                subject_id=subject.id,
                code=subject.code,
                title=subject.title,
                summary=subject.summary,
                lab_id=subject.lab_id,
                total=total,
                mastered=count["mastered"],
                review=count["review"],
                learning=count["learning"],
                weak=count["weak"],
                unseen=count["unseen"],
                stage=world_stage(count["mastered"], total),
                accuracy=round(last.count("correct") / len(last), 3) if last else None,
                attempts=len(recent[subject.id]),
            )
        )
    return result


def ready_concepts(ctx: Ctx, known: dict[uuid.UUID, schemas.MasteryView]) -> set[uuid.UUID]:
    """Concepts whose prerequisites the learner has shown to hold, now or before."""
    missing = {
        edge.to_id
        for edge in academic.edges(ctx)
        if edge.kind == "prerequisite"
        and not ((view := known.get(edge.from_id)) and (view.mastered_at or view.score >= 0.6))
    }
    return {concept.id for concept in academic.concepts(ctx)} - missing


def universe(ctx: Ctx) -> schemas.Universe:
    known = mastery(ctx)
    ready = ready_concepts(ctx, known)
    return schemas.Universe(
        subjects=progress(ctx),
        nodes=[
            schemas.UniverseNode(
                **concept.model_dump(),
                mastery=known.get(concept.id) or _mastery_view(concept.id, None),
                ready=concept.id in ready,
            )
            for concept in academic.concepts(ctx)
        ],
        edges=[
            schemas.UniverseEdge(
                from_id=edge.from_id,
                to_id=edge.to_id,
                kind="prerequisite" if edge.kind == "prerequisite" else "related",
                reason=edge.reason,
            )
            for edge in academic.edges(ctx)
        ],
    )


# ------------------------------------------------------------------ mistake DNA
def _symptoms(ctx: Ctx, event: EvidenceRecorded, wrong_before: int) -> Symptoms:
    zone = ZoneInfo(identity.preferences(ctx).time_zone)
    earlier = ctx.db.execute(
        select(RecallAttempt.result, RecallAttempt.at, RecallAttempt.question_id)
        .where(
            RecallAttempt.tenant_id == ctx.tenant_id,
            RecallAttempt.learner_id == ctx.member_id,
            RecallAttempt.concept_id == event.concept_id,
            RecallAttempt.id != event.attempt_id,
            RecallAttempt.result.in_(["correct", "partial", "incorrect"]),
            RecallAttempt.at <= event.at,
        )
        .order_by(RecallAttempt.at)
    ).all()
    right = [row.at for row in earlier if row.result == "correct"]
    today = event.at.astimezone(zone).date()
    applied = {row.id for row in assessment.bank(ctx, concept_ids=[event.concept_id]) if row.kind in APPLIED_KINDS} | (
        {event.question_id} if event.question_kind in APPLIED_KINDS else set()
    )
    recall = [row.result == "correct" for row in earlier if row.question_id not in applied]
    needed = academic.prerequisites(ctx, event.concept_id)
    known = mastery(ctx) if needed else {}
    weak = [item for item in needed if item in known and known[item].state == "weak"]
    names = [item.title.ar for item in academic.concepts(ctx, ids=weak)] if weak else []
    return Symptoms(
        result=event.result,
        question_kind=event.question_kind,
        tags=event.error_tags,
        confidence=event.confidence,
        response_ms=event.response_ms,
        expected_ms=event.expected_ms,
        wording_flagged=event.wording_flagged,
        correct_before=len(right),
        days_since_correct=(today - right[-1].astimezone(zone).date()).days if right else None,
        wrong_before=wrong_before,
        recall_accuracy=sum(recall) / len(recall) if recall else None,
        weak_prerequisites=names,
    )


def _track_mistakes(ctx: Ctx, event: EvidenceRecorded) -> None:
    open_ones = ctx.db.scalars(mine(ctx, Mistake).where(Mistake.concept_id == event.concept_id).with_for_update()).all()
    if event.result == "correct":
        for row in open_ones:
            if row.status in OPEN:
                row.correct_since += 1
                row.updated_at = ctx.now
                if row.correct_since >= RESOLVED_AFTER:
                    row.status, row.resolved_at = "resolved", ctx.now
        ctx.db.flush()
        return
    known = next((row for row in open_ones if row.question_id == event.question_id), None)
    found = suspects(_symptoms(ctx, event, known.occurrences if known else 0))
    body = [
        {
            "kind": item.kind,
            "weight": item.weight,
            "reasons": [reason.model_dump(mode="json") for reason in item.reasons],
            "detail": item.detail,
        }
        for item in found
    ]
    if known is None:
        ctx.db.add(
            Mistake(
                tenant_id=ctx.tenant_id,
                id=uuid.uuid4(),
                learner_id=ctx.member_id,
                concept_id=event.concept_id,
                subject_id=event.subject_id,
                question_id=event.question_id,
                last_attempt_id=event.attempt_id,
                suspects=body,
                status="suspected",
                occurrences=1,
                correct_since=0,
                updated_at=ctx.now,
            )
        )
    else:
        known.suspects, known.last_attempt_id, known.updated_at = body, event.attempt_id, ctx.now
        known.occurrences, known.correct_since, known.resolved_at = known.occurrences + 1, 0, None
        # A new failure after the remedy means the earlier diagnosis needs another look.
        known.status, known.confirmed_kind = "suspected", None
    ctx.db.flush()


def _mistake_views(ctx: Ctx, rows: list[Mistake]) -> list[schemas.MistakeView]:
    asked = assessment.questions(ctx, {row.question_id for row in rows})
    return [
        schemas.MistakeView(
            id=row.id,
            concept_id=row.concept_id,
            concept_title=asked[row.question_id].concept_title,
            subject_id=row.subject_id,
            question=asked[row.question_id],
            suspects=[schemas.SuspectView.model_validate(item) for item in row.suspects],
            confirmed_kind=cast(MistakeKind | None, row.confirmed_kind),
            status=cast(Any, row.status),
            occurrences=row.occurrences,
            correct_since=row.correct_since,
            learner_note=row.learner_note,
            remedy=list(REMEDIES[cast(MistakeKind, row.confirmed_kind)]) if row.confirmed_kind else [],
            updated_at=row.updated_at,
        )
        for row in rows
        if row.question_id in asked
    ]


def mistakes(ctx: Ctx, subject_id: uuid.UUID | None = None, *, include_resolved: bool = False) -> schemas.Mistakes:
    query = mine(ctx, Mistake)
    if subject_id:
        query = query.where(Mistake.subject_id == subject_id)
    rows = list(ctx.db.scalars(query.order_by(Mistake.occurrences.desc(), Mistake.updated_at.desc())))
    open_rows = [row for row in rows if row.status in OPEN]
    kinds = Counter(cast(MistakeKind, row.confirmed_kind or row.suspects[0]["kind"]) for row in open_rows)
    shown = rows if include_resolved else open_rows
    return schemas.Mistakes(items=_mistake_views(ctx, shown[:60]), open_count=len(open_rows), by_kind=dict(kinds))


def confirm_mistake(ctx: Ctx, mistake_id: uuid.UUID, choice: schemas.MistakeConfirmation) -> schemas.MistakeView:
    """The learner's word is final: they may confirm a suspicion or name a cause the rules did not suggest."""
    row = find_mine(ctx, Mistake, mistake_id, lock=True)
    if row.status == "resolved":
        raise ApiError("conflict")
    row.confirmed_kind, row.status, row.learner_note = choice.kind, "confirmed", choice.note
    row.updated_at = ctx.now
    ctx.db.flush()
    return _mistake_views(ctx, [row])[0]


def open_occurrences(ctx: Ctx, concept_id: uuid.UUID) -> int:
    """How often the most stubborn open mistake of this concept has come back."""
    query = select(func.max(Mistake.occurrences)).where(
        Mistake.tenant_id == ctx.tenant_id,
        Mistake.learner_id == ctx.member_id,
        Mistake.concept_id == concept_id,
        Mistake.status.in_(OPEN),
    )
    return ctx.db.scalar(query) or 0


def _mistake_for(ctx: Ctx, question_id: uuid.UUID) -> schemas.MistakeView | None:
    row = ctx.db.scalars(
        mine(ctx, Mistake).where(Mistake.question_id == question_id, Mistake.status.in_(OPEN))
    ).one_or_none()
    return _mistake_views(ctx, [row])[0] if row else None


# ------------------------------------------------------------------ practice
def practise(ctx: Ctx, question_id: uuid.UUID, sent: PracticeAnswer, origin: Origin) -> schemas.PracticeOutcome:
    outcome = record_answer(ctx, question_id, sent, origin)
    correct = outcome.graded.grade.result in {"correct", "needs_review"}
    return schemas.PracticeOutcome(
        feedback=assessment.feedback(ctx, outcome.graded, outcome.attempt.id),
        mistake=None if correct else _mistake_for(ctx, question_id),
        mastery=concept_mastery(ctx, outcome.attempt.concept_id),
    )


def _seen(ctx: Ctx, concept_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, datetime]:
    rows = ctx.db.execute(
        select(RecallAttempt.question_id, func.max(RecallAttempt.at))
        .where(
            RecallAttempt.tenant_id == ctx.tenant_id,
            RecallAttempt.learner_id == ctx.member_id,
            RecallAttempt.concept_id.in_(set(concept_ids)),
        )
        .group_by(RecallAttempt.question_id)
    )
    return dict(rows.all())


def pick_question(ctx: Ctx, concept_id: uuid.UUID) -> uuid.UUID | None:
    return next(iter(assessment.pick(ctx, concept_id, 1, _seen(ctx, [concept_id]))), None)


def next_question(ctx: Ctx, subject_id: uuid.UUID | None, concept_id: uuid.UUID | None) -> schemas.NextQuestion:
    """Mixed practice: weak concepts first, then ones under study, never the concept that was asked just now."""
    if concept_id:
        chosen = pick_question(ctx, concept_id)
        return schemas.NextQuestion(question=assessment.question(ctx, chosen) if chosen else None, reasons=[])
    known = mastery(ctx)
    latest = ctx.db.scalars(
        select(RecallAttempt.concept_id)
        .where(RecallAttempt.tenant_id == ctx.tenant_id, RecallAttempt.learner_id == ctx.member_id)
        .order_by(RecallAttempt.at.desc())
        .limit(1)
    ).first()
    available = assessment.concept_question_counts(ctx)
    urgency = {"weak": 0, "review": 1, "learning": 2, "mastered": 3}
    candidates = [
        item for item in academic.concepts(ctx, subject_id=subject_id) if available.get(item.id) and item.id in known
    ] or [item for item in academic.concepts(ctx, subject_id=subject_id) if available.get(item.id)]
    if not candidates:
        return schemas.NextQuestion(question=None, reasons=[])

    def order(item: ConceptBrief) -> tuple[bool, int, int, float]:
        view = known.get(item.id)
        return (item.id == latest, urgency[view.state] if view else 4, -item.importance, view.score if view else 0)

    best = min(candidates, key=order)
    view = known.get(best.id)
    reasons: list[Reason] = []
    if view and view.state == "weak":
        reasons.append(why(ReasonCode.WEAK_CONCEPT, percent=round(100 * view.score)))
    if best.importance >= 4:
        reasons.append(why(ReasonCode.HIGH_YIELD))
    if latest and best.id != latest:
        reasons.append(why(ReasonCode.INTERLEAVED))
    chosen = pick_question(ctx, best.id)
    return schemas.NextQuestion(question=assessment.question(ctx, chosen) if chosen else None, reasons=reasons)


def mastery_scores(ctx: Ctx) -> dict[uuid.UUID, float]:
    return {concept_id: view.score for concept_id, view in mastery(ctx).items()}


# ------------------------------------------------------------------ guided session
def _facts(row: StudySession, concept: ConceptBrief, has_model: bool, links: int) -> machine.Facts:
    rules, state = machine.MODES[cast(machine.Mode, row.mode)], row.state
    return machine.Facts(
        has_model=has_model,
        has_links=links > 0,
        loops_used=state["loops"],
        loops_allowed=rules.reteach_loops,
        questions_left=max(0, min(len(state["questions"]), state["target"]) - state["asked"]),
        last_correct=state["last_correct"],
    )


def start_session(ctx: Ctx, start: schemas.SessionStart) -> schemas.StudySessionView:
    catch_up(ctx)
    if assessment.has_running_exam(ctx):
        raise ApiError("exam_in_progress")
    concept = academic.concept(ctx, start.concept_id)
    rules = machine.MODES[start.mode]
    questions = assessment.pick(
        ctx,
        concept.id,
        rules.questions + rules.reteach_loops + 1,
        _seen(ctx, [concept.id]),
        hardest_first=rules.hardest_first or start.challenge == "hard",
    )
    if not questions:
        raise ApiError("not_enough_questions")
    row = StudySession(
        tenant_id=ctx.tenant_id,
        id=uuid.uuid4(),
        learner_id=ctx.member_id,
        subject_id=concept.subject_id,
        concept_id=concept.id,
        mode=start.mode,
        goal=start.goal or concept.title.ar,
        planned_minutes=start.minutes,
        step="goal",
        status="active",
        state={
            "questions": [str(item) for item in questions],
            "asked": 0,
            "loops": 0,
            "last_correct": True,
            "attempts": [],
            "before": concept_mastery(ctx, concept.id).state,
            "explanation": start.explanation,
            "target": rules.questions + (start.explanation == "practice"),
        },
        started_at=ctx.now,
        resumed_at=ctx.now,
        active_seconds=0,
    )
    ctx.db.add(row)
    try:
        ctx.db.flush()
    except IntegrityError as error:  # one open session at a time; the client offers to resume it
        raise ApiError("conflict") from error
    return _session_view(ctx, row)


def current_session(ctx: Ctx) -> StudySession | None:
    return ctx.db.scalars(mine(ctx, StudySession).where(StudySession.status.in_(["active", "paused"]))).one_or_none()


def current_view(ctx: Ctx) -> schemas.CurrentSession:
    row = current_session(ctx)
    return schemas.CurrentSession(session=_session_view(ctx, row) if row else None)


def session_view(ctx: Ctx, session_id: uuid.UUID) -> schemas.StudySessionView:
    return _session_view(ctx, find_mine(ctx, StudySession, session_id))


def _tick(ctx: Ctx, row: StudySession) -> None:
    """Count time only between interactions, and never more than fifteen minutes of silence."""
    if row.resumed_at:
        row.active_seconds += int(min(ctx.now - row.resumed_at, IDLE).total_seconds())
    row.resumed_at = ctx.now


def _expect(ctx: Ctx, session_id: uuid.UUID, step: str) -> StudySession:
    row = find_mine(ctx, StudySession, session_id, lock=True)
    if row.status != "active" or row.step != step:
        raise ApiError("step_mismatch")
    return row


def advance(ctx: Ctx, session_id: uuid.UUID, move: schemas.SessionAdvance) -> schemas.StudySessionView:
    row = _expect(ctx, session_id, move.expected_step)
    concept = academic.concept(ctx, row.concept_id)
    has_model = academic.visual(ctx, concept.id) is not None
    facts = _facts(row, concept, has_model, len(_links(ctx, concept.id)))
    try:
        step = machine.after(move.expected_step, facts, reread=move.reread)
    except machine.NotAllowed as error:
        raise ApiError("attempt_required" if move.expected_step == "answer" else "step_mismatch") from error
    _tick(ctx, row)
    if step == "reteach":
        row.state = {**row.state, "loops": row.state["loops"] + 1}
    if step == "schedule":
        ctx.app.bus.publish(ctx, ConceptCompleted(ctx.member_id, concept.id, concept.subject_id, row.id, ctx.now))
    if step == "done":
        row.status, row.finished_at, row.resumed_at = "completed", ctx.now, None
    row.step = step
    ctx.db.flush()
    return _session_view(ctx, row)


def answer(ctx: Ctx, session_id: uuid.UUID, sent: schemas.SessionAnswer) -> schemas.StudySessionView:
    row = find_mine(ctx, StudySession, session_id, lock=True)
    plain = PracticeAnswer(**sent.model_dump(exclude={"expected_step"}))
    if row.status == "active" and row.step == "analysis" and row.state.get("last_key") == sent.idempotency_key:
        return _session_view(ctx, row)  # the first response was lost on the way
    if row.status != "active" or row.step != "answer":
        raise ApiError("step_mismatch")
    outcome = record_answer(ctx, _current_question(row), plain, "session", row.id)
    _tick(ctx, row)
    result = outcome.graded.grade.result
    row.state = {
        **row.state,
        "asked": row.state["asked"] + 1,
        "attempts": [*row.state["attempts"], {"id": str(outcome.attempt.id), "result": result}],
        # An answer that waits for a person is not treated as a mistake.
        "last_correct": result in {"correct", "needs_review"},
        "last_key": sent.idempotency_key,
    }
    row.step = "analysis"
    ctx.db.flush()
    return _session_view(ctx, row)


def _current_question(row: StudySession) -> uuid.UUID:
    """The question for the recall that is open now, or the one just answered during analysis and correction."""
    questions, asked = row.state["questions"], row.state["asked"]
    index = asked if row.step in machine.CLOSED_BOOK else max(0, asked - 1)
    return uuid.UUID(questions[index % len(questions)])


def pause_session(ctx: Ctx, session_id: uuid.UUID) -> schemas.StudySessionView:
    row = find_mine(ctx, StudySession, session_id, lock=True)
    if row.status == "active":
        _tick(ctx, row)
        row.status, row.resumed_at = "paused", None
        ctx.db.flush()
    elif row.status != "paused":
        raise ApiError("conflict")
    return _session_view(ctx, row)


def resume_session(ctx: Ctx, session_id: uuid.UUID) -> schemas.StudySessionView:
    row = find_mine(ctx, StudySession, session_id, lock=True)
    if row.status == "paused":
        row.status, row.resumed_at = "active", ctx.now
        ctx.db.flush()
    elif row.status != "active":
        raise ApiError("conflict")
    return _session_view(ctx, row)


def abandon_session(ctx: Ctx, session_id: uuid.UUID) -> None:
    """Leaving keeps every answer that was given. Nothing is deleted and nothing is punished."""
    row = find_mine(ctx, StudySession, session_id, lock=True)
    if row.status in {"active", "paused"}:
        if row.status == "active":
            _tick(ctx, row)
        row.status, row.finished_at, row.resumed_at = "abandoned", ctx.now, None
        ctx.db.flush()


def _links(ctx: Ctx, concept_id: uuid.UUID) -> list[ConceptLink]:
    detail = academic.detail(ctx, concept_id)
    return [*detail.prerequisites, *detail.related, *detail.unlocks][:5]


def _explanation(ctx: Ctx, row: StudySession) -> ExplanationView | None:
    available = {item.variant: item for item in reversed(academic.explanations(ctx, row.concept_id)) if item.published}
    if row.step == "reteach":
        order = ("analogy", "alternate", "mnemonic") if row.state["explanation"] == "analogy" else RETEACH
        wanted = order[(row.state["loops"] - 1) % len(order) :] + order
        return next((available[name] for name in wanted if name in available), available.get("primary"))
    return available.get("primary")


def _session_view(ctx: Ctx, row: StudySession) -> schemas.StudySessionView:
    mode, step = cast(machine.Mode, row.mode), cast(machine.Step, row.step)
    rules = machine.MODES[mode]
    concept = academic.concept(ctx, row.concept_id)
    asked: QuestionView | None = None
    feedback: FeedbackView | None = None
    mistake: schemas.MistakeView | None = None
    if step in {"recall", "answer", "analysis", "correction"}:
        question_id = _current_question(row)
        asked = assessment.question(ctx, question_id, hints=rules.hints)
        if step not in machine.CLOSED_BOOK:
            attempt = find_mine(ctx, RecallAttempt, uuid.UUID(row.state["attempts"][-1]["id"]))
            graded = assessment.grade_answer(ctx, question_id, ANSWER.validate_python(attempt.answer))
            feedback = assessment.feedback(ctx, graded, attempt.id)
            mistake = None if row.state["last_correct"] else _mistake_for(ctx, question_id)
    result = None
    if step in {"schedule", "done"}:
        results = [item["result"] for item in row.state["attempts"]]
        result = schemas.SessionResult(
            answered=len(results),
            correct=results.count("correct"),
            minutes=max(1, round(row.active_seconds / 60)),
            before=cast(State, row.state["before"]),
            after=concept_mastery(ctx, concept.id),
        )
    return schemas.StudySessionView(
        id=row.id,
        concept=concept,
        subject_title=academic.subject_titles(ctx)[row.subject_id],
        mode=mode,
        rules=schemas.ModeRulesView(**{k: v for k, v in asdict(rules).items() if k != "hardest_first"}),
        goal=row.goal,
        planned_minutes=row.planned_minutes,
        step=step,
        progress=machine.progress(step),
        status=cast(Any, row.status),
        started_at=row.started_at,
        active_seconds=row.active_seconds,
        question_number=row.state["asked"] + (1 if step in machine.CLOSED_BOOK else 0),
        explanation=_explanation(ctx, row) if step in {"explain", "model", "reteach"} else None,
        visual=academic.visual(ctx, concept.id) if step in {"model", "correction", "reteach", "map"} else None,
        question=asked,
        feedback=feedback,
        mistake=mistake,
        links=_links(ctx, concept.id) if step == "connect" else [],
        result=result,
    )


def history(ctx: Ctx, limit: int, learner_id: uuid.UUID | None = None) -> list[schemas.SessionSummary]:
    rows = ctx.db.scalars(
        within(ctx, StudySession)
        .where(StudySession.learner_id == (learner_id or ctx.member_id))
        .order_by(StudySession.started_at.desc())
        .limit(limit)
    ).all()
    titles = {item.id: item.title for item in academic.concepts(ctx, ids={row.concept_id for row in rows})}
    return [
        schemas.SessionSummary(
            id=row.id,
            concept_id=row.concept_id,
            concept_title=titles[row.concept_id],
            subject_id=row.subject_id,
            mode=cast(machine.Mode, row.mode),
            status=cast(Any, row.status),
            step=cast(machine.Step, row.step),
            started_at=row.started_at,
            minutes=round(row.active_seconds / 60),
        )
        for row in rows
    ]


# ------------------------------------------------------------------ read models for CORTEX, planner and staff
@dataclass(frozen=True, slots=True)
class AttemptFact:
    concept_id: uuid.UUID
    subject_id: uuid.UUID
    question_id: uuid.UUID
    origin: Origin
    result: Result
    score: float
    confidence: int | None
    response_ms: int | None
    difficulty: int
    at: datetime


def attempt_facts(ctx: Ctx, since: datetime, learner_ids: Iterable[uuid.UUID] | None = None) -> list[AttemptFact]:
    who = set(learner_ids) if learner_ids is not None else {ctx.member_id}
    rows = ctx.db.scalars(
        within(ctx, RecallAttempt)
        .where(RecallAttempt.learner_id.in_(who), RecallAttempt.at >= since, RecallAttempt.result.is_not(None))
        .order_by(RecallAttempt.at)
    )
    return [
        AttemptFact(
            row.concept_id,
            row.subject_id,
            row.question_id,
            cast(Origin, row.origin),
            cast(Result, row.result),
            row.score or 0,
            row.confidence,
            row.response_ms,
            row.difficulty,
            row.at,
        )
        for row in rows
    ]


@dataclass(frozen=True, slots=True)
class LearnerActivity:
    learner_id: uuid.UUID
    attempts: int
    correct: int
    minutes: int
    last_active_at: datetime | None


def activity(ctx: Ctx, learner_ids: Iterable[uuid.UUID], since: datetime) -> dict[uuid.UUID, LearnerActivity]:
    ids = set(learner_ids)
    counted = {
        row.learner_id: row
        for row in ctx.db.execute(
            select(
                RecallAttempt.learner_id,
                func.count().label("attempts"),
                func.count().filter(RecallAttempt.result == "correct").label("correct"),
                func.max(RecallAttempt.at).label("last"),
            )
            .where(
                RecallAttempt.tenant_id == ctx.tenant_id, RecallAttempt.learner_id.in_(ids), RecallAttempt.at >= since
            )
            .group_by(RecallAttempt.learner_id)
        )
    }
    seconds = dict(
        ctx.db.execute(
            select(StudySession.learner_id, func.sum(StudySession.active_seconds))
            .where(
                StudySession.tenant_id == ctx.tenant_id,
                StudySession.learner_id.in_(ids),
                StudySession.started_at >= since,
            )
            .group_by(StudySession.learner_id)
        ).all()
    )
    return {
        who: LearnerActivity(
            who,
            counted[who].attempts if who in counted else 0,
            counted[who].correct if who in counted else 0,
            round((seconds.get(who) or 0) / 60),
            counted[who].last if who in counted else None,
        )
        for who in ids
    }


def correct_by_learner(
    ctx: Ctx, learner_ids: Iterable[uuid.UUID], concept_id: uuid.UUID, since: datetime
) -> dict[uuid.UUID, int]:
    rows = ctx.db.execute(
        select(RecallAttempt.learner_id, func.count())
        .where(
            RecallAttempt.tenant_id == ctx.tenant_id,
            RecallAttempt.learner_id.in_(set(learner_ids)),
            RecallAttempt.concept_id == concept_id,
            RecallAttempt.result == "correct",
            RecallAttempt.at >= since,
        )
        .group_by(RecallAttempt.learner_id)
    )
    return dict(rows.all())


def answer_times(ctx: Ctx, learner_ids: Iterable[uuid.UUID], since: datetime) -> list[tuple[uuid.UUID, datetime]]:
    rows = ctx.db.execute(
        select(RecallAttempt.learner_id, RecallAttempt.at).where(
            RecallAttempt.tenant_id == ctx.tenant_id,
            RecallAttempt.learner_id.in_(set(learner_ids)),
            RecallAttempt.at >= since,
        )
    )
    return [(who, at) for who, at in rows]


def correct_total(ctx: Ctx) -> int:
    query = select(func.count()).where(
        RecallAttempt.tenant_id == ctx.tenant_id,
        RecallAttempt.learner_id == ctx.member_id,
        RecallAttempt.result == "correct",
    )
    return ctx.db.scalar(query) or 0


def study_minutes(ctx: Ctx, since: datetime) -> int:
    total = ctx.db.scalar(
        select(func.coalesce(func.sum(StudySession.active_seconds), 0)).where(
            StudySession.tenant_id == ctx.tenant_id,
            StudySession.learner_id == ctx.member_id,
            StudySession.started_at >= since,
        )
    )
    return round((total or 0) / 60)


def class_mastery(ctx: Ctx, learner_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, dict[uuid.UUID, tuple[State, float]]]:
    """learner → concept → (state, score) for a class. Learners outside the caller's reach are simply absent."""
    result: dict[uuid.UUID, dict[uuid.UUID, tuple[State, float]]] = defaultdict(dict)
    for row in ctx.db.scalars(within(ctx, MasteryState).where(MasteryState.learner_id.in_(set(learner_ids)))):
        result[row.learner_id][row.concept_id] = (cast(State, row.state), row.score)
    return dict(result)


def class_mistakes(ctx: Ctx, learner_ids: Iterable[uuid.UUID]) -> Counter[tuple[uuid.UUID, str]]:
    """How many learners share an open mistake: (concept, likely kind) → count. No name leaves this function."""
    found: Counter[tuple[uuid.UUID, str]] = Counter()
    rows = ctx.db.scalars(
        within(ctx, Mistake).where(Mistake.learner_id.in_(set(learner_ids)), Mistake.status.in_(OPEN))
    )
    for pair in {(row.learner_id, row.concept_id, row.confirmed_kind or row.suspects[0]["kind"]) for row in rows}:
        found[pair[1], pair[2]] += 1
    return found
