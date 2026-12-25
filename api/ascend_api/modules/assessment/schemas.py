from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from ascend_api.core.http import DTO
from ascend_api.core.shared import Source, Title

Slug = Annotated[str, StringConstraints(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")]
Line = Annotated[str, StringConstraints(min_length=1, max_length=600)]
Entry = Annotated[str, StringConstraints(max_length=300)]
QuestionKind = Literal["mcq", "true_false", "cloze", "ordering", "matching", "short", "simulation", "code_trace", "sql"]
ResultName = Literal["correct", "partial", "incorrect", "needs_review"]


class Choice(DTO):
    id: Slug
    text: Line


# ------------------------------------------------------------------ what the learner sees
class McqPayload(DTO):
    kind: Literal["mcq"] = "mcq"
    options: list[Choice] = Field(min_length=2, max_length=8)
    multiple: bool = False


class TrueFalsePayload(DTO):
    kind: Literal["true_false"] = "true_false"


class ClozePayload(DTO):
    """The text marks each blank as [[id]]."""

    kind: Literal["cloze"] = "cloze"
    text: Annotated[str, StringConstraints(min_length=4, max_length=1200)]
    blanks: list[Slug] = Field(min_length=1, max_length=8)


class OrderingPayload(DTO):
    kind: Literal["ordering"] = "ordering"
    items: list[Choice] = Field(min_length=3, max_length=8)


class MatchingPayload(DTO):
    kind: Literal["matching"] = "matching"
    left: list[Choice] = Field(min_length=2, max_length=8)
    right: list[Choice] = Field(min_length=2, max_length=8)


class ShortPayload(DTO):
    kind: Literal["short"] = "short"
    min_words: int = Field(default=6, ge=1, le=60)


class SimulationPayload(DTO):
    """Predict what the lab will do. The expected value is checked against the real engine in the test suite."""

    kind: Literal["simulation"] = "simulation"
    lab_id: Slug
    scenario_id: Slug
    options: list[Choice] = Field(min_length=2, max_length=8)


class CodeTracePayload(DTO):
    kind: Literal["code_trace"] = "code_trace"
    language: Literal["vb"] = "vb"
    code: Annotated[str, StringConstraints(min_length=4, max_length=2000)]
    fields: list[Choice] = Field(min_length=1, max_length=6)


class SqlPayload(DTO):
    kind: Literal["sql"] = "sql"
    dataset: Slug


Payload = Annotated[
    McqPayload
    | TrueFalsePayload
    | ClozePayload
    | OrderingPayload
    | MatchingPayload
    | ShortPayload
    | SimulationPayload
    | CodeTracePayload
    | SqlPayload,
    Field(discriminator="kind"),
]


# ------------------------------------------------------------------ what the learner sends
class McqAnswer(DTO):
    kind: Literal["mcq"] = "mcq"
    option_ids: list[Slug] = Field(min_length=1, max_length=8)


class TrueFalseAnswer(DTO):
    kind: Literal["true_false"] = "true_false"
    value: bool
    justification: Annotated[str, StringConstraints(max_length=1000)] = ""


class ClozeAnswer(DTO):
    kind: Literal["cloze"] = "cloze"
    blanks: dict[Slug, Entry] = Field(min_length=1, max_length=8)


class OrderingAnswer(DTO):
    kind: Literal["ordering"] = "ordering"
    order: list[Slug] = Field(min_length=3, max_length=8)


class MatchingAnswer(DTO):
    kind: Literal["matching"] = "matching"
    pairs: dict[Slug, Slug] = Field(min_length=1, max_length=8)


class ShortAnswer(DTO):
    kind: Literal["short"] = "short"
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class SimulationAnswer(DTO):
    kind: Literal["simulation"] = "simulation"
    option_id: Slug


class CodeTraceAnswer(DTO):
    kind: Literal["code_trace"] = "code_trace"
    fields: dict[Slug, Entry] = Field(min_length=1, max_length=6)


class SqlAnswer(DTO):
    kind: Literal["sql"] = "sql"
    sql: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class DontKnow(DTO):
    """An honest "I don't know" is an attempt: it is graded as incorrect and unlocks the explanation."""

    kind: Literal["unknown"] = "unknown"


Answer = Annotated[
    McqAnswer
    | TrueFalseAnswer
    | ClozeAnswer
    | OrderingAnswer
    | MatchingAnswer
    | ShortAnswer
    | SimulationAnswer
    | CodeTraceAnswer
    | SqlAnswer
    | DontKnow,
    Field(discriminator="kind"),
]


# ------------------------------------------------------------------ solutions
class RubricIdea(DTO):
    id: Slug
    label: Line
    points: float = Field(default=1, gt=0, le=10)
    any_of: list[Line] = Field(min_length=1, max_length=12)


class SolutionBody(DTO):
    """Stored answer key. Which fields are set depends on the question kind; validate_solution checks them."""

    option_ids: list[Slug] | None = None
    value: bool | None = None
    blanks: dict[Slug, list[Entry]] | None = None
    order: list[Slug] | None = None
    pairs: dict[Slug, Slug] | None = None
    model_answer: str | None = None
    fields: dict[Slug, list[Entry]] | None = None
    sql: str | None = None
    ordered: bool = False


class QuestionView(DTO):
    """Never carries the solution. There is no field for it, so it cannot leak by accident."""

    id: uuid.UUID
    subject_id: uuid.UUID
    concept_id: uuid.UUID
    concept_title: Title
    prompt: str
    payload: Payload
    hint: str | None
    difficulty: int
    expected_seconds: int
    source: Source | None
    synthetic: bool


class PartView(DTO):
    id: str
    label: str
    ok: bool


class FeedbackView(DTO):
    """Returned only after an attempt is stored."""

    attempt_id: uuid.UUID
    question_id: uuid.UUID
    result: ResultName
    score: float
    parts: list[PartView]
    note: str | None = Field(description="Machine code of the grading note, for example order_differs.")
    solution: SolutionBody
    explanation: str
    source: Source | None


# ------------------------------------------------------------------ question bank and authoring
class QuestionPage(DTO):
    items: list[QuestionView]
    total: int
    next_offset: int | None


class QuestionDraft(DTO):
    concept_id: uuid.UUID
    prompt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=2000)]
    payload: Payload
    solution: SolutionBody
    explanation: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=3000)]
    rubric: list[RubricIdea] = Field(default=[], max_length=10)
    hint: Annotated[str, StringConstraints(max_length=500)] | None = None
    difficulty: int = Field(ge=1, le=5)
    expected_seconds: int = Field(default=60, ge=10, le=900)
    purpose: Literal["practice", "exam", "both"] = "both"
    status: Literal["draft", "published"] = "draft"
    document_id: uuid.UUID | None = None
    page_number: int | None = Field(default=None, ge=1)


class AuthoredQuestion(DTO):
    question: QuestionView
    solution: SolutionBody
    explanation: str
    rubric: list[RubricIdea]
    purpose: Literal["practice", "exam", "both"]
    status: Literal["draft", "published", "archived"]
    author_name: str | None
    editable: bool


class AuthoredPage(DTO):
    items: list[AuthoredQuestion]
    total: int
    next_offset: int | None


class QuestionStatus(DTO):
    status: Literal["draft", "published", "archived"]


class PracticeAnswer(DTO):
    answer: Answer
    confidence: int | None = Field(default=None, ge=1, le=3)
    response_ms: int | None = Field(default=None, ge=0, le=3_600_000)
    wording_flagged: bool = False
    idempotency_key: Annotated[str, StringConstraints(min_length=8, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")]


# ------------------------------------------------------------------ exams
class ExamView(DTO):
    id: uuid.UUID
    subject_id: uuid.UUID
    title: str
    kind: Literal["historical", "mock", "custom", "class"]
    minutes: int
    year: int | None
    question_count: int
    total_points: float
    status: Literal["draft", "published", "archived"]
    synthetic: bool
    attempts: int
    best_percent: float | None


class CustomExam(DTO):
    subject_id: uuid.UUID
    question_count: int = Field(ge=3, le=30)
    minutes: int = Field(ge=5, le=180)
    focus: Literal["balanced", "weak", "adaptive"] = "balanced"


class ExamDraft(DTO):
    subject_id: uuid.UUID
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    minutes: int = Field(ge=5, le=300)
    kind: Literal["mock", "class"]
    question_ids: list[uuid.UUID] = Field(min_length=1, max_length=60)
    publish: bool = True


class ExamItem(DTO):
    position: int
    points: float
    question: QuestionView
    answer: Answer | None
    revision: int
    saved_at: datetime | None
    flagged: bool
    confidence: int | None


class AttemptView(DTO):
    id: uuid.UUID
    exam_id: uuid.UUID
    title: str
    subject_id: uuid.UUID
    status: Literal["in_progress", "submitted", "graded"]
    started_at: datetime
    deadline_at: datetime
    server_now: datetime
    remaining_seconds: int
    items: list[ExamItem]
    synthetic: bool


class ExamAnswerSave(DTO):
    answer: Answer | None
    revision: int = Field(ge=1, le=1_000_000, description="Client counter; the server keeps the highest one.")
    flagged: bool = False
    confidence: int | None = Field(default=None, ge=1, le=3)


class AnswerReceipt(DTO):
    """Proof that the server stored this revision. The client shows an answer as saved only after this."""

    question_id: uuid.UUID
    revision: int
    saved_at: datetime
    remaining_seconds: int


class ResultItem(DTO):
    position: int
    points: float
    earned: float | None
    question: QuestionView
    answer: Answer | None
    feedback: FeedbackView | None


class ConceptScore(DTO):
    concept_id: uuid.UUID
    title: Title
    earned: float
    points: float


class ExamResult(DTO):
    attempt_id: uuid.UUID
    exam_id: uuid.UUID
    title: str
    subject_id: uuid.UUID
    status: Literal["submitted", "graded"]
    submitted_by: Literal["learner", "deadline"]
    submitted_at: datetime
    minutes_used: int
    earned: float
    max_score: float
    percent: float
    waiting_for_review: int
    items: list[ResultItem]
    by_concept: list[ConceptScore]
    synthetic: bool


class AttemptSummary(DTO):
    id: uuid.UUID
    exam_id: uuid.UUID
    title: str
    subject_id: uuid.UUID
    status: Literal["in_progress", "submitted", "graded"]
    started_at: datetime
    percent: float | None


class TopicFrequency(DTO):
    concept_id: uuid.UUID
    title: Title
    appearances: int
    papers: int
    years: list[int]


class FrequencyReport(DTO):
    """Counts of past papers only. It describes history and never predicts a question."""

    subject_id: uuid.UUID
    papers: int
    synthetic: bool
    topics: list[TopicFrequency]


class ReviewQueueItem(DTO):
    answer_id: uuid.UUID
    attempt_id: uuid.UUID
    learner_id: uuid.UUID
    learner_name: str
    exam_title: str
    question: QuestionView
    answer: Answer
    points: float
    model_answer: str | None
    rubric: list[RubricIdea]
    suggested: float
    submitted_at: datetime


class ManualGrade(DTO):
    points: float = Field(ge=0)
    comment: Annotated[str, StringConstraints(max_length=1000)] = ""


class SqlTable(DTO):
    columns: list[str]
    rows: list[list[str | int | float | None]]
    truncated: bool


class ExamDateView(DTO):
    subject_id: uuid.UUID
    exam_on: date
    priority: int = Field(default=2, ge=1, le=3)


class ExamDates(DTO):
    items: list[ExamDateView] = Field(max_length=30)


class SqlRun(DTO):
    dataset: Slug
    sql: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
