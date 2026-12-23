from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints

from ascend_api.core.http import DTO
from ascend_api.core.shared import Source, Title

Variant = Literal["primary", "alternate", "analogy", "mnemonic"]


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
    visual: dict[str, Any] | None = Field(description="Declarative figure for the Visual Explanation Studio.")
    explanations: list[ExplanationView]
    prerequisites: list[ConceptLink]
    unlocks: list[ConceptLink]
    related: list[ConceptLink]


class ExplanationDraft(DTO):
    variant: Variant
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=6000)]
    document_id: uuid.UUID | None = None
    page_number: int | None = Field(default=None, ge=1)
    published: bool = True
