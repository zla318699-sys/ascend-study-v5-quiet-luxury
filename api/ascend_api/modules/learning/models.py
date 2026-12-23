from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ascend_api.core.models import LearnerRow, refs

RESULTS = "('correct','partial','incorrect','needs_review')"
MISTAKE_KINDS = (
    "forgetting",
    "confusion",
    "misunderstanding",
    "application",
    "phrasing",
    "recurrence",
    "prerequisite",
    "interpretation",
)


class StudySession(LearnerRow):
    __tablename__ = "study_sessions"
    rls = "learner"

    subject_id: Mapped[uuid.UUID]
    concept_id: Mapped[uuid.UUID]
    mode: Mapped[str] = mapped_column(String(12))
    goal: Mapped[str] = mapped_column(String(300))
    planned_minutes: Mapped[int] = mapped_column(SmallInteger)
    step: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(12))
    state: Mapped[dict[str, Any]]
    started_at: Mapped[datetime]
    resumed_at: Mapped[datetime | None]
    active_seconds: Mapped[int] = mapped_column(Integer, server_default="0")
    finished_at: Mapped[datetime | None]

    __table_args__ = refs(
        CheckConstraint("mode IN ('focus','explore','revision','exam','relaxed','challenge')", name="mode"),
        CheckConstraint("status IN ('active','paused','completed','abandoned')", name="status"),
        Index(None, "tenant_id", "learner_id", "started_at"),
        Index(
            "uq_study_sessions_one_open",
            "tenant_id",
            "learner_id",
            unique=True,
            postgresql_where="status IN ('active','paused')",
        ),
        learner_id="memberships",
        subject_id="subjects",
        concept_id="concepts",
    )


class RecallAttempt(LearnerRow):
    """Append-only evidence. The row is written before grading, which is what unlocks the solution."""

    __tablename__ = "recall_attempts"
    rls = "learner"

    question_id: Mapped[uuid.UUID]
    concept_id: Mapped[uuid.UUID]
    subject_id: Mapped[uuid.UUID]
    session_id: Mapped[uuid.UUID | None]
    exam_attempt_id: Mapped[uuid.UUID | None]
    origin: Mapped[str] = mapped_column(String(10))
    answer: Mapped[dict[str, Any]]
    result: Mapped[str | None] = mapped_column(String(12))
    score: Mapped[float | None] = mapped_column(Numeric(4, 3, asdecimal=False))
    confidence: Mapped[int | None] = mapped_column(SmallInteger)
    response_ms: Mapped[int | None] = mapped_column(Integer)
    difficulty: Mapped[int] = mapped_column(SmallInteger)
    wording_flagged: Mapped[bool] = mapped_column(Boolean, server_default="false")
    feedback: Mapped[dict[str, Any] | None]
    idempotency_key: Mapped[str] = mapped_column(String(80))
    at: Mapped[datetime]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "learner_id", "idempotency_key"),
        CheckConstraint("origin IN ('session','review','practice','exam','lab')", name="origin"),
        CheckConstraint(f"result IS NULL OR result IN {RESULTS}", name="result"),
        CheckConstraint("confidence IS NULL OR confidence BETWEEN 1 AND 3", name="confidence"),
        Index(None, "tenant_id", "learner_id", "at"),
        Index(None, "tenant_id", "learner_id", "concept_id", "at"),
        Index(None, "tenant_id", "learner_id", "question_id"),
        learner_id="memberships",
        question_id="questions",
        concept_id="concepts",
        subject_id="subjects",
        session_id="study_sessions?",
        exam_attempt_id="exam_attempts?",
    )


class MasteryState(LearnerRow):
    __tablename__ = "mastery_states"
    rls = "learner"

    concept_id: Mapped[uuid.UUID]
    subject_id: Mapped[uuid.UUID]
    state: Mapped[str] = mapped_column(String(10))
    score: Mapped[float] = mapped_column(Numeric(4, 3, asdecimal=False))
    attempts: Mapped[int]
    correct: Mapped[int]
    distinct_days: Mapped[int]
    last_result: Mapped[str] = mapped_column(String(12))
    last_attempt_at: Mapped[datetime]
    mastered_at: Mapped[datetime | None]
    updated_at: Mapped[datetime]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "learner_id", "concept_id"),
        CheckConstraint("state IN ('learning','weak','review','mastered')", name="state"),
        CheckConstraint("score BETWEEN 0 AND 1", name="score"),
        learner_id="memberships",
        concept_id="concepts",
        subject_id="subjects",
    )


class Mistake(LearnerRow):
    """Mistake DNA: suspicion first, the learner confirms, and only then a targeted remedy."""

    __tablename__ = "mistakes"
    rls = "learner"

    concept_id: Mapped[uuid.UUID]
    subject_id: Mapped[uuid.UUID]
    question_id: Mapped[uuid.UUID]
    last_attempt_id: Mapped[uuid.UUID]
    suspects: Mapped[list[Any]]
    confirmed_kind: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(12))
    occurrences: Mapped[int] = mapped_column(SmallInteger)
    correct_since: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    learner_note: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime]
    resolved_at: Mapped[datetime | None]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "learner_id", "question_id"),
        CheckConstraint("status IN ('suspected','confirmed','resolved')", name="status"),
        CheckConstraint(
            f"confirmed_kind IS NULL OR confirmed_kind IN {MISTAKE_KINDS}", name="confirmed_kind"
        ),
        CheckConstraint(
            "status = 'suspected' OR confirmed_kind IS NOT NULL OR status = 'resolved'", name="confirm"
        ),
        Index(None, "tenant_id", "learner_id", "status"),
        learner_id="memberships",
        concept_id="concepts",
        subject_id="subjects",
        question_id="questions",
        last_attempt_id="recall_attempts",
    )
