from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Index, SmallInteger, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ascend_api.core.models import LearnerRow, TenantRow, refs


class Department(TenantRow):
    __tablename__ = "departments"
    rls = "custom"

    name: Mapped[str] = mapped_column(String(120))
    head_id: Mapped[uuid.UUID | None]

    __table_args__ = refs(UniqueConstraint("tenant_id", "name"), head_id="memberships?")


class ClassGroup(TenantRow):
    __tablename__ = "class_groups"
    rls = "custom"

    department_id: Mapped[uuid.UUID | None]
    subject_id: Mapped[uuid.UUID]
    teacher_id: Mapped[uuid.UUID | None]
    name: Mapped[str] = mapped_column(String(120))
    term: Mapped[str] = mapped_column(String(60))

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "name", "term"),
        Index(None, "tenant_id", "teacher_id"),
        department_id="departments?",
        subject_id="subjects",
        teacher_id="memberships?",
    )


class ClassMember(LearnerRow):
    __tablename__ = "class_members"
    rls = "custom"

    class_id: Mapped[uuid.UUID]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "class_id", "learner_id"),
        Index(None, "tenant_id", "learner_id"),
        learner_id="memberships",
        class_id="class_groups",
    )


class Assignment(TenantRow):
    __tablename__ = "assignments"
    rls = "custom"

    class_id: Mapped[uuid.UUID]
    author_id: Mapped[uuid.UUID | None]
    title: Mapped[str] = mapped_column(String(200))
    instructions: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(10))
    concept_id: Mapped[uuid.UUID | None]
    exam_id: Mapped[uuid.UUID | None]
    lab_id: Mapped[str | None] = mapped_column(String(40))
    target: Mapped[int] = mapped_column(SmallInteger)
    due_at: Mapped[datetime]
    status: Mapped[str] = mapped_column(String(10))
    published_at: Mapped[datetime | None]

    __table_args__ = refs(
        CheckConstraint("kind IN ('concept','exam','lab')", name="kind"),
        CheckConstraint("status IN ('draft','published','closed')", name="status"),
        CheckConstraint("status = 'draft' OR published_at IS NOT NULL", name="published"),
        CheckConstraint(
            "(kind = 'concept' AND concept_id IS NOT NULL) OR (kind = 'exam' AND exam_id IS NOT NULL)"
            " OR (kind = 'lab' AND lab_id IS NOT NULL)",
            name="subject",
        ),
        Index(None, "tenant_id", "class_id", "due_at"),
        class_id="class_groups",
        author_id="memberships?",
        concept_id="concepts",
        exam_id="exams",
    )


class ScheduleSlot(TenantRow):
    __tablename__ = "schedule_slots"
    rls = "custom"

    class_id: Mapped[uuid.UUID]
    weekday: Mapped[int] = mapped_column(SmallInteger)
    start_minute: Mapped[int] = mapped_column(SmallInteger)
    end_minute: Mapped[int] = mapped_column(SmallInteger)
    room: Mapped[str] = mapped_column(String(60))

    __table_args__ = refs(
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday"),
        CheckConstraint("start_minute >= 0 AND end_minute <= 1440 AND end_minute > start_minute", name="range"),
        Index(None, "tenant_id", "weekday"),
        class_id="class_groups",
    )
