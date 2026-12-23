from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from ascend_api.core.http import DTO

DocumentKind = Literal["study_guide", "exam", "exam_solution", "other"]
Visibility = Literal["everyone", "staff", "private"]
Tone = Literal["key", "question", "definition"]
NoteBody = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]


class DocumentView(DTO):
    id: uuid.UUID
    subject_id: uuid.UUID
    kind: DocumentKind
    title: str
    year: int | None
    origin: Literal["synthetic", "library", "upload"]
    visibility: Visibility
    page_count: int
    paired_document_id: uuid.UUID | None
    has_file: bool
    has_text: bool
    locked: bool = Field(description="A solutions paper stays locked until its exam has been attempted.")
    editable: bool
    updated_at: datetime


class Library(DTO):
    items: list[DocumentView]


class HighlightView(DTO):
    id: uuid.UUID
    page_number: int
    start_offset: int
    end_offset: int
    quote: str
    tone: Tone
    comment: str | None


class PageView(DTO):
    document_id: uuid.UUID
    page_number: int
    section: str | None
    body: str
    confidence: float | None = Field(description="Extraction confidence; null when the text was typed, not scanned.")
    highlights: list[HighlightView]


class PageOutline(DTO):
    page_number: int
    section: str | None


class DocumentDetail(DocumentView):
    outline: list[PageOutline]


class HighlightCreate(DTO):
    page_number: int = Field(ge=1)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=1)
    tone: Tone = "key"
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None


class NoteView(DTO):
    id: uuid.UUID
    subject_id: uuid.UUID | None
    concept_id: uuid.UUID | None
    document_id: uuid.UUID | None
    page_number: int | None
    body: str
    created_at: datetime
    updated_at: datetime


class NotePage(DTO):
    items: list[NoteView]
    next_cursor: str | None


class NoteCreate(DTO):
    body: NoteBody
    subject_id: uuid.UUID | None = None
    concept_id: uuid.UUID | None = None
    document_id: uuid.UUID | None = None
    page_number: int | None = Field(default=None, ge=1)


class NoteUpdate(DTO):
    body: NoteBody


class SearchHit(DTO):
    document_id: uuid.UUID
    document_title: str
    kind: DocumentKind
    subject_id: uuid.UUID
    page_number: int
    section: str | None
    snippet: list[str] = Field(description="Alternating plain and matched text, starting with plain text.")
    synthetic: bool


class SearchResults(DTO):
    items: list[SearchHit]


class DocumentUpdate(DTO):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)] | None = None
    year: int | None = Field(default=None, ge=1990, le=2100)
    kind: DocumentKind | None = None
    visibility: Visibility | None = None
    paired_document_id: uuid.UUID | None = None
