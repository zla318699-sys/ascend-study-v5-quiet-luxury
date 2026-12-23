"""Small types used by several modules."""

from __future__ import annotations

import uuid

from .http import DTO


class Title(DTO):
    """Interface names exist in both languages. Lesson text itself stays in the language it was written in."""

    ar: str
    en: str


class Source(DTO):
    """Where a statement comes from. synthetic marks demo content that is not the official curriculum."""

    document_id: uuid.UUID
    title: str
    page_number: int | None
    section: str | None
    synthetic: bool
