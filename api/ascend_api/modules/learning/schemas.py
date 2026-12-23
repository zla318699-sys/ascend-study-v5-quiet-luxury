from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from ascend_api.core.http import DTO
from ascend_api.core.reasons import Reason
from ascend_api.core.shared import Title
from ascend_api.modules.academic.figures import Visual
from ascend_api.modules.academic.schemas import ConceptBrief, ConceptLink, ExplanationView
from ascend_api.modules.assessment.schemas import FeedbackView, PracticeAnswer, QuestionView

from .diagnosis import MistakeKind, RemedyStep
from .machine import Mode, Step
from .mastery import State


class MasteryView(DTO):
    concept_id: uuid.UUID
    state: State
    score: float
    attempts: int
    correct: int
    distinct_days: int
    last_attempt_at: datetime | None
    mastered_at: datetime | None
    missing: dict[str, int] = Field(description="What verified mastery still needs, for example {'days': 1}.")


class SubjectProgress(DTO):
    subject_id: uuid.UUID
    code: str
    title: Title
    summary: str
    lab_id: str | None
    total: int
    mastered: int
    review: int
    learning: int
    weak: int
    unseen: int
    stage: int = Field(ge=0, le=4, description="World stage. Grows with verified mastery only.")
    accuracy: float | None = Field(description="Share of correct answers over the last 40 graded attempts.")
    attempts: int


class UniverseNode(ConceptBrief):
    mastery: MasteryView
    ready: bool = Field(description="Every prerequisite is at least under review or mastered.")


class UniverseEdge(DTO):
    from_id: uuid.UUID
    to_id: uuid.UUID
    kind: Literal["prerequisite", "related"]
    reason: str


class Universe(DTO):
    subjects: list[SubjectProgress]
    nodes: list[UniverseNode]
    edges: list[UniverseEdge]


# ------------------------------------------------------------------ mistakes
class SuspectView(DTO):
    kind: MistakeKind
    weight: float = Field(description="Ranks the suspicions. It is not a probability.")
    reasons: list[Reason]
    detail: str | None


class MistakeView(DTO):
    id: uuid.UUID
    concept_id: uuid.UUID
    concept_title: Title
    subject_id: uuid.UUID
    question: QuestionView
    suspects: list[SuspectView]
    confirmed_kind: MistakeKind | None
    status: Literal["suspected", "confirmed", "resolved"]
    occurrences: int
    correct_since: int
    learner_note: str | None
    remedy: list[RemedyStep] = Field(description="Empty until the learner confirms the diagnosis.")
    updated_at: datetime


class Mistakes(DTO):
    items: list[MistakeView]
    open_count: int
    by_kind: dict[MistakeKind, int]


class MistakeConfirmation(DTO):
    kind: MistakeKind
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None


class PracticeOutcome(DTO):
    feedback: FeedbackView
    mistake: MistakeView | None
    mastery: MasteryView


class NextQuestion(DTO):
    question: QuestionView | None
    reasons: list[Reason]


# ------------------------------------------------------------------ sessions
class SessionStart(DTO):
    concept_id: uuid.UUID
    mode: Mode = "focus"
    goal: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""
    minutes: int = Field(default=30, ge=5, le=120)
    # The learner's own strategy profile. The client sends it, so a session can be started differently for once.
    explanation: Literal["steps", "analogy", "visual", "practice"] = "steps"
    challenge: Literal["gentle", "steady", "hard"] = "steady"


class SessionAdvance(DTO):
    expected_step: Step = Field(description="The step the client is showing. A mismatch means another tab moved on.")
    reread: bool = False


class SessionAnswer(PracticeAnswer):
    expected_step: Literal["answer"] = "answer"


class ModeRulesView(DTO):
    questions: int
    reteach_loops: int
    hints: bool
    timer: bool
    nova: bool


class SessionResult(DTO):
    answered: int
    correct: int
    minutes: int
    before: State
    after: MasteryView


class StudySessionView(DTO):
    """Everything the current step may show and nothing it must hide: no explanation while recalling."""

    id: uuid.UUID
    concept: ConceptBrief
    subject_title: Title
    mode: Mode
    rules: ModeRulesView
    goal: str
    planned_minutes: int
    step: Step
    progress: float
    status: Literal["active", "paused", "completed", "abandoned"]
    started_at: datetime
    active_seconds: int
    question_number: int
    explanation: ExplanationView | None
    visual: Visual | None
    question: QuestionView | None
    feedback: FeedbackView | None
    mistake: MistakeView | None
    links: list[ConceptLink]
    result: SessionResult | None


class CurrentSession(DTO):
    session: StudySessionView | None


class SessionSummary(DTO):
    id: uuid.UUID
    concept_id: uuid.UUID
    concept_title: Title
    subject_id: uuid.UUID
    mode: Mode
    status: Literal["active", "paused", "completed", "abandoned"]
    step: Step
    started_at: datetime
    minutes: int


class SessionHistory(DTO):
    items: list[SessionSummary]
