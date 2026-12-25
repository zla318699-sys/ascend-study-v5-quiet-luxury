from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ascend_api.core.models import NOW, SCHEMA, LearnerRow, TenantRow, refs

QUESTION_KINDS = (
    "mcq",
    "true_false",
    "cloze",
    "ordering",
    "matching",
    "short",
    "simulation",
    "code_trace",
    "sql",
)


class Question(TenantRow):
    """The prompt side only. The solution lives in its own table behind its own row policy."""

    __tablename__ = "questions"
    rls = "custom"

    subject_id: Mapped[uuid.UUID]
    concept_id: Mapped[uuid.UUID]
    code: Mapped[str | None] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(16))
    prompt: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]]
    hint: Mapped[str | None] = mapped_column(Text)
    difficulty: Mapped[int] = mapped_column(SmallInteger)
    expected_seconds: Mapped[int] = mapped_column(SmallInteger)
    purpose: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(10))
    document_id: Mapped[uuid.UUID | None]
    page_number: Mapped[int | None]
    author_id: Mapped[uuid.UUID | None]
    synthetic: Mapped[bool]
    updated_at: Mapped[datetime] = mapped_column(server_default=NOW)

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "code"),
        CheckConstraint(f"kind IN {QUESTION_KINDS}", name="kind"),
        CheckConstraint("difficulty BETWEEN 1 AND 5", name="difficulty"),
        CheckConstraint("purpose IN ('practice','exam','both')", name="purpose"),
        CheckConstraint("status IN ('draft','published','archived')", name="status"),
        Index(None, "tenant_id", "concept_id", "status"),
        Index(None, "tenant_id", "subject_id"),
        subject_id="subjects",
        concept_id="concepts",
        document_id="documents?",
        author_id="memberships?",
    )


class QuestionSolution(TenantRow):
    """id equals the question id. A learner reads it only after an attempt exists: the policy enforces that."""

    __tablename__ = "question_solutions"
    rls = "custom"

    answer: Mapped[dict[str, Any]]
    explanation: Mapped[str] = mapped_column(Text)
    rubric: Mapped[list[Any]]
    error_tags: Mapped[dict[str, Any]]

    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "id"],
            [f"{SCHEMA}.questions.tenant_id", f"{SCHEMA}.questions.id"],
            ondelete="CASCADE",
        ),
    )


class Exam(TenantRow):
    __tablename__ = "exams"
    rls = "custom"

    subject_id: Mapped[uuid.UUID]
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(12))
    minutes: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(String(10))
    year: Mapped[int | None] = mapped_column(SmallInteger)
    document_id: Mapped[uuid.UUID | None]
    owner_id: Mapped[uuid.UUID | None]
    question_count: Mapped[int] = mapped_column(SmallInteger)
    total_points: Mapped[float] = mapped_column(Numeric(7, 2, asdecimal=False))
    synthetic: Mapped[bool]

    __table_args__ = refs(
        CheckConstraint("kind IN ('historical','mock','custom','class')", name="kind"),
        CheckConstraint("status IN ('draft','published','archived')", name="status"),
        CheckConstraint("minutes BETWEEN 1 AND 300", name="minutes"),
        Index(None, "tenant_id", "subject_id", "status"),
        subject_id="subjects",
        document_id="documents?",
        owner_id="memberships?",
    )


class ExamQuestion(TenantRow):
    __tablename__ = "exam_questions"
    rls = "custom"

    exam_id: Mapped[uuid.UUID]
    question_id: Mapped[uuid.UUID]
    position: Mapped[int] = mapped_column(SmallInteger)
    points: Mapped[float] = mapped_column(Numeric(6, 2, asdecimal=False))

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "exam_id", "question_id"),
        UniqueConstraint("tenant_id", "exam_id", "position"),
        CheckConstraint("points > 0", name="points"),
        Index(None, "tenant_id", "question_id"),
        exam_id="exams",
        question_id="questions",
    )
    # A learner may create an exam but not read its questions back, so the insert must not ask for the new row.
    __mapper_args__ = {"eager_defaults": False}  # noqa: RUF012


class ExamAttempt(LearnerRow):
    """The server owns the clock: deadline_at is fixed at start and never comes from the client."""

    __tablename__ = "exam_attempts"
    rls = "learner"

    exam_id: Mapped[uuid.UUID]
    status: Mapped[str] = mapped_column(String(12))
    started_at: Mapped[datetime]
    deadline_at: Mapped[datetime]
    submitted_at: Mapped[datetime | None]
    submitted_by: Mapped[str | None] = mapped_column(String(8))
    score: Mapped[float | None] = mapped_column(Numeric(7, 2, asdecimal=False))
    max_score: Mapped[float] = mapped_column(Numeric(7, 2, asdecimal=False))

    __table_args__ = refs(
        CheckConstraint("status IN ('in_progress','submitted','graded')", name="status"),
        CheckConstraint("submitted_by IS NULL OR submitted_by IN ('learner','deadline')", name="submitted_by"),
        CheckConstraint("deadline_at > started_at", name="deadline"),
        Index(None, "tenant_id", "learner_id", "status"),
        Index(
            "uq_exam_attempts_one_running",
            "tenant_id",
            "learner_id",
            unique=True,
            postgresql_where="status = 'in_progress'",
        ),
        learner_id="memberships",
        exam_id="exams",
    )


class ExamAnswer(LearnerRow):
    __tablename__ = "exam_answers"
    rls = "learner"

    attempt_id: Mapped[uuid.UUID]
    question_id: Mapped[uuid.UUID]
    answer: Mapped[dict[str, Any] | None]
    revision: Mapped[int]
    saved_at: Mapped[datetime]
    confidence: Mapped[int | None] = mapped_column(SmallInteger)
    flagged: Mapped[bool] = mapped_column(server_default="false")
    result: Mapped[str | None] = mapped_column(String(12))
    points: Mapped[float | None] = mapped_column(Numeric(6, 2, asdecimal=False))
    feedback: Mapped[dict[str, Any] | None]
    graded_by: Mapped[uuid.UUID | None]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "attempt_id", "question_id"),
        CheckConstraint("result IS NULL OR result IN ('correct','partial','incorrect','needs_review')", name="result"),
        CheckConstraint("confidence IS NULL OR confidence BETWEEN 1 AND 3", name="confidence"),
        Index(None, "tenant_id", "learner_id", "question_id"),
        Index(None, "tenant_id", "result", postgresql_where="result = 'needs_review'"),
        learner_id="memberships",
        attempt_id="exam_attempts",
        question_id="questions",
        graded_by="memberships?",
    )


class ExamDate(LearnerRow):
    """The learner's real exam calendar. Reviews, plans and readiness all count towards these days."""

    __tablename__ = "exam_dates"
    rls = "learner"

    subject_id: Mapped[uuid.UUID]
    exam_on: Mapped[date]
    priority: Mapped[int] = mapped_column(SmallInteger)

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "learner_id", "subject_id"),
        CheckConstraint("priority BETWEEN 1 AND 3", name="priority"),
        learner_id="memberships",
        subject_id="subjects",
    )
