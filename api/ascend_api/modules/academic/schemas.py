from __future__ import annotations

import uuid
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from ascend_api.core.http import DTO
from ascend_api.core.shared import Source, Title

from .figures import Visual

Variant = Literal["primary", "alternate", "analogy", "mnemonic"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]


class SubjectView(DTO):
    id: uuid.UUID
    code: str
    title: Title
    summary: str
    lab_id: str | None
    concept_count: int
    document_count: int


class Subjects(DTO):
    items: list[SubjectView]


class ConceptBrief(DTO):
    id: uuid.UUID
    code: str
    subject_id: uuid.UUID
    chapter_id: uuid.UUID
    title: Title
    difficulty: int
    importance: int
    minutes: int
    lab_id: str | None
    lab_scenario: str | None
    synthetic: bool


class ChapterView(DTO):
    id: uuid.UUID
    title: Title
    concepts: list[ConceptBrief]


class SubjectOutline(DTO):
    subject: SubjectView
    chapters: list[ChapterView]


class ExplanationView(DTO):
    id: uuid.UUID
    variant: Variant
    body: str
    source: Source | None
    synthetic: bool
    author_name: str | None
    published: bool
    editable: bool


class ConceptLink(DTO):
    id: uuid.UUID
    title: Title
    subject_id: uuid.UUID
    reason: str


class ConceptDetail(ConceptBrief):
    chapter_title: Title
    summary: str
    visual: Visual | None
    explanations: list[ExplanationView]
    prerequisites: list[ConceptLink]
    unlocks: list[ConceptLink]
    related: list[ConceptLink]


class ChapterSave(DTO):
    title_ar: Name
    title_en: Name


class ConceptSave(DTO):
    """Staff write the curriculum from their own source. The app never invents one."""

    chapter_id: uuid.UUID
    title_ar: Name
    title_en: Name
    summary: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1000)]
    difficulty: int = Field(default=2, ge=1, le=5)
    importance: int = Field(default=3, ge=1, le=5)
    minutes: int = Field(default=20, ge=5, le=60)
    lab_id: Annotated[str, StringConstraints(pattern=r"^[a-z-]{1,40}$")] | None = None
    lab_scenario: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,60}$")] | None = None
    visual: Visual | None = None


class LinkSave(DTO):
    concept_id: uuid.UUID
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]


class ConceptLinks(DTO):
    prerequisites: list[LinkSave] = Field(default=[], max_length=12)
    related: list[LinkSave] = Field(default=[], max_length=12)


class ExplanationDraft(DTO):
    variant: Variant
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=6000)]
    document_id: uuid.UUID | None = None
    page_number: int | None = Field(default=None, ge=1)
    published: bool = True
