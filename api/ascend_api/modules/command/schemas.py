from __future__ import annotations

import uuid
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from ascend_api.core.http import DTO
from ascend_api.core.shared import Title
from ascend_api.modules.academic.schemas import ConceptBrief, SubjectView
from ascend_api.modules.materials.schemas import NoteView, SearchHit

from .intents import Intent

Request = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Ask(DTO):
    text: Request


class Suggestion(DTO):
    intent: Intent
    title: Title | None = Field(description="The subject or concept the request names.")
    confidence: Literal["low", "medium", "high"]
    confirm_token: str | None = Field(
        description="Present when the action changes stored data. It runs only when the person confirms it."
    )


class Interpretation(DTO):
    suggestions: list[Suggestion]


class Confirm(DTO):
    token: Annotated[str, StringConstraints(min_length=20, max_length=4000)]


class Outcome(DTO):
    kind: Literal["study", "exam", "plan", "exam_date", "end_session"]
    session_id: uuid.UUID | None = None
    exam_id: uuid.UUID | None = None
    planned: int | None = None


class Search(DTO):
    subjects: list[SubjectView]
    concepts: list[ConceptBrief]
    pages: list[SearchHit]
    notes: list[NoteView]
