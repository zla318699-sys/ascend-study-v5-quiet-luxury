from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import CheckConstraint, Index, SmallInteger, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ascend_api.core.models import TenantRow, refs


class Subject(TenantRow):
    __tablename__ = "subjects"
    rls = "shared"

    code: Mapped[str] = mapped_column(String(40))
    title_ar: Mapped[str] = mapped_column(String(120))
    title_en: Mapped[str] = mapped_column(String(120))
    summary_ar: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(SmallInteger)
    lab_id: Mapped[str | None] = mapped_column(String(40))

    __table_args__ = (UniqueConstraint("tenant_id", "code"),)


class Chapter(TenantRow):
    __tablename__ = "chapters"
    rls = "shared"

    subject_id: Mapped[uuid.UUID]
    title_ar: Mapped[str] = mapped_column(String(160))
    title_en: Mapped[str] = mapped_column(String(160))
    sort_order: Mapped[int] = mapped_column(SmallInteger)

    __table_args__ = refs(Index(None, "tenant_id", "subject_id", "sort_order"), subject_id="subjects")


class Concept(TenantRow):
    __tablename__ = "concepts"
    rls = "shared"

    subject_id: Mapped[uuid.UUID]
    chapter_id: Mapped[uuid.UUID]
    code: Mapped[str] = mapped_column(String(80))
    title_ar: Mapped[str] = mapped_column(String(160))
    title_en: Mapped[str] = mapped_column(String(160))
    summary_ar: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[int] = mapped_column(SmallInteger)
    importance: Mapped[int] = mapped_column(SmallInteger)
    minutes: Mapped[int] = mapped_column(SmallInteger)
    sort_order: Mapped[int] = mapped_column(SmallInteger)
    lab_id: Mapped[str | None] = mapped_column(String(40))
    lab_scenario: Mapped[str | None] = mapped_column(String(60))
    visual: Mapped[dict[str, Any] | None]
    synthetic: Mapped[bool]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "code"),
        CheckConstraint("difficulty BETWEEN 1 AND 5 AND importance BETWEEN 1 AND 5", name="scales"),
        Index(None, "tenant_id", "chapter_id", "sort_order"),
        Index(None, "tenant_id", "subject_id"),
        subject_id="subjects",
        chapter_id="chapters",
    )


class ConceptEdge(TenantRow):
    """from_id must be understood before to_id when kind is 'prerequisite'; 'related' has no direction."""

    __tablename__ = "concept_edges"
    rls = "shared"

    from_id: Mapped[uuid.UUID]
    to_id: Mapped[uuid.UUID]
    kind: Mapped[str] = mapped_column(String(16))
    reason_ar: Mapped[str] = mapped_column(Text)

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "from_id", "to_id"),
        CheckConstraint("kind IN ('prerequisite','related')", name="kind"),
        CheckConstraint("from_id <> to_id", name="distinct"),
        Index(None, "tenant_id", "to_id"),
        from_id="concepts",
        to_id="concepts",
    )


class Explanation(TenantRow):
    __tablename__ = "explanations"
    rls = "custom"

    concept_id: Mapped[uuid.UUID]
    variant: Mapped[str] = mapped_column(String(16))
    body: Mapped[str] = mapped_column(Text)
    document_id: Mapped[uuid.UUID | None]
    page_number: Mapped[int | None]
    author_id: Mapped[uuid.UUID | None]
    published: Mapped[bool] = mapped_column(server_default="true")
    synthetic: Mapped[bool]

    __table_args__ = refs(
        CheckConstraint("variant IN ('primary','alternate','analogy','mnemonic')", name="variant"),
        Index(None, "tenant_id", "concept_id"),
        concept_id="concepts",
        document_id="documents?",
        author_id="memberships?",
    )
