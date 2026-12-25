from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import CheckConstraint, Index, Numeric, SmallInteger, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ascend_api.core.models import LearnerRow, refs


class ReviewItem(LearnerRow):
    __tablename__ = "review_items"
    rls = "learner"

    concept_id: Mapped[uuid.UUID]
    subject_id: Mapped[uuid.UUID]
    step: Mapped[int] = mapped_column(SmallInteger)
    interval_days: Mapped[int] = mapped_column(SmallInteger)
    due_on: Mapped[date]
    anchored_on: Mapped[date]
    lapses: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    last_reviewed_at: Mapped[datetime | None]
    last_question_id: Mapped[uuid.UUID | None]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "learner_id", "concept_id"),
        CheckConstraint("interval_days BETWEEN 1 AND 365", name="interval"),
        CheckConstraint("due_on > anchored_on", name="due"),
        Index(None, "tenant_id", "learner_id", "due_on"),
        learner_id="memberships",
        concept_id="concepts",
        subject_id="subjects",
        last_question_id="questions?",
    )


class ReviewLog(LearnerRow):
    __tablename__ = "review_logs"
    rls = "learner"

    item_id: Mapped[uuid.UUID]
    concept_id: Mapped[uuid.UUID]
    attempt_id: Mapped[uuid.UUID]
    grade: Mapped[str] = mapped_column(String(6))
    step_before: Mapped[int] = mapped_column(SmallInteger)
    step_after: Mapped[int] = mapped_column(SmallInteger)
    interval_days: Mapped[int] = mapped_column(SmallInteger)
    due_on: Mapped[date]
    reasons: Mapped[list[Any]]
    at: Mapped[datetime]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "attempt_id"),
        CheckConstraint("grade IN ('again','hard','good','easy')", name="grade"),
        Index(None, "tenant_id", "learner_id", "at"),
        learner_id="memberships",
        item_id="review_items",
        concept_id="concepts",
        attempt_id="recall_attempts",
    )


class MindmapNode(LearnerRow):
    __tablename__ = "mindmap_nodes"
    rls = "private"

    subject_id: Mapped[uuid.UUID]
    parent_id: Mapped[uuid.UUID | None]
    concept_id: Mapped[uuid.UUID | None]
    label: Mapped[str] = mapped_column(String(200))
    link_label: Mapped[str | None] = mapped_column(String(200))
    x: Mapped[float | None] = mapped_column(Numeric(8, 2, asdecimal=False))
    y: Mapped[float | None] = mapped_column(Numeric(8, 2, asdecimal=False))
    sort_order: Mapped[int] = mapped_column(SmallInteger, server_default="0")

    __table_args__ = refs(
        Index(None, "tenant_id", "learner_id", "subject_id"),
        Index(
            "uq_mindmap_nodes_concept",
            "tenant_id",
            "learner_id",
            "concept_id",
            unique=True,
            postgresql_where="concept_id IS NOT NULL",
        ),
        learner_id="memberships",
        subject_id="subjects",
        parent_id="mindmap_nodes",
        concept_id="concepts?",
    )


class PalaceLocus(LearnerRow):
    """A memory-palace station: a real object of the Study Room holding one concept and the learner's image."""

    __tablename__ = "palace_loci"
    rls = "private"

    place: Mapped[str] = mapped_column(String(24))
    position: Mapped[int] = mapped_column(SmallInteger)
    concept_id: Mapped[uuid.UUID]
    image: Mapped[str] = mapped_column(Text)

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "learner_id", "place", "position"),
        UniqueConstraint("tenant_id", "learner_id", "concept_id"),
        CheckConstraint(
            "place IN ('desk','library','computer','whiteboard','clock','calendar','cabinet','window')",
            name="place",
        ),
        learner_id="memberships",
        concept_id="concepts",
    )
