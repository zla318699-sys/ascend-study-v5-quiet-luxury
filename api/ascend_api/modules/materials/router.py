from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import FileResponse

from ascend_api.core.context import Member, Student
from ascend_api.core.guard import Throttle
from ascend_api.core.http import refusal
from ascend_api.modules.identity.service import decode_cursor, encode_cursor

from . import schemas, service

router = APIRouter()
Id = uuid.UUID


@router.get("/library", operation_id="getLibrary")
def get_library(ctx: Member, subject_id: Id | None = None, kind: schemas.DocumentKind | None = None) -> schemas.Library:
    return service.library(ctx, subject_id, kind)


@router.get("/library/search", operation_id="searchLibrary")
def search_library(
    ctx: Member, q: Annotated[str, Query(min_length=2, max_length=120)], subject_id: Id | None = None
) -> schemas.SearchResults:
    return schemas.SearchResults(items=service.search(ctx, q, subject_id))


@router.post(
    "/library", operation_id="uploadDocument", status_code=201, dependencies=[Depends(Throttle("upload", 20, 3600))]
)
def upload_document(
    ctx: Member,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form(min_length=2, max_length=200)],
    subject_id: Annotated[Id, Form()],
    kind: Annotated[schemas.DocumentKind, Form()] = "other",
    visibility: Annotated[schemas.Visibility, Form()] = "private",
) -> schemas.DocumentView:
    # Read one byte past the limit: enough to know the file is too large without holding all of it.
    data = file.file.read(ctx.app.settings.max_upload_bytes + 1)
    return service.upload(ctx, data, title.strip(), subject_id, kind, visibility)


@router.get("/library/{document_id}", operation_id="getDocument")
def get_document(document_id: Id, ctx: Member) -> schemas.DocumentDetail:
    return service.document(ctx, document_id)


@router.patch("/library/{document_id}", operation_id="updateDocument")
def update_document(document_id: Id, body: schemas.DocumentUpdate, ctx: Member) -> schemas.DocumentView:
    return service.edit_document(ctx, document_id, body)


@router.delete("/library/{document_id}", operation_id="deleteDocument", status_code=204)
def delete_document(document_id: Id, ctx: Member) -> None:
    service.delete_document(ctx, document_id)


@router.get("/library/{document_id}/file", operation_id="downloadDocument", response_class=FileResponse)
def download_document(document_id: Id, ctx: Member) -> FileResponse:
    return FileResponse(
        service.file_path(ctx, document_id),
        media_type="application/pdf",
        filename="document.pdf",
        headers={"Content-Security-Policy": "sandbox; default-src 'none'", "Cache-Control": "no-store"},
    )


@router.get("/library/{document_id}/pages/{page_number}", operation_id="getPage")
def get_page(document_id: Id, page_number: int, ctx: Member) -> schemas.PageView:
    return service.page(ctx, document_id, page_number)


@router.post("/library/{document_id}/highlights", operation_id="addHighlight", status_code=201)
def add_highlight(document_id: Id, body: schemas.HighlightCreate, ctx: Student) -> schemas.HighlightView:
    return service.add_highlight(ctx, document_id, body)


@router.delete("/highlights/{highlight_id}", operation_id="deleteHighlight", status_code=204)
def delete_highlight(highlight_id: Id, ctx: Student) -> None:
    service.delete_highlight(ctx, highlight_id)


@router.get("/notes", operation_id="listNotes")
def list_notes(
    ctx: Student,
    subject_id: Id | None = None,
    concept_id: Id | None = None,
    document_id: Id | None = None,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> schemas.NotePage:
    before = None
    if cursor:
        moment, last = decode_cursor(cursor, 2)
        try:
            before = (datetime.fromisoformat(moment), uuid.UUID(last))
        except ValueError as error:
            raise refusal("cursor", "unknown_cursor") from error
    items, more = service.notes(ctx, subject_id, concept_id, document_id, before, limit)
    following = encode_cursor(items[-1].updated_at.isoformat(), str(items[-1].id)) if more else None
    return schemas.NotePage(items=items, next_cursor=following)


@router.post("/notes", operation_id="addNote", status_code=201)
def add_note(body: schemas.NoteCreate, ctx: Student) -> schemas.NoteView:
    return service.add_note(ctx, body)


@router.patch("/notes/{note_id}", operation_id="updateNote")
def update_note(note_id: Id, body: schemas.NoteUpdate, ctx: Student) -> schemas.NoteView:
    return service.edit_note(ctx, note_id, body)


@router.delete("/notes/{note_id}", operation_id="deleteNote", status_code=204)
def delete_note(note_id: Id, ctx: Student) -> None:
    service.delete_note(ctx, note_id)
