from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from ascend_api.core.context import Member, Student
from ascend_api.core.guard import Throttle

from . import schemas, service

router = APIRouter()


@router.post("/command", operation_id="interpretCommand", dependencies=[Depends(Throttle("command", 60, 60))])
def interpret_command(body: schemas.Ask, ctx: Student) -> schemas.Interpretation:
    return service.interpret(ctx, body.text)


@router.post("/command/run", operation_id="runCommand", dependencies=[Depends(Throttle("command-run", 30, 60))])
def run_command(body: schemas.Confirm, ctx: Student) -> schemas.Outcome:
    return service.run(ctx, body.token)


@router.get("/search", operation_id="searchEverything")
def search_everything(ctx: Member, q: Annotated[str, Query(min_length=2, max_length=120)]) -> schemas.Search:
    return service.search(ctx, q)
