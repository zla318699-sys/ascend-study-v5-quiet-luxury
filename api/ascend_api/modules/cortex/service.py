"""Collects one consistent snapshot, runs the engines and remembers what the learner decided."""

from __future__ import annotations

import uuid
from collections import Counter
from datetime import datetime, timedelta
from typing import Any, cast
from zoneinfo import ZoneInfo

from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert

from ascend_api.core.context import Ctx
from ascend_api.core.http import ApiError, refusal
from ascend_api.core.query import mine
from ascend_api.modules.academic import service as academic
from ascend_api.modules.assessment import service as assessment
from ascend_api.modules.identity import service as identity
from ascend_api.modules.learning import service as learning
from ascend_api.modules.memory import service as memory
from ascend_api.modules.planner import service as planner
from ascend_api.modules.simulation import service as simulation

from . import engines, schemas
from .models import RecommendationDecision, StrategyProfile

QUIET = {"dismissed": timedelta(days=14), "snoozed": timedelta(days=1)}


def snapshot(ctx: Ctx) -> engines.Snapshot:
    settings = identity.preferences(ctx)
    today, zone = identity.local_today(ctx, settings), ZoneInfo(settings.time_zone)
    known = learning.mastery(ctx)
    exam_attempts = assessment.attempts(ctx)
    following = planner.next_concept(ctx)
    return engines.Snapshot(
        now=ctx.now,
        today=today,
        zone=zone,
        concepts=academic.concepts(ctx),
        subjects=academic.subject_titles(ctx),
        mastery=known,
        ready=frozenset(learning.ready_concepts(ctx, known)),
        with_questions=frozenset(assessment.concept_question_counts(ctx)),
        with_visual=frozenset(academic.concepts_with_visual(ctx)),
        reviews=memory.items(ctx),
        mistakes=learning.mistakes(ctx).items,
        attempts=learning.attempt_facts(ctx, ctx.now - timedelta(days=60)),
        exams={item.subject_id: item.exam_on for item in assessment.exam_dates(ctx) if item.exam_on > today},
        exam_attempt_at={item.subject_id: item.started_at for item in reversed(exam_attempts)},
        labs_done=frozenset(f"{lab.lab_id}/{name}" for lab in simulation.labs(ctx) for name in lab.completed),
        has_availability=bool(planner.availability(ctx).spans),
        planned_ahead=planner.has_plan(ctx, today),
        next_concept=(following[0], following[1], tuple(following[2])) if following else None,
    )


def _quiet(ctx: Ctx) -> frozenset[str]:
    rows = ctx.db.scalars(
        select(RecommendationDecision.code).where(
            RecommendationDecision.tenant_id == ctx.tenant_id,
            RecommendationDecision.learner_id == ctx.member_id,
            RecommendationDecision.quiet_until > ctx.now,
        )
    )
    return frozenset(rows)


def recommendations(ctx: Ctx, limit: int = 6) -> list[schemas.Recommendation]:
    return engines.think(snapshot(ctx), _quiet(ctx))[0][:limit]


def view(ctx: Ctx) -> schemas.CortexView:
    shot = snapshot(ctx)
    shown, withheld = engines.think(shot, _quiet(ctx))
    kinds = Counter(item.confirmed_kind or item.suspects[0].kind for item in shot.mistakes)
    return schemas.CortexView(
        generated_at=ctx.now,
        recommendations=shown,
        withheld=withheld,
        readiness=engines.readiness(shot),
        calibration=engines.calibration(shot),
        trend=engines.trend(shot),
        hours=engines.hours(shot),
        mistakes_by_kind=dict(kinds),
        profile=profile(ctx),
    )


def decide(ctx: Ctx, choice: schemas.Decision) -> None:
    """Keeps the reasons that were on screen, so a later look at the decision shows what it was based on."""
    current = {item.code: item for item in engines.think(snapshot(ctx), frozenset())[0]}
    advice = current.get(choice.code)
    if advice is None or advice.engine != choice.engine:
        raise ApiError("conflict")
    quiet = QUIET.get(choice.decision)
    ctx.db.add(
        RecommendationDecision(
            tenant_id=ctx.tenant_id,
            id=uuid.uuid4(),
            learner_id=ctx.member_id,
            code=choice.code,
            engine=choice.engine,
            decision=choice.decision,
            snapshot=advice.model_dump(mode="json"),
            learner_note=choice.note,
            at=ctx.now,
            quiet_until=ctx.now + quiet if quiet else None,
        )
    )
    ctx.db.flush()


def decisions(ctx: Ctx, cursor: str | None, limit: int) -> schemas.DecisionLog:
    query = mine(ctx, RecommendationDecision)
    if cursor:
        at, last = identity.decode_cursor(cursor, 2)
        try:
            edge = (datetime.fromisoformat(at), uuid.UUID(last))
        except ValueError as error:
            raise refusal("cursor", "unknown_cursor") from error
        query = query.where(tuple_(RecommendationDecision.at, RecommendationDecision.id) < edge)
    order = (RecommendationDecision.at.desc(), RecommendationDecision.id.desc())
    rows = ctx.db.scalars(query.order_by(*order).limit(limit + 1)).all()
    page = rows[:limit]
    return schemas.DecisionLog(
        items=[
            schemas.DecisionEntry(
                id=row.id,
                at=row.at,
                decision=cast(Any, row.decision),
                note=row.learner_note,
                quiet_until=row.quiet_until,
                advice=schemas.Recommendation.model_validate(row.snapshot),
            )
            for row in page
        ],
        next_cursor=identity.encode_cursor(page[-1].at.isoformat(), str(page[-1].id)) if len(rows) > limit else None,
    )


def rescue(ctx: Ctx, subject_id: uuid.UUID, minutes: int) -> schemas.RescuePlan:
    if subject_id not in academic.subject_titles(ctx):
        raise ApiError("not_found")
    return engines.rescue(snapshot(ctx), subject_id, minutes)


def profile(ctx: Ctx) -> schemas.StrategyProfile:
    row = ctx.db.scalars(mine(ctx, StrategyProfile)).one_or_none()
    return schemas.StrategyProfile.model_validate(row.values) if row else schemas.StrategyProfile()


def save_profile(ctx: Ctx, new: schemas.StrategyProfile) -> schemas.StrategyProfile:
    values = new.model_dump(mode="json")
    change = {"values": values, "updated_at": ctx.now}
    ctx.db.execute(
        insert(StrategyProfile)
        .values(tenant_id=ctx.tenant_id, id=uuid.uuid4(), learner_id=ctx.member_id, **change)
        .on_conflict_do_update(index_elements=["tenant_id", "learner_id"], set_=change)
    )
    return new
