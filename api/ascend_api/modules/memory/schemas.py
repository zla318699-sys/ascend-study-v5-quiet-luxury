from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from ascend_api.core.http import DTO
from ascend_api.core.reasons import Reason
from ascend_api.modules.academic.schemas import ConceptBrief
from ascend_api.modules.assessment.schemas import QuestionView
from ascend_api.modules.learning.schemas import PracticeOutcome

from .scheduler import Rating

Risk = Literal["low", "medium", "high"]
Place = Literal["desk", "library", "computer", "whiteboard", "clock", "calendar", "cabinet", "window"]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class ReviewItemView(DTO):
    id: uuid.UUID
    concept: ConceptBrief
    due_on: date
    days_overdue: int = Field(description="Negative when the review is still ahead.")
    step: int
    interval_days: int
    lapses: int
    risk: Risk = Field(description="Rule-based band from time elapsed and lapses. Not a measured probability.")
    reasons: list[Reason]


class DayLoad(DTO):
    on: date
    count: int


class MemoryOverview(DTO):
    today: date
    due: list[ReviewItemView]
    upcoming: list[DayLoad]
    items: list[ReviewItemView]
    reviews_done: int
    retention: float | None = Field(description="Share of reviews in the last 30 days that were not forgotten.")
    intervals: list[int]


class ReviewCard(DTO):
    item: ReviewItemView
    question: QuestionView


class NextReview(DTO):
    rating: Rating
    due_on: date
    interval_days: int
    step: int
    reasons: list[Reason]


class ReviewOutcome(PracticeOutcome):
    next: NextReview | None


class ReviewLogView(DTO):
    at: datetime
    rating: Rating
    interval_days: int
    due_on: date
    reasons: list[Reason]


class ConceptSchedule(DTO):
    item: ReviewItemView | None
    log: list[ReviewLogView]


class MindmapNodeView(DTO):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    concept_id: uuid.UUID | None
    label: str
    link_label: str | None
    x: float | None
    y: float | None


class Mindmap(DTO):
    subject_id: uuid.UUID
    nodes: list[MindmapNodeView]


class MindmapNodeCreate(DTO):
    subject_id: uuid.UUID
    parent_id: uuid.UUID | None = None
    concept_id: uuid.UUID | None = None
    label: Label
    link_label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None


class MindmapNodeUpdate(DTO):
    parent_id: uuid.UUID | None = None
    label: Label | None = None
    link_label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    x: float | None = Field(default=None, ge=-20_000, le=20_000)
    y: float | None = Field(default=None, ge=-20_000, le=20_000)


class LocusView(DTO):
    id: uuid.UUID
    place: Place
    position: int
    concept: ConceptBrief
    image: str


class Palace(DTO):
    loci: list[LocusView]


class LocusPut(DTO):
    place: Place
    position: int = Field(ge=0, le=5)
    concept_id: uuid.UUID
    image: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]
