from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from ascend_api.core.context import Student
from ascend_api.modules.learning import service as learning

from . import schemas, service

router = APIRouter(prefix="/cortex")


@router.get("", operation_id="getCortex")
def get_cortex(ctx: Student) -> schemas.CortexView:
    learning.catch_up(ctx)
    return service.view(ctx)


@router.get("/decisions", operation_id="listCortexDecisions")
def list_decisions(
    ctx: Student, cursor: str | None = None, limit: Annotated[int, Query(ge=1, le=100)] = 30
) -> schemas.DecisionLog:
    return service.decisions(ctx, cursor, limit)


@router.post("/decisions", operation_id="decideRecommendation", status_code=204)
def decide_recommendation(body: schemas.Decision, ctx: Student) -> None:
    service.decide(ctx, body)


@router.get("/rescue", operation_id="getRescuePlan")
def get_rescue_plan(
    ctx: Student, subject_id: uuid.UUID, minutes: Annotated[int, Query(ge=20, le=1200)] = 120
) -> schemas.RescuePlan:
    return service.rescue(ctx, subject_id, minutes)


@router.put("/profile", operation_id="saveStrategyProfile")
def save_strategy_profile(body: schemas.StrategyProfile, ctx: Student) -> schemas.StrategyProfile:
    return service.save_profile(ctx, body)
