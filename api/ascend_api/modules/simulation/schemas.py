from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints, field_validator

from ascend_api.core.http import DTO

LabId = Literal["network", "processor", "workshop", "database", "basic", "system", "report"]
Slug = Annotated[str, StringConstraints(min_length=1, max_length=60, pattern=r"^[a-z0-9-]+$")]
EventKind = Literal["input", "step", "back", "seek", "reset", "prediction", "choice"]


def small(value: dict[str, Any]) -> dict[str, Any]:
    if len(json.dumps(value)) > 2048:
        raise ValueError("payload is larger than 2 KB")
    return value


class LabView(DTO):
    lab_id: LabId
    scenarios: list[Slug]
    completed: list[Slug] = Field(description="Scenarios this learner finished with at least one prediction.")
    last_run_at: datetime | None


class Labs(DTO):
    items: list[LabView]


class RunStart(DTO):
    lab_id: LabId
    scenario_id: Slug
    inputs: dict[str, Any] = Field(default_factory=dict)

    _inputs = field_validator("inputs")(small)


class RunEvent(DTO):
    sequence: int = Field(ge=0, le=5000)
    kind: EventKind
    payload: dict[str, Any] = Field(default_factory=dict)

    _payload = field_validator("payload")(small)


class RunEvents(DTO):
    events: list[RunEvent] = Field(min_length=1, max_length=200)


class RunView(DTO):
    id: uuid.UUID
    lab_id: LabId
    scenario_id: Slug
    inputs: dict[str, Any]
    status: Literal["running", "completed"]
    predictions_total: int
    predictions_correct: int
    started_at: datetime
    completed_at: datetime | None


class RunReplay(RunView):
    events: list[RunEvent]
