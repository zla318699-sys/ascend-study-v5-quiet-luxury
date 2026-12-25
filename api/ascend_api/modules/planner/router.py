from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from ascend_api.core.context import Student
from ascend_api.modules.learning import service as learning

from . import schemas, service

router = APIRouter()


@router.get("/availability", operation_id="getAvailability")
def get_availability(ctx: Student) -> schemas.Availability:
    return service.availability(ctx)


@router.put("/availability", operation_id="replaceAvailability")
def replace_availability(body: schemas.Availability, ctx: Student) -> schemas.Availability:
    return service.replace_availability(ctx, body)


@router.get("/plan", operation_id="getPlan")
def get_plan(ctx: Student, start: date | None = None, days: Annotated[int, Query(ge=1, le=31)] = 7) -> schemas.Plan:
    return service.plan(ctx, start, days)


@router.post("/plan", operation_id="generatePlan")
def generate_plan(body: schemas.PlanRequest, ctx: Student) -> schemas.Plan:
    learning.catch_up(ctx)
    return service.generate(ctx, body.days)


@router.patch("/plan/items/{item_id}", operation_id="updatePlanItem")
def update_plan_item(item_id: uuid.UUID, body: schemas.PlanItemUpdate, ctx: Student) -> schemas.PlanItemView:
    return service.edit_item(ctx, item_id, body)


@router.get("/missions", operation_id="getMissions")
def get_missions(ctx: Student) -> schemas.Missions:
    return service.missions(ctx)


@router.get("/achievements", operation_id="listAchievements")
def list_achievements(ctx: Student) -> schemas.Achievements:
    return service.achievements(ctx)
