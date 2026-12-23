from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Computed,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from ascend_api.core.models import NOW, LearnerRow, TenantRow, refs


class Document(TenantRow):
    """A Study Library item. Solutions stay locked for a learner until they submit the paired exam."""

    __tablename__ = "documents"
    rls = "custom"

    subject_id: Mapped[uuid.UUID]
    kind: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    year: Mapped[int | None] = mapped_column(SmallInteger)
    origin: Mapped[str] = mapped_column(String(12))
    visibility: Mapped[str] = mapped_column(String(12))
    owner_id: Mapped[uuid.UUID | None]
    paired_document_id: Mapped[uuid.UUID | None]
    page_count: Mapped[int]
    byte_size: Mapped[int | None]
    sha256: Mapped[str | None] = mapped_column(String(64))
    storage_key: Mapped[str | None] = mapped_column(String(80), unique=True)
    extraction: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[datetime] = mapped_column(server_default=NOW)

    __table_args__ = refs(
        CheckConstraint("kind IN ('study_guide','exam','exam_solution','other')", name="kind"),
        CheckConstraint("origin IN ('synthetic','library','upload')", name="origin"),
        CheckConstraint("visibility IN ('everyone','staff','private')", name="visibility"),
        CheckConstraint("visibility <> 'private' OR owner_id IS NOT NULL", name="private_owner"),
        Index(None, "tenant_id", "subject_id", "kind"),
        subject_id="subjects",
        owner_id="memberships",
        paired_document_id="documents?",
    )


class DocumentPage(TenantRow):
    __tablename__ = "document_pages"
    rls = "custom"

    document_id: Mapped[uuid.UUID]
    page_number: Mapped[int]
    section: Mapped[str | None] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3, asdecimal=False))
    search_text: Mapped[str] = mapped_column(Text)
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR, Computed("to_tsvector('pg_catalog.simple'::regconfig, search_text)", persisted=True)
    )

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "document_id", "page_number"),
        CheckConstraint("page_number > 0", name="page_number"),
        Index(None, "search_vector", postgresql_using="gin"),
        document_id="documents",
    )


class Note(LearnerRow):
    __tablename__ = "notes"
    rls = "private"

    subject_id: Mapped[uuid.UUID | None]
    concept_id: Mapped[uuid.UUID | None]
    document_id: Mapped[uuid.UUID | None]
    page_number: Mapped[int | None]
    body: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(server_default=NOW)

    __table_args__ = refs(
        Index(None, "tenant_id", "learner_id", "updated_at"),
        learner_id="memberships",
        subject_id="subjects?",
        concept_id="concepts?",
        document_id="documents?",
    )


class Highlight(LearnerRow):
    __tablename__ = "highlights"
    rls = "private"

    page_id: Mapped[uuid.UUID]
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)
    quote: Mapped[str] = mapped_column(Text)
    tone: Mapped[str] = mapped_column(String(12))
    comment: Mapped[str | None] = mapped_column(Text)

    __table_args__ = refs(
        CheckConstraint("start_offset >= 0 AND end_offset > start_offset", name="range"),
        CheckConstraint("tone IN ('key','question','definition')", name="tone"),
        Index(None, "tenant_id", "learner_id", "page_id"),
        learner_id="memberships",
        page_id="document_pages",
    )
