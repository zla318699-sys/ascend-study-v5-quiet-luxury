from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from ascend_api.core.http import DTO
from ascend_api.core.reasons import Reason
from ascend_api.core.shared import Title
from ascend_api.modules.learning.diagnosis import MistakeKind

EngineName = Literal[
    "tutor",
    "memory",
    "planner",
    "examiner",
    "diagnostician",
    "visualizer",
    "simulator",
    "strategist",
    "analyst",
    "verifier",
]
Confidence = Literal["low", "medium", "high"]
AdviceKind = Literal[
    "learn_next",
    "review_due",
    "set_availability",
    "set_exam_dates",
    "build_plan",
    "take_mock",
    "confirm_mistake",
    "repair_mistake",
    "see_it",
    "try_lab",
    "slow_down",
    "trust_yourself",
    "accuracy_up",
    "accuracy_down",
    "one_more_day",
]


class Target(DTO):
    subject_id: uuid.UUID | None = None
    concept_id: uuid.UUID | None = None
    mistake_id: uuid.UUID | None = None
    lab_id: str | None = None
    scenario_id: str | None = None


class Recommendation(DTO):
    code: str = Field(description="Stable identity, so a decision about it can be remembered.")
    engine: EngineName
    kind: AdviceKind
    priority: float
    title: Title | None = Field(description="The concept or subject this is about.")
    target: Target
    reasons: list[Reason] = Field(min_length=1)
    confidence: Confidence = Field(description="How much evidence stands behind it.")
    evidence_count: int
    minutes: int | None


class Withheld(DTO):
    """What the Verifier refused to show, so silence is explained as well."""

    engine: EngineName
    kind: AdviceKind
    why: Literal["not_enough_evidence", "dismissed", "prerequisite_missing", "duplicate", "already_done"]


class Readiness(DTO):
    """A range, never a promise. Untouched concepts widen it; more graded answers narrow it."""

    subject_id: uuid.UUID
    title: Title
    low: int
    high: int
    coverage: float
    attempts: int
    exam_on: date | None
    confidence: Confidence
    weakest: list[Title]


class Calibration(DTO):
    answered: int = Field(description="Answers given with a stated confidence in the last 60 days.")
    sure_and_right: float | None
    unsure_but_right: float | None
    verdict: Literal["not_enough", "balanced", "overconfident", "underconfident"]


class Trend(DTO):
    recent: float | None
    previous: float | None
    recent_count: int
    previous_count: int


class HourBand(DTO):
    band: Literal["morning", "afternoon", "evening", "night"]
    answered: int
    accuracy: float


class StrategyProfile(DTO):
    explanation: Literal["steps", "analogy", "visual", "practice"] = "steps"
    chunk: Literal["small", "medium", "large"] = "small"
    challenge: Literal["gentle", "steady", "hard"] = "steady"
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


class CortexView(DTO):
    generated_at: datetime
    recommendations: list[Recommendation]
    withheld: list[Withheld]
    readiness: list[Readiness]
    calibration: Calibration
    trend: Trend
    hours: list[HourBand]
    mistakes_by_kind: dict[MistakeKind, int]
    profile: StrategyProfile


class Decision(DTO):
    code: Annotated[str, StringConstraints(min_length=3, max_length=120)]
    engine: EngineName
    decision: Literal["accepted", "dismissed", "snoozed"]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class DecisionEntry(DTO):
    """A past decision with the advice exactly as it was shown, reasons included."""

    id: uuid.UUID
    at: datetime
    decision: Literal["accepted", "dismissed", "snoozed"]
    note: str | None
    quiet_until: datetime | None
    advice: Recommendation


class DecisionLog(DTO):
    items: list[DecisionEntry]
    next_cursor: str | None


class RescueItem(DTO):
    concept_id: uuid.UUID
    title: Title
    minutes: int
    score: float
    gain: float = Field(description="Share of the subject's importance this step can still win.")
    reasons: list[Reason]


class RescuePlan(DTO):
    subject_id: uuid.UUID
    minutes: int
    items: list[RescueItem]
    covered: float = Field(description="Importance covered after the plan, from 0 to 1.")
    left_out: list[Title]
