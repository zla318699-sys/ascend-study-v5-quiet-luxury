from __future__ import annotations

import uuid
from datetime import date, datetime
from itertools import pairwise
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from ascend_api.core.http import DTO
from ascend_api.core.reasons import Reason
from ascend_api.core.shared import Title

Energy = Literal["low", "medium", "high"]
PlanKind = Literal["learn", "review", "practice", "exam", "lab", "break"]
MissionKind = Literal["understand", "recall", "repair", "apply"]
AchievementKind = Literal["crystal", "badge", "milestone", "record", "collection", "summit"]


class AvailabilitySpan(DTO):
    weekday: int = Field(ge=0, le=6, description="0 is Monday, as in ISO calendars.")
    start_minute: int = Field(ge=0, le=1435)
    end_minute: int = Field(ge=5, le=1440)
    kind: Literal["study", "work", "sleep"]
    energy: Energy = "medium"

    @model_validator(mode="after")
    def forward(self) -> Self:
        if self.end_minute <= self.start_minute:
            raise ValueError("a span ends after it starts; split a night at midnight")
        return self


class Availability(DTO):
    spans: list[AvailabilitySpan] = Field(max_length=140)

    @model_validator(mode="after")
    def no_overlap(self) -> Self:
        """Same-kind spans may not overlap. Study over work or sleep is allowed; the planner cuts it out."""
        ordered = sorted(self.spans, key=lambda span: (span.weekday, span.kind, span.start_minute))
        for first, second in pairwise(ordered):
            same = (first.weekday, first.kind) == (second.weekday, second.kind)
            if same and second.start_minute < first.end_minute:
                raise ValueError("overlapping spans")
        return self


class PlanItemView(DTO):
    id: uuid.UUID
    plan_on: date
    start_minute: int
    minutes: int
    kind: PlanKind
    subject_id: uuid.UUID | None
    subject_title: Title | None
    concept_id: uuid.UUID | None
    concept_title: Title | None
    reasons: list[Reason]
    status: Literal["planned", "done", "skipped"]
    pinned: bool


class PlanDay(DTO):
    on: date
    items: list[PlanItemView]
    study_minutes: int


class Plan(DTO):
    today: date
    days: list[PlanDay]
    needs_availability: bool
    overload_minutes: int = Field(description="Work with a deadline that did not fit. Shown, never hidden.")


class PlanRequest(DTO):
    days: int = Field(default=7, ge=1, le=14)


class PlanItemUpdate(DTO):
    status: Literal["planned", "done", "skipped"] | None = None
    plan_on: date | None = None
    start_minute: int | None = Field(default=None, ge=0, le=1435)
    minutes: int | None = Field(default=None, ge=5, le=240)
    pinned: bool | None = None


class MissionView(DTO):
    id: uuid.UUID
    slot: int
    kind: MissionKind
    subject_id: uuid.UUID | None
    concept_id: uuid.UUID | None
    concept_title: Title | None
    target: int
    progress: int
    reasons: list[Reason]
    completed_at: datetime | None


class Missions(DTO):
    on: date
    items: list[MissionView]


class AchievementView(DTO):
    id: uuid.UUID
    kind: AchievementKind
    code: str
    subject_id: uuid.UUID | None
    concept_id: uuid.UUID | None
    title: Title | None
    evidence: dict[str, Any]
    earned_at: datetime


class Achievements(DTO):
    items: list[AchievementView]
