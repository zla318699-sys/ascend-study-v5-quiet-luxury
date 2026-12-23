from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import CheckConstraint, Index, SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ascend_api.core.models import LearnerRow, refs


class Availability(LearnerRow):
    __tablename__ = "availability"
    rls = "learner"

    weekday: Mapped[int] = mapped_column(SmallInteger)
    start_minute: Mapped[int] = mapped_column(SmallInteger)
    end_minute: Mapped[int] = mapped_column(SmallInteger)
    kind: Mapped[str] = mapped_column(String(8))
    energy: Mapped[str] = mapped_column(String(8))

    __table_args__ = refs(
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday"),
        CheckConstraint(
            "start_minute >= 0 AND end_minute <= 1440 AND end_minute > start_minute", name="range"
        ),
        CheckConstraint("kind IN ('study','work','sleep')", name="kind"),
        CheckConstraint("energy IN ('low','medium','high')", name="energy"),
        Index(None, "tenant_id", "learner_id", "weekday"),
        learner_id="memberships",
    )


class ExamDate(LearnerRow):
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


class PlanItem(LearnerRow):
    __tablename__ = "plan_items"
    rls = "learner"

    plan_on: Mapped[date]
    start_minute: Mapped[int] = mapped_column(SmallInteger)
    minutes: Mapped[int] = mapped_column(SmallInteger)
    kind: Mapped[str] = mapped_column(String(10))
    subject_id: Mapped[uuid.UUID | None]
    concept_id: Mapped[uuid.UUID | None]
    reasons: Mapped[list[Any]]
    status: Mapped[str] = mapped_column(String(10))
    pinned: Mapped[bool] = mapped_column(server_default="false")
    completed_at: Mapped[datetime | None]

    __table_args__ = refs(
        CheckConstraint("kind IN ('learn','review','practice','exam','lab','break')", name="kind"),
        CheckConstraint("status IN ('planned','done','skipped')", name="status"),
        CheckConstraint("minutes BETWEEN 5 AND 240 AND start_minute BETWEEN 0 AND 1435", name="time"),
        Index(None, "tenant_id", "learner_id", "plan_on", "start_minute"),
        learner_id="memberships",
        subject_id="subjects",
        concept_id="concepts",
    )


class Mission(LearnerRow):
    """Completed only by evidence recorded after it was issued, never by opening a page or by elapsed time."""

    __tablename__ = "missions"
    rls = "learner"

    mission_on: Mapped[date]
    slot: Mapped[int] = mapped_column(SmallInteger)
    kind: Mapped[str] = mapped_column(String(12))
    subject_id: Mapped[uuid.UUID | None]
    concept_id: Mapped[uuid.UUID | None]
    target: Mapped[int] = mapped_column(SmallInteger)
    progress: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    reasons: Mapped[list[Any]]
    completed_at: Mapped[datetime | None]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "learner_id", "mission_on", "slot"),
        CheckConstraint("kind IN ('understand','recall','repair','apply')", name="kind"),
        CheckConstraint("target BETWEEN 1 AND 20 AND progress BETWEEN 0 AND target", name="progress"),
        learner_id="memberships",
        subject_id="subjects",
        concept_id="concepts",
    )


class Achievement(LearnerRow):
    __tablename__ = "achievements"
    rls = "learner"

    kind: Mapped[str] = mapped_column(String(12))
    code: Mapped[str] = mapped_column(String(100))
    subject_id: Mapped[uuid.UUID | None]
    concept_id: Mapped[uuid.UUID | None]
    evidence: Mapped[dict[str, Any]]
    earned_at: Mapped[datetime]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "learner_id", "code"),
        CheckConstraint(
            "kind IN ('crystal','badge','milestone','record','collection','summit')", name="kind"
        ),
        learner_id="memberships",
        subject_id="subjects?",
        concept_id="concepts?",
    )
