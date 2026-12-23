"""Memory: spaced reviews, forgetting risk, the learner's own mind map and memory palace."""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any, cast

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ascend_api.core.context import Ctx
from ascend_api.core.events import ConceptCompleted, EvidenceRecorded
from ascend_api.core.http import ApiError, refusal
from ascend_api.core.query import find_mine, mine, within
from ascend_api.core.reasons import Reason, ReasonCode, why
from ascend_api.modules.academic import service as academic
from ascend_api.modules.assessment import service as assessment
from ascend_api.modules.assessment.schemas import PracticeAnswer
from ascend_api.modules.identity import service as identity
from ascend_api.modules.learning import service as learning

from . import schemas
from .models import MindmapNode, PalaceLocus, ReviewItem, ReviewLog
from .scheduler import Card, Rating, Review, Scheduled, first, interleave, schedule


# ------------------------------------------------------------------ scheduling
def _intervals(ctx: Ctx) -> tuple[int, ...]:
    return tuple(identity.preferences(ctx).review_intervals)


def _item_for(ctx: Ctx, concept_id: uuid.UUID) -> ReviewItem | None:
    return ctx.db.scalars(mine(ctx, ReviewItem).where(ReviewItem.concept_id == concept_id)).one_or_none()


def _begin(ctx: Ctx, concept_id: uuid.UUID, subject_id: uuid.UUID, today: date) -> None:
    plan = first(today, _intervals(ctx), assessment.next_exam(ctx, subject_id, today))
    ctx.db.add(
        ReviewItem(
            tenant_id=ctx.tenant_id,
            id=uuid.uuid4(),
            learner_id=ctx.member_id,
            concept_id=concept_id,
            subject_id=subject_id,
            step=plan.step,
            interval_days=plan.interval_days,
            due_on=plan.due_on,
            anchored_on=today,
            lapses=0,
        )
    )
    ctx.db.flush()


def on_completed(ctx: Ctx, event: ConceptCompleted) -> None:
    if _item_for(ctx, event.concept_id) is None:
        _begin(ctx, event.concept_id, event.subject_id, identity.local_today(ctx))


def on_evidence(ctx: Ctx, event: EvidenceRecorded) -> None:
    """A graded recall on a due concept is its review, whichever screen it came from.

    Before the due date a correct answer changes nothing, so cramming cannot stretch the schedule, and an error
    brings the next review forward to tomorrow.
    """
    today = identity.local_today(ctx)
    item = _item_for(ctx, event.concept_id)
    if item is None:
        _begin(ctx, event.concept_id, event.subject_id, today)
        return
    before = item.step
    if item.due_on <= today:
        review = Review(
            event.result,
            today,
            event.confidence,
            event.response_ms,
            event.expected_ms,
            academic.concept(ctx, event.concept_id).difficulty,
            learning.open_occurrences(ctx, event.concept_id),
            assessment.next_exam(ctx, event.subject_id, today),
        )
        plan = schedule(Card(item.step, item.interval_days, item.due_on, item.lapses), review, _intervals(ctx))
    elif event.result == "incorrect" and item.due_on > today + timedelta(days=1):
        step = max(0, item.step - 1)
        plan = Scheduled("again", step, 1, today + timedelta(days=1), item.lapses + 1, (why(ReasonCode.FORGOTTEN),))
    else:
        return
    item.step, item.interval_days, item.due_on, item.lapses = plan.step, plan.interval_days, plan.due_on, plan.lapses
    item.anchored_on, item.last_reviewed_at, item.last_question_id = today, ctx.now, event.question_id
    ctx.db.add(
        ReviewLog(
            tenant_id=ctx.tenant_id,
            id=uuid.uuid4(),
            learner_id=ctx.member_id,
            item_id=item.id,
            concept_id=event.concept_id,
            attempt_id=event.attempt_id,
            grade=plan.rating,
            step_before=before,
            step_after=plan.step,
            interval_days=plan.interval_days,
            due_on=plan.due_on,
            reasons=[reason.model_dump(mode="json") for reason in plan.reasons],
            at=ctx.now,
        )
    )
    ctx.db.flush()


# ------------------------------------------------------------------ reading
def _risk(item: ReviewItem, today: date) -> schemas.Risk:
    late = (today - item.due_on).days
    if late > max(1, item.interval_days // 2) or (late >= 0 and item.lapses >= 2):
        return "high"
    return "medium" if late >= 0 else "low"


def _views(ctx: Ctx, rows: Iterable[ReviewItem], today: date) -> list[schemas.ReviewItemView]:
    items = list(rows)
    concepts = {item.id: item for item in academic.concepts(ctx, ids={row.concept_id for row in items})}
    result = []
    for row in items:
        late = (today - row.due_on).days
        reasons: list[Reason] = []
        if late == 0:
            reasons.append(why(ReasonCode.DUE_TODAY))
        elif late > 0:
            reasons.append(why(ReasonCode.OVERDUE, days=late))
        if row.lapses:
            reasons.append(why(ReasonCode.REPEATED_ERROR, times=row.lapses))
        result.append(
            schemas.ReviewItemView(
                id=row.id,
                concept=concepts[row.concept_id],
                due_on=row.due_on,
                days_overdue=late,
                step=row.step,
                interval_days=row.interval_days,
                lapses=row.lapses,
                risk=_risk(row, today),
                reasons=reasons,
            )
        )
    return result


def items(ctx: Ctx, learner_id: uuid.UUID | None = None) -> list[schemas.ReviewItemView]:
    """All scheduled concepts, most urgent first."""
    query = within(ctx, ReviewItem).where(ReviewItem.learner_id == (learner_id or ctx.member_id))
    return _views(ctx, ctx.db.scalars(query.order_by(ReviewItem.due_on, ReviewItem.id)), identity.local_today(ctx))


def due(ctx: Ctx) -> list[schemas.ReviewItemView]:
    """Today's queue: most overdue first inside a subject, with subjects interleaved."""
    waiting = [item for item in items(ctx) if item.days_overdue >= 0]
    return interleave([(item.concept.subject_id, item) for item in waiting])


def overview(ctx: Ctx) -> schemas.MemoryOverview:
    today = identity.local_today(ctx)
    everything = items(ctx)
    load = Counter(max(item.due_on, today) for item in everything)
    grades = dict(
        ctx.db.execute(
            select(ReviewLog.grade, func.count())
            .where(
                ReviewLog.tenant_id == ctx.tenant_id,
                ReviewLog.learner_id == ctx.member_id,
                ReviewLog.at >= ctx.now - timedelta(days=30),
            )
            .group_by(ReviewLog.grade)
        ).all()
    )
    done = sum(grades.values())
    return schemas.MemoryOverview(
        today=today,
        due=due(ctx),
        upcoming=[
            schemas.DayLoad(on=today + timedelta(days=offset), count=load[today + timedelta(days=offset)])
            for offset in range(30)
        ],
        items=everything,
        reviews_done=done,
        retention=round(1 - grades.get("again", 0) / done, 3) if done else None,
        intervals=list(_intervals(ctx)),
    )


def card(ctx: Ctx, item_id: uuid.UUID) -> schemas.ReviewCard:
    row = find_mine(ctx, ReviewItem, item_id)
    chosen = learning.pick_question(ctx, row.concept_id)
    if chosen is None:
        raise ApiError("not_enough_questions")
    return schemas.ReviewCard(
        item=_views(ctx, [row], identity.local_today(ctx))[0],
        question=assessment.question(ctx, chosen, hints=False),
    )


def answer(ctx: Ctx, item_id: uuid.UUID, question_id: uuid.UUID, sent: PracticeAnswer) -> schemas.ReviewOutcome:
    row = find_mine(ctx, ReviewItem, item_id)
    if assessment.question(ctx, question_id).concept_id != row.concept_id:
        raise ApiError("not_found")
    outcome = learning.practise(ctx, question_id, sent, "review")
    log = ctx.db.scalars(mine(ctx, ReviewLog).where(ReviewLog.attempt_id == outcome.feedback.attempt_id)).one_or_none()
    return schemas.ReviewOutcome(
        **{name: getattr(outcome, name) for name in type(outcome).model_fields},
        next=schemas.NextReview(
            rating=cast(Rating, log.grade),
            due_on=log.due_on,
            interval_days=log.interval_days,
            step=log.step_after,
            reasons=[Reason.model_validate(item) for item in log.reasons],
        )
        if log
        else None,
    )


def concept_schedule(ctx: Ctx, concept_id: uuid.UUID) -> schemas.ConceptSchedule:
    academic.concept(ctx, concept_id)
    row = _item_for(ctx, concept_id)
    logs = ctx.db.scalars(
        mine(ctx, ReviewLog).where(ReviewLog.concept_id == concept_id).order_by(ReviewLog.at.desc()).limit(20)
    )
    return schemas.ConceptSchedule(
        item=_views(ctx, [row], identity.local_today(ctx))[0] if row else None,
        log=[
            schemas.ReviewLogView(
                at=log.at,
                rating=cast(Rating, log.grade),
                interval_days=log.interval_days,
                due_on=log.due_on,
                reasons=[Reason.model_validate(item) for item in log.reasons],
            )
            for log in logs
        ],
    )


# ------------------------------------------------------------------ mind map
def _node(row: MindmapNode) -> schemas.MindmapNodeView:
    return schemas.MindmapNodeView(**{name: getattr(row, name) for name in schemas.MindmapNodeView.model_fields})


def mindmap(ctx: Ctx, subject_id: uuid.UUID) -> schemas.Mindmap:
    if subject_id not in academic.subject_titles(ctx):
        raise ApiError("not_found")
    rows = ctx.db.scalars(
        mine(ctx, MindmapNode)
        .where(MindmapNode.subject_id == subject_id)
        .order_by(MindmapNode.sort_order, MindmapNode.created_at, MindmapNode.id)
    )
    return schemas.Mindmap(subject_id=subject_id, nodes=[_node(row) for row in rows])


def add_node(ctx: Ctx, new: schemas.MindmapNodeCreate) -> schemas.MindmapNodeView:
    if new.parent_id and find_mine(ctx, MindmapNode, new.parent_id).subject_id != new.subject_id:
        raise refusal("parent_id", "other_subject")
    if new.concept_id:
        known = ctx.db.scalars(mine(ctx, MindmapNode).where(MindmapNode.concept_id == new.concept_id)).one_or_none()
        if known:  # one place per concept: finishing the same session twice must not grow the map
            return _node(known)
    row = MindmapNode(
        tenant_id=ctx.tenant_id,
        id=uuid.uuid4(),
        learner_id=ctx.member_id,
        created_at=ctx.now,
        sort_order=0,
        **new.model_dump(),
    )
    ctx.db.add(row)
    try:
        ctx.db.flush()
    except IntegrityError as error:
        raise refusal("concept_id" if new.concept_id else "subject_id", "unknown_reference") from error
    return _node(row)


def edit_node(ctx: Ctx, node_id: uuid.UUID, change: schemas.MindmapNodeUpdate) -> schemas.MindmapNodeView:
    row = find_mine(ctx, MindmapNode, node_id, lock=True)
    values = change.model_dump(exclude_unset=True)
    if values.get("label", "x") is None:
        raise refusal("label", "missing")
    if parent := values.get("parent_id"):
        parents: dict[uuid.UUID, uuid.UUID | None] = dict(
            ctx.db.execute(
                select(MindmapNode.id, MindmapNode.parent_id).where(
                    MindmapNode.tenant_id == ctx.tenant_id,
                    MindmapNode.learner_id == ctx.member_id,
                    MindmapNode.subject_id == row.subject_id,
                )
            ).all()
        )
        cursor: uuid.UUID | None = parent
        if parent not in parents:
            raise ApiError("not_found")
        while cursor is not None:
            if cursor == node_id:  # a node cannot hang below itself
                raise refusal("parent_id", "circle")
            cursor = parents.get(cursor)
    for name, value in values.items():
        setattr(row, name, value)
    ctx.db.flush()
    return _node(row)


def delete_node(ctx: Ctx, node_id: uuid.UUID) -> None:
    """Removes the branch below it as well; the client asks before calling this on a node with children."""
    ctx.db.delete(find_mine(ctx, MindmapNode, node_id))


# ------------------------------------------------------------------ memory palace
def palace(ctx: Ctx) -> schemas.Palace:
    rows = ctx.db.scalars(mine(ctx, PalaceLocus).order_by(PalaceLocus.place, PalaceLocus.position)).all()
    concepts = {item.id: item for item in academic.concepts(ctx, ids={row.concept_id for row in rows})}
    return schemas.Palace(
        loci=[
            schemas.LocusView(
                id=row.id,
                place=cast(Any, row.place),
                position=row.position,
                concept=concepts[row.concept_id],
                image=row.image,
            )
            for row in rows
        ]
    )


def put_locus(ctx: Ctx, locus: schemas.LocusPut) -> schemas.Palace:
    """Places a concept at a station, replacing whatever stood there and moving the concept if it stood elsewhere."""
    academic.concept(ctx, locus.concept_id)
    clash = (PalaceLocus.concept_id == locus.concept_id) | (
        (PalaceLocus.place == locus.place) & (PalaceLocus.position == locus.position)
    )
    for row in ctx.db.scalars(mine(ctx, PalaceLocus).where(clash)):
        ctx.db.delete(row)
    ctx.db.flush()
    ctx.db.add(PalaceLocus(tenant_id=ctx.tenant_id, id=uuid.uuid4(), learner_id=ctx.member_id, **locus.model_dump()))
    ctx.db.flush()
    return palace(ctx)


def delete_locus(ctx: Ctx, locus_id: uuid.UUID) -> None:
    ctx.db.delete(find_mine(ctx, PalaceLocus, locus_id))
