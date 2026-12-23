"""Lab runs. The simulations are pure functions in the client; the server keeps the history of what was tried.

Predictions are judged by the client's engine, so they complete missions and badges but never count as mastery.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, cast

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from ascend_api.core.config import ROOT
from ascend_api.core.context import Ctx
from ascend_api.core.events import LabCompleted
from ascend_api.core.http import ApiError
from ascend_api.core.query import find_mine, mine

from . import schemas
from .models import SimulationEvent, SimulationRun

CATALOG: dict[str, list[str]] = json.loads((ROOT / "contracts" / "v1" / "labs.json").read_text("utf-8"))
MAX_EVENTS = 2000


def _view(row: SimulationRun) -> schemas.RunView:
    return schemas.RunView(**{name: getattr(row, name) for name in schemas.RunView.model_fields})


def labs(ctx: Ctx) -> list[schemas.LabView]:
    done: dict[str, set[str]] = {}
    last: dict[str, datetime] = {}
    rows = ctx.db.execute(
        select(
            SimulationRun.lab_id,
            SimulationRun.scenario_id,
            func.max(SimulationRun.started_at),
            func.bool_or((SimulationRun.status == "completed") & (SimulationRun.predictions_total > 0)),
        )
        .where(SimulationRun.tenant_id == ctx.tenant_id, SimulationRun.learner_id == ctx.member_id)
        .group_by(SimulationRun.lab_id, SimulationRun.scenario_id)
    )
    for lab_id, scenario, at, finished in rows.tuples():
        last[lab_id] = max(at, last.get(lab_id, at))
        if finished:
            done.setdefault(lab_id, set()).add(scenario)
    return [
        schemas.LabView(
            lab_id=cast(schemas.LabId, lab_id),
            scenarios=scenarios,
            completed=[item for item in scenarios if item in done.get(lab_id, set())],
            last_run_at=last.get(lab_id),
        )
        for lab_id, scenarios in CATALOG.items()
    ]


def start(ctx: Ctx, new: schemas.RunStart) -> schemas.RunView:
    if new.scenario_id not in CATALOG[new.lab_id]:
        raise ApiError("not_found")
    row = SimulationRun(
        tenant_id=ctx.tenant_id,
        id=uuid.uuid4(),
        learner_id=ctx.member_id,
        lab_id=new.lab_id,
        scenario_id=new.scenario_id,
        inputs=new.inputs,
        status="running",
        predictions_total=0,
        predictions_correct=0,
        started_at=ctx.now,
    )
    ctx.db.add(row)
    ctx.db.flush()
    return _view(row)


def append(ctx: Ctx, run_id: uuid.UUID, batch: schemas.RunEvents) -> schemas.RunView:
    """Sending the same sequence twice after a lost response stores it once."""
    row = find_mine(ctx, SimulationRun, run_id, lock=True)
    if row.status != "running":
        raise ApiError("conflict")
    stored = ctx.db.scalar(
        select(func.count()).where(SimulationEvent.tenant_id == ctx.tenant_id, SimulationEvent.run_id == run_id)
    )
    if (stored or 0) + len(batch.events) > MAX_EVENTS:
        raise ApiError("invalid_request")
    ctx.db.execute(
        insert(SimulationEvent)
        .values(
            [
                {
                    "tenant_id": ctx.tenant_id,
                    "id": uuid.uuid4(),
                    "learner_id": ctx.member_id,
                    "run_id": run_id,
                    "sequence": event.sequence,
                    "kind": event.kind,
                    "payload": event.payload,
                    "at": ctx.now,
                }
                for event in batch.events
            ]
        )
        .on_conflict_do_nothing()
    )
    return _view(row)


def _events(ctx: Ctx, run_id: uuid.UUID) -> list[SimulationEvent]:
    query = mine(ctx, SimulationEvent).where(SimulationEvent.run_id == run_id).order_by(SimulationEvent.sequence)
    return list(ctx.db.scalars(query))


def complete(ctx: Ctx, run_id: uuid.UUID) -> schemas.RunView:
    row = find_mine(ctx, SimulationRun, run_id, lock=True)
    if row.status == "completed":
        return _view(row)
    predictions = [event.payload.get("correct") is True for event in _events(ctx, run_id) if event.kind == "prediction"]
    row.predictions_total, row.predictions_correct = len(predictions), sum(predictions)
    row.status, row.completed_at = "completed", ctx.now
    ctx.db.flush()
    ctx.app.bus.publish(
        ctx,
        LabCompleted(
            ctx.member_id,
            row.id,
            row.lab_id,
            row.scenario_id,
            row.predictions_total,
            row.predictions_correct,
            ctx.now,
        ),
    )
    return _view(row)


def replay(ctx: Ctx, run_id: uuid.UUID) -> schemas.RunReplay:
    row = find_mine(ctx, SimulationRun, run_id)
    events = [
        schemas.RunEvent(sequence=event.sequence, kind=cast(Any, event.kind), payload=event.payload)
        for event in _events(ctx, run_id)
    ]
    return schemas.RunReplay(**_view(row).model_dump(), events=events)
