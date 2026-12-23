"""Study Library: guides, exams and solutions per subject, with search, notes, highlights and safe uploads."""

from __future__ import annotations

import hashlib
import os
import secrets
import uuid
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import cast

from sqlalchemy import delete, func, select, tuple_, update
from sqlalchemy.exc import IntegrityError

from ascend_api.core import audit
from ascend_api.core.context import Ctx
from ascend_api.core.http import ApiError, Issue, refusal
from ascend_api.core.query import find, find_mine, mine, within
from ascend_api.core.shared import Source
from ascend_api.core.text import normalize, search_text, stem, tokens

from . import pdf, schemas
from .models import Document, DocumentPage, Highlight, Note

PageRef = tuple[uuid.UUID | None, int | None]


# ------------------------------------------------------------------ library
def _view(ctx: Ctx, row: Document, unlocked: bool) -> schemas.DocumentView:
    own = row.owner_id == ctx.member_id
    return schemas.DocumentView(
        id=row.id,
        subject_id=row.subject_id,
        kind=cast(schemas.DocumentKind, row.kind),
        title=row.title,
        year=row.year,
        origin=row.origin,
        visibility=cast(schemas.Visibility, row.visibility),
        page_count=row.page_count,
        paired_document_id=row.paired_document_id,
        has_file=row.storage_key is not None,
        has_text=row.extraction != "none",
        locked=not unlocked,
        editable=own or (ctx.is_admin and row.visibility != "private"),
        updated_at=row.updated_at,
    )


def _unlocked(ctx: Ctx, rows: Iterable[Document]) -> set[uuid.UUID]:
    """Only a learner's own attempt opens a solutions paper; the page policy in the database agrees with this."""
    open_ids, papers = set(), []
    for row in rows:
        if row.kind != "exam_solution" or ctx.is_staff or row.owner_id == ctx.member_id:
            open_ids.add(row.id)
        else:
            papers.append(row.id)
    if papers:
        unlocked = select(Document.id).where(
            Document.tenant_id == ctx.tenant_id,
            Document.id.in_(papers),
            func.ascend.solution_paper_unlocked(Document.id),
        )
        open_ids |= set(ctx.db.scalars(unlocked))
    return open_ids


def library(ctx: Ctx, subject_id: uuid.UUID | None, kind: schemas.DocumentKind | None) -> schemas.Library:
    query = within(ctx, Document)
    if subject_id:
        query = query.where(Document.subject_id == subject_id)
    if kind:
        query = query.where(Document.kind == kind)
    rows = ctx.db.scalars(query.order_by(Document.kind, Document.year.desc().nulls_last(), Document.title)).all()
    unlocked = _unlocked(ctx, rows)
    return schemas.Library(items=[_view(ctx, row, row.id in unlocked) for row in rows])


def document(ctx: Ctx, document_id: uuid.UUID) -> schemas.DocumentDetail:
    row = find(ctx, Document, document_id)
    unlocked = row.id in _unlocked(ctx, [row])
    pages = ctx.db.execute(
        select(DocumentPage.page_number, DocumentPage.section)
        .where(DocumentPage.tenant_id == ctx.tenant_id, DocumentPage.document_id == document_id)
        .order_by(DocumentPage.page_number)
    )
    outline = [schemas.PageOutline(page_number=page.page_number, section=page.section) for page in pages]
    return schemas.DocumentDetail(**_view(ctx, row, unlocked).model_dump(), outline=outline)


def _page(ctx: Ctx, document_id: uuid.UUID, page_number: int) -> DocumentPage:
    row = find(ctx, Document, document_id)
    if row.id not in _unlocked(ctx, [row]):
        raise ApiError("attempt_required")
    page = ctx.db.scalars(
        within(ctx, DocumentPage).where(
            DocumentPage.document_id == document_id, DocumentPage.page_number == page_number
        )
    ).one_or_none()
    if page is None:
        raise ApiError("not_found")
    return page


def page(ctx: Ctx, document_id: uuid.UUID, page_number: int) -> schemas.PageView:
    row = _page(ctx, document_id, page_number)
    marks = ctx.db.scalars(mine(ctx, Highlight).where(Highlight.page_id == row.id).order_by(Highlight.start_offset))
    return schemas.PageView(
        document_id=document_id,
        page_number=row.page_number,
        section=row.section,
        body=row.body,
        confidence=row.confidence,
        highlights=[_highlight(mark, row.page_number) for mark in marks],
    )


def sources(ctx: Ctx, refs: Iterable[PageRef]) -> dict[PageRef, Source]:
    """Citations for many (document, page) pairs at once. Documents the caller cannot see are left out."""
    wanted = {ref for ref in refs if ref[0] is not None}
    if not wanted:
        return {}
    ids = {ref[0] for ref in wanted}
    documents = {row.id: row for row in ctx.db.scalars(within(ctx, Document).where(Document.id.in_(ids)))}
    sections = {
        (row.document_id, row.page_number): row.section
        for row in ctx.db.execute(
            select(DocumentPage.document_id, DocumentPage.page_number, DocumentPage.section).where(
                DocumentPage.tenant_id == ctx.tenant_id,
                tuple_(DocumentPage.document_id, DocumentPage.page_number).in_(
                    [ref for ref in wanted if ref[1] is not None]
                ),
            )
        )
    }
    return {
        ref: Source(
            document_id=row.id,
            title=row.title,
            page_number=ref[1],
            section=sections.get((row.id, ref[1] or 0)),
            synthetic=row.origin == "synthetic",
        )
        for ref in wanted
        if (row := documents.get(cast(uuid.UUID, ref[0])))
    }


# ------------------------------------------------------------------ search
def search(ctx: Ctx, query: str, subject_id: uuid.UUID | None = None, limit: int = 20) -> list[schemas.SearchHit]:
    words = tokens(query)[:8]
    if not words:
        return []
    wanted = func.to_tsquery("simple", " & ".join(f"'{word.replace(chr(39), '')}':*" for word in words))
    rank = func.ts_rank(DocumentPage.search_vector, wanted)
    statement = (
        select(DocumentPage, Document)
        .join(Document, (Document.tenant_id == DocumentPage.tenant_id) & (Document.id == DocumentPage.document_id))
        .where(DocumentPage.tenant_id == ctx.tenant_id, DocumentPage.search_vector.op("@@")(wanted))
        .order_by(rank.desc(), Document.title, DocumentPage.page_number)
        .limit(limit)
    )
    if subject_id:
        statement = statement.where(Document.subject_id == subject_id)
    return [
        schemas.SearchHit(
            document_id=doc.id,
            document_title=doc.title,
            kind=cast(schemas.DocumentKind, doc.kind),
            subject_id=doc.subject_id,
            page_number=found.page_number,
            section=found.section,
            snippet=snippet(found.body, words),
            synthetic=doc.origin == "synthetic",
        )
        for found, doc in ctx.db.execute(statement)
    ]


def snippet(body: str, words: list[str], width: int = 26) -> list[str]:
    """Alternating plain/matched pieces, so the client can mark hits without receiving any markup."""
    parts = body.split()
    hits = [
        any(stem(piece).startswith(word) for word in words for piece in normalize(part).strip(".,،؛:()«»!؟").split("-"))
        for part in parts
    ]
    first = next((index for index, hit in enumerate(hits) if hit), 0)
    start = max(0, first - 6)
    pieces, matched = [""], False
    for part, hit in list(zip(parts, hits, strict=True))[start : start + width]:
        if hit != matched:
            pieces.append("")
            matched = hit
        pieces[-1] += part + " "
    pieces[-1] = pieces[-1].rstrip()
    return pieces


# ------------------------------------------------------------------ notes and highlights
def _note(row: Note) -> schemas.NoteView:
    fields = schemas.NoteView.model_fields
    return schemas.NoteView(**{name: getattr(row, name) for name in fields})


def notes(
    ctx: Ctx,
    subject_id: uuid.UUID | None,
    concept_id: uuid.UUID | None,
    document_id: uuid.UUID | None,
    before: tuple[datetime, uuid.UUID] | None,
    limit: int,
) -> tuple[list[schemas.NoteView], bool]:
    query = mine(ctx, Note)
    for column, value in (
        (Note.subject_id, subject_id),
        (Note.concept_id, concept_id),
        (Note.document_id, document_id),
    ):
        if value:
            query = query.where(column == value)
    if before:
        query = query.where(tuple_(Note.updated_at, Note.id) < before)
    rows = ctx.db.scalars(query.order_by(Note.updated_at.desc(), Note.id.desc()).limit(limit + 1)).all()
    return [_note(row) for row in rows[:limit]], len(rows) > limit


def find_notes(ctx: Ctx, words: str, limit: int) -> list[schemas.NoteView]:
    """The learner's own notes that contain every word. Notes are short and few, so this reads them directly."""
    wanted = set(tokens(words))
    if not wanted:
        return []
    rows = ctx.db.scalars(mine(ctx, Note).order_by(Note.updated_at.desc()).limit(500))
    return [_note(row) for row in rows if wanted <= set(tokens(row.body))][:limit]


def add_note(ctx: Ctx, new: schemas.NoteCreate) -> schemas.NoteView:
    if new.document_id:
        find(ctx, Document, new.document_id)
    row = Note(
        tenant_id=ctx.tenant_id,
        id=uuid.uuid4(),
        learner_id=ctx.member_id,
        created_at=ctx.now,
        updated_at=ctx.now,
        **new.model_dump(),
    )
    ctx.db.add(row)
    try:
        ctx.db.flush()
    except IntegrityError as error:  # a subject or concept that does not exist in this tenant
        raise refusal("concept_id" if new.concept_id else "subject_id", "unknown_reference") from error
    return _note(row)


def edit_note(ctx: Ctx, note_id: uuid.UUID, change: schemas.NoteUpdate) -> schemas.NoteView:
    row = find_mine(ctx, Note, note_id)
    row.body, row.updated_at = change.body, ctx.now
    ctx.db.flush()
    return _note(row)


def delete_note(ctx: Ctx, note_id: uuid.UUID) -> None:
    ctx.db.delete(find_mine(ctx, Note, note_id))


def _highlight(row: Highlight, page_number: int) -> schemas.HighlightView:
    return schemas.HighlightView(
        id=row.id,
        page_number=page_number,
        start_offset=row.start_offset,
        end_offset=row.end_offset,
        quote=row.quote,
        tone=cast(schemas.Tone, row.tone),
        comment=row.comment,
    )


def add_highlight(ctx: Ctx, document_id: uuid.UUID, new: schemas.HighlightCreate) -> schemas.HighlightView:
    target = _page(ctx, document_id, new.page_number)
    quote = target.body[new.start_offset : new.end_offset]
    if new.end_offset > len(target.body) or not quote.strip() or len(quote) > 2000:
        raise ApiError("invalid_request", details=[Issue(field="end_offset", code="range")])
    row = Highlight(
        tenant_id=ctx.tenant_id,
        id=uuid.uuid4(),
        learner_id=ctx.member_id,
        page_id=target.id,
        start_offset=new.start_offset,
        end_offset=new.end_offset,
        quote=quote,
        tone=new.tone,
        comment=new.comment,
    )
    ctx.db.add(row)
    ctx.db.flush()
    return _highlight(row, target.page_number)


def delete_highlight(ctx: Ctx, highlight_id: uuid.UUID) -> None:
    ctx.db.delete(find_mine(ctx, Highlight, highlight_id))


# ------------------------------------------------------------------ files
def upload(
    ctx: Ctx, data: bytes, title: str, subject_id: uuid.UUID, kind: schemas.DocumentKind, visibility: schemas.Visibility
) -> schemas.DocumentView:
    if visibility != "private" and not ctx.is_staff:
        raise ApiError("forbidden")
    if len(data) > ctx.app.settings.max_upload_bytes:
        raise ApiError("file_too_large")
    try:
        content = pdf.inspect(data, ctx.app.settings.max_pdf_pages)
    except pdf.Rejected as error:
        raise ApiError("file_rejected", details=[Issue(field="file", code=error.code)]) from error
    digest = hashlib.sha256(data).hexdigest()
    twin = within(ctx, Document).where(Document.sha256 == digest, Document.owner_id == ctx.member_id)
    if known := ctx.db.scalars(twin).first():
        return _view(ctx, known, True)
    row = store(ctx, content, digest, title=title, subject_id=subject_id, kind=kind, visibility=visibility)
    _write_file(ctx.app.settings.storage_dir, cast(str, row.storage_key), data)
    audit.record(ctx, "document.uploaded", target=("document", row.id), kind=kind, pages=row.page_count)
    return _view(ctx, row, True)


def store(
    ctx: Ctx,
    content: pdf.Extracted,
    digest: str,
    *,
    title: str,
    subject_id: uuid.UUID,
    kind: schemas.DocumentKind,
    visibility: schemas.Visibility,
) -> Document:
    row = Document(
        tenant_id=ctx.tenant_id,
        id=uuid.uuid4(),
        subject_id=subject_id,
        kind=kind,
        title=title,
        origin="upload",
        visibility=visibility,
        owner_id=ctx.member_id,
        page_count=len(content.pages),
        sha256=digest,
        storage_key=f"{secrets.token_hex(24)}.pdf",
        extraction="text" if content.has_text else "none",
        updated_at=ctx.now,
    )
    ctx.db.add(row)
    try:
        ctx.db.flush()
    except IntegrityError as error:
        raise ApiError("invalid_request", details=[Issue(field="subject_id", code="unknown")]) from error
    for number, body in enumerate(content.pages, 1):
        if body:
            ctx.db.add(
                DocumentPage(
                    tenant_id=ctx.tenant_id,
                    id=uuid.uuid4(),
                    document_id=row.id,
                    page_number=number,
                    body=body,
                    search_text=search_text(body),
                )
            )
    ctx.db.flush()
    return row


def _write_file(folder: Path, key: str, data: bytes) -> None:
    """Outside the web root, under a random name, readable by the service account only."""
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(folder / key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)


def file_path(ctx: Ctx, document_id: uuid.UUID) -> Path:
    row = find(ctx, Document, document_id)
    if row.id not in _unlocked(ctx, [row]):
        raise ApiError("attempt_required")
    path = ctx.app.settings.storage_dir / row.storage_key if row.storage_key else None
    if path is None or not path.is_file():
        raise ApiError("not_found")
    return path


def edit_document(ctx: Ctx, document_id: uuid.UUID, change: schemas.DocumentUpdate) -> schemas.DocumentView:
    row = find(ctx, Document, document_id)
    values = change.model_dump(exclude_unset=True)
    if not _view(ctx, row, True).editable or (values.get("visibility", "private") != "private" and not ctx.is_staff):
        raise ApiError("forbidden")
    if values.get("paired_document_id"):
        paired = find(ctx, Document, values["paired_document_id"])
        if paired.kind != "exam" or values.get("kind", row.kind) != "exam_solution":
            raise ApiError("invalid_request", details=[Issue(field="paired_document_id", code="pairing")])
    if any(value is None for name, value in values.items() if name in {"title", "kind", "visibility"}):
        raise refusal("title", "missing")
    if values:
        ctx.db.execute(
            update(Document)
            .where(Document.tenant_id == ctx.tenant_id, Document.id == document_id)
            .values(**values, updated_at=ctx.now)
        )
        audit.record(ctx, "document.updated", target=("document", document_id), fields=sorted(values))
        ctx.db.refresh(row)
    return _view(ctx, row, True)


def delete_document(ctx: Ctx, document_id: uuid.UUID) -> None:
    row = find(ctx, Document, document_id)
    key = row.storage_key
    removed = ctx.db.execute(
        delete(Document).where(Document.tenant_id == ctx.tenant_id, Document.id == document_id).returning(Document.id)
    ).scalar_one_or_none()
    if removed is None:
        raise ApiError("forbidden")
    audit.record(ctx, "document.deleted", target=("document", document_id))
    if key:
        (ctx.app.settings.storage_dir / key).unlink(missing_ok=True)


def subject_counts(ctx: Ctx) -> dict[uuid.UUID, int]:
    rows = ctx.db.execute(
        select(Document.subject_id, func.count())
        .where(Document.tenant_id == ctx.tenant_id)
        .group_by(Document.subject_id)
    )
    return {row[0]: row[1] for row in rows}
