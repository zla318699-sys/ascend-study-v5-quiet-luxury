from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends

from ascend_api.core.context import Student
from ascend_api.core.guard import Throttle

from . import schemas, service

router = APIRouter(prefix="/labs")
Id = uuid.UUID


@router.get("", operation_id="listLabs")
def list_labs(ctx: Student) -> schemas.Labs:
    return schemas.Labs(items=service.labs(ctx))


@router.post(
    "/runs", operation_id="startLabRun", status_code=201, dependencies=[Depends(Throttle("lab-run", 120, 3600))]
)
def start_lab_run(body: schemas.RunStart, ctx: Student) -> schemas.RunView:
    return service.start(ctx, body)


@router.get("/runs/{run_id}", operation_id="getLabRun")
def get_lab_run(run_id: Id, ctx: Student) -> schemas.RunReplay:
    return service.replay(ctx, run_id)


@router.post("/runs/{run_id}/events", operation_id="appendLabEvents")
def append_lab_events(run_id: Id, body: schemas.RunEvents, ctx: Student) -> schemas.RunView:
    return service.append(ctx, run_id, body)


@router.post("/runs/{run_id}/complete", operation_id="completeLabRun")
def complete_lab_run(run_id: Id, ctx: Student) -> schemas.RunView:
    return service.complete(ctx, run_id)
