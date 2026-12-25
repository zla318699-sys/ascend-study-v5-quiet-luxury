"""In-process domain events. Modules announce facts; the composition root decides who listens.

Handlers run inside the publisher's transaction, so a fact and its consequences commit together or not at all.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal, cast

if TYPE_CHECKING:
    from .context import Ctx

Origin = Literal["session", "review", "practice", "exam", "lab"]
Result = Literal["correct", "partial", "incorrect", "needs_review"]


@dataclass(frozen=True, slots=True)
class EvidenceRecorded:
    """One graded, server-verified answer. Everything the product claims about mastery comes from these."""

    attempt_id: uuid.UUID
    learner_id: uuid.UUID
    question_id: uuid.UUID
    concept_id: uuid.UUID
    subject_id: uuid.UUID
    origin: Origin
    result: Result
    score: float
    difficulty: int
    confidence: int | None
    response_ms: int | None
    expected_ms: int
    at: datetime
    question_kind: str
    error_tags: tuple[str, ...] = ()
    wording_flagged: bool = False


@dataclass(frozen=True, slots=True)
class ConceptCompleted:
    """A study session reached its scheduling step for this concept."""

    learner_id: uuid.UUID
    concept_id: uuid.UUID
    subject_id: uuid.UUID
    session_id: uuid.UUID
    at: datetime


@dataclass(frozen=True, slots=True)
class MasteryChanged:
    learner_id: uuid.UUID
    concept_id: uuid.UUID
    subject_id: uuid.UUID
    before: str
    after: str
    score: float
    at: datetime


@dataclass(frozen=True, slots=True)
class ExamAnswerGraded:
    """One answered exam question, published when the exam is handed in. Learning turns it into evidence."""

    exam_attempt_id: uuid.UUID
    question_id: uuid.UUID
    concept_id: uuid.UUID
    subject_id: uuid.UUID
    question_kind: str
    difficulty: int
    expected_ms: int
    answer: dict[str, Any]
    result: Result
    score: float
    tags: tuple[str, ...]
    confidence: int | None
    at: datetime


@dataclass(frozen=True, slots=True)
class ExamGraded:
    learner_id: uuid.UUID
    exam_id: uuid.UUID
    attempt_id: uuid.UUID
    subject_id: uuid.UUID
    percent: float
    at: datetime


@dataclass(frozen=True, slots=True)
class LabCompleted:
    learner_id: uuid.UUID
    run_id: uuid.UUID
    lab_id: str
    scenario_id: str
    predictions_total: int
    predictions_correct: int
    at: datetime


Event = EvidenceRecorded | ConceptCompleted | MasteryChanged | ExamAnswerGraded | ExamGraded | LabCompleted
Handler = Callable[["Ctx", Any], None]


@dataclass
class EventBus:
    handlers: dict[type[Any], list[Handler]] = field(default_factory=lambda: defaultdict(list))

    def subscribe(self, event_type: type[Any], handler: Handler) -> None:
        self.handlers[event_type].append(handler)

    def publish(self, ctx: Ctx, event: Event) -> None:
        for handler in self.handlers.get(cast(type[Any], type(event)), []):
            handler(ctx, event)
