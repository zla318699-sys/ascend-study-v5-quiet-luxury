"""Subjects, chapters, concepts and the links between them. Every other module reads the curriculum from here."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import cast

from pydantic import TypeAdapter
from sqlalchemy import ColumnElement, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import InstrumentedAttribute

from ascend_api.core import audit
from ascend_api.core.context import Ctx
from ascend_api.core.http import ApiError, Issue, refusal
from ascend_api.core.query import find, within
from ascend_api.core.shared import Title
from ascend_api.core.text import normalize
from ascend_api.modules.identity import service as identity
from ascend_api.modules.materials import service as materials

from . import schemas
from .figures import Visual
from .models import Chapter, Concept, ConceptEdge, Explanation, Subject

VISUAL: TypeAdapter[Visual] = TypeAdapter(Visual)


@dataclass(frozen=True, slots=True)
class Edge:
    from_id: uuid.UUID
    to_id: uuid.UUID
    kind: str
    reason: str


def brief(row: Concept) -> schemas.ConceptBrief:
    return schemas.ConceptBrief(
        id=row.id,
        code=row.code,
        subject_id=row.subject_id,
        chapter_id=row.chapter_id,
        title=Title(ar=row.title_ar, en=row.title_en),
        difficulty=row.difficulty,
        importance=row.importance,
        minutes=row.minutes,
        lab_id=row.lab_id,
        lab_scenario=row.lab_scenario,
        synthetic=row.synthetic,
    )


def subjects(ctx: Ctx) -> list[schemas.SubjectView]:
    counts = dict(
        ctx.db.execute(
            select(Concept.subject_id, func.count())
            .where(Concept.tenant_id == ctx.tenant_id)
            .group_by(Concept.subject_id)
        ).all()
    )
    documents = materials.subject_counts(ctx)
    return [
        schemas.SubjectView(
            id=row.id,
            code=row.code,
            title=Title(ar=row.title_ar, en=row.title_en),
            summary=row.summary_ar,
            lab_id=row.lab_id,
            concept_count=counts.get(row.id, 0),
            document_count=documents.get(row.id, 0),
        )
        for row in ctx.db.scalars(within(ctx, Subject).order_by(Subject.sort_order, Subject.code))
    ]


def subject_titles(ctx: Ctx) -> dict[uuid.UUID, Title]:
    rows = ctx.db.execute(
        select(Subject.id, Subject.title_ar, Subject.title_en).where(Subject.tenant_id == ctx.tenant_id)
    )
    return {row.id: Title(ar=row.title_ar, en=row.title_en) for row in rows}


def outline(ctx: Ctx, subject_id: uuid.UUID) -> schemas.SubjectOutline:
    subject = next((item for item in subjects(ctx) if item.id == subject_id), None)
    if subject is None:
        raise ApiError("not_found")
    by_chapter: dict[uuid.UUID, list[schemas.ConceptBrief]] = defaultdict(list)
    for concept in concepts(ctx, subject_id=subject_id):
        by_chapter[concept.chapter_id].append(concept)
    chapters = ctx.db.scalars(within(ctx, Chapter).where(Chapter.subject_id == subject_id).order_by(Chapter.sort_order))
    return schemas.SubjectOutline(
        subject=subject,
        chapters=[
            schemas.ChapterView(id=row.id, title=Title(ar=row.title_ar, en=row.title_en), concepts=by_chapter[row.id])
            for row in chapters
        ],
    )


def concepts(
    ctx: Ctx, *, subject_id: uuid.UUID | None = None, ids: Iterable[uuid.UUID] | None = None
) -> list[schemas.ConceptBrief]:
    """In teaching order: subject, chapter, then position inside the chapter."""
    query = (
        within(ctx, Concept)
        .join(Chapter, (Chapter.tenant_id == Concept.tenant_id) & (Chapter.id == Concept.chapter_id))
        .join(Subject, (Subject.tenant_id == Concept.tenant_id) & (Subject.id == Concept.subject_id))
        .order_by(Subject.sort_order, Chapter.sort_order, Concept.sort_order, Concept.code)
    )
    if subject_id:
        query = query.where(Concept.subject_id == subject_id)
    if ids is not None:
        query = query.where(Concept.id.in_(set(ids)))
    return [brief(row) for row in ctx.db.scalars(query)]


def concept(ctx: Ctx, concept_id: uuid.UUID) -> schemas.ConceptBrief:
    return brief(find(ctx, Concept, concept_id))


def edges(ctx: Ctx) -> list[Edge]:
    return [
        Edge(row.from_id, row.to_id, row.kind, row.reason_ar)
        for row in ctx.db.scalars(within(ctx, ConceptEdge).order_by(ConceptEdge.kind, ConceptEdge.id))
    ]


def prerequisites(ctx: Ctx, concept_id: uuid.UUID) -> list[uuid.UUID]:
    return list(
        ctx.db.scalars(
            select(ConceptEdge.from_id).where(
                ConceptEdge.tenant_id == ctx.tenant_id,
                ConceptEdge.to_id == concept_id,
                ConceptEdge.kind == "prerequisite",
            )
        )
    )


def _figure(value: dict[str, object] | None) -> Visual | None:
    return VISUAL.validate_python(value) if value else None


def visual(ctx: Ctx, concept_id: uuid.UUID) -> Visual | None:
    return _figure(find(ctx, Concept, concept_id).visual)


def concepts_with_visual(ctx: Ctx) -> list[uuid.UUID]:
    return list(
        ctx.db.scalars(select(Concept.id).where(Concept.tenant_id == ctx.tenant_id, Concept.visual.is_not(None)))
    )


def explanations(ctx: Ctx, concept_id: uuid.UUID) -> list[schemas.ExplanationView]:
    rows = ctx.db.scalars(
        within(ctx, Explanation).where(Explanation.concept_id == concept_id).order_by(Explanation.created_at)
    ).all()
    cited = materials.sources(ctx, [(row.document_id, row.page_number) for row in rows])
    names = identity.member_names(ctx, {row.author_id for row in rows if row.author_id})
    order = ("primary", "alternate", "analogy", "mnemonic")
    return [
        schemas.ExplanationView(
            id=row.id,
            variant=cast(schemas.Variant, row.variant),
            body=row.body,
            source=cited.get((row.document_id, row.page_number)),
            synthetic=row.synthetic,
            author_name=names.get(row.author_id) if row.author_id else None,
            published=row.published,
            editable=ctx.is_staff and row.author_id == ctx.member_id,
        )
        for row in sorted(rows, key=lambda row: order.index(row.variant))
    ]


def detail(ctx: Ctx, concept_id: uuid.UUID) -> schemas.ConceptDetail:
    row = find(ctx, Concept, concept_id)
    chapter = find(ctx, Chapter, row.chapter_id)
    linked = ctx.db.scalars(
        within(ctx, ConceptEdge).where(or_(ConceptEdge.from_id == concept_id, ConceptEdge.to_id == concept_id))
    ).all()
    others = {edge.to_id if edge.from_id == concept_id else edge.from_id: edge for edge in linked}
    briefs = {item.id: item for item in concepts(ctx, ids=others)}
    groups: dict[str, list[schemas.ConceptLink]] = defaultdict(list)
    for other, edge in others.items():
        name = "related" if edge.kind == "related" else ("unlocks" if edge.from_id == concept_id else "prerequisites")
        item = briefs[other]
        groups[name].append(
            schemas.ConceptLink(id=item.id, title=item.title, subject_id=item.subject_id, reason=edge.reason_ar)
        )
    return schemas.ConceptDetail(
        **brief(row).model_dump(),
        chapter_title=Title(ar=chapter.title_ar, en=chapter.title_en),
        summary=row.summary_ar,
        visual=_figure(row.visual),
        explanations=explanations(ctx, concept_id),
        prerequisites=groups["prerequisites"],
        unlocks=groups["unlocks"],
        related=groups["related"],
    )


def find_concepts(ctx: Ctx, words: str, limit: int = 8) -> list[schemas.ConceptBrief]:
    """Name search for the Command Center: every word must appear in either title."""
    wanted = normalize(words).split()
    if not wanted:
        return []
    matches = []
    for item in concepts(ctx):
        haystack = normalize(f"{item.title.ar} {item.title.en} {item.code}")
        if all(word in haystack for word in wanted):
            matches.append(item)
    return matches[:limit]


# ------------------------------------------------------------------ authoring
def _flush(ctx: Ctx, field: str) -> None:
    try:
        ctx.db.flush()
    except IntegrityError as error:
        raise ApiError("invalid_request", details=[Issue(field=field, code="unknown")]) from error


def _next(ctx: Ctx, column: InstrumentedAttribute[int], owner: ColumnElement[bool]) -> int:
    return 1 + (ctx.db.scalar(select(func.max(column)).where(owner)) or 0)


def add_chapter(ctx: Ctx, subject_id: uuid.UUID, new: schemas.ChapterSave) -> schemas.SubjectOutline:
    find(ctx, Subject, subject_id)
    order = _next(ctx, Chapter.sort_order, (Chapter.tenant_id == ctx.tenant_id) & (Chapter.subject_id == subject_id))
    row = Chapter(tenant_id=ctx.tenant_id, id=uuid.uuid4(), subject_id=subject_id, sort_order=order, **new.model_dump())
    ctx.db.add(row)
    ctx.db.flush()
    audit.record(ctx, "chapter.added", target=("chapter", row.id))
    return outline(ctx, subject_id)


def edit_chapter(ctx: Ctx, chapter_id: uuid.UUID, change: schemas.ChapterSave) -> schemas.SubjectOutline:
    row = find(ctx, Chapter, chapter_id)
    row.title_ar, row.title_en = change.title_ar, change.title_en
    ctx.db.flush()
    audit.record(ctx, "chapter.updated", target=("chapter", row.id))
    return outline(ctx, row.subject_id)


def save_concept(ctx: Ctx, new: schemas.ConceptSave, concept_id: uuid.UUID | None = None) -> schemas.ConceptDetail:
    chapter = find(ctx, Chapter, new.chapter_id)
    if concept_id:
        row = find(ctx, Concept, concept_id)
        if row.subject_id != chapter.subject_id:  # evidence is filed by subject, so a concept never changes subject
            raise ApiError("invalid_request", details=[Issue(field="chapter_id", code="other_subject")])
    else:
        order = _next(
            ctx, Concept.sort_order, (Concept.tenant_id == ctx.tenant_id) & (Concept.chapter_id == chapter.id)
        )
        row = Concept(
            tenant_id=ctx.tenant_id,
            id=uuid.uuid4(),
            subject_id=chapter.subject_id,
            code=f"c-{uuid.uuid4().hex[:12]}",
            sort_order=order,
            synthetic=False,
        )
        ctx.db.add(row)
    row.summary_ar = new.summary
    row.visual = new.visual.model_dump(mode="json", exclude_none=True) if new.visual else None
    for name in ("chapter_id", "title_ar", "title_en", "difficulty", "importance", "minutes", "lab_id", "lab_scenario"):
        setattr(row, name, getattr(new, name))
    ctx.db.flush()
    audit.record(ctx, "concept.updated" if concept_id else "concept.added", target=("concept", row.id))
    return detail(ctx, row.id)


def replace_links(ctx: Ctx, concept_id: uuid.UUID, links: schemas.ConceptLinks) -> schemas.ConceptDetail:
    """Replaces what this concept needs and relates to. A circle of prerequisites would lock every concept in it."""
    find(ctx, Concept, concept_id)
    wanted = [(item, "prerequisite") for item in links.prerequisites] + [(item, "related") for item in links.related]
    ids = [item.concept_id for item, _ in wanted]
    if concept_id in ids or len(set(ids)) != len(ids):
        raise ApiError("invalid_request", details=[Issue(field="links", code="duplicate")])
    known = edges(ctx)
    unlocks: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for edge in known:
        if edge.kind == "prerequisite" and edge.to_id != concept_id:
            unlocks[edge.from_id].add(edge.to_id)
    reached, queue = {concept_id}, [concept_id]
    while queue:
        fresh = unlocks[queue.pop()] - reached
        reached |= fresh
        queue += fresh
    if reached & {item.concept_id for item in links.prerequisites}:
        raise ApiError("invalid_request", details=[Issue(field="prerequisites", code="circular")])
    ctx.db.execute(delete(ConceptEdge).where(ConceptEdge.tenant_id == ctx.tenant_id, ConceptEdge.to_id == concept_id))
    ctx.db.add_all(
        ConceptEdge(
            tenant_id=ctx.tenant_id,
            id=uuid.uuid4(),
            from_id=item.concept_id,
            to_id=concept_id,
            kind=kind,
            reason_ar=item.reason,
        )
        for item, kind in wanted
    )
    _flush(ctx, "links")
    audit.record(ctx, "concept.linked", target=("concept", concept_id), links=len(wanted))
    return detail(ctx, concept_id)


def add_explanation(ctx: Ctx, concept_id: uuid.UUID, draft: schemas.ExplanationDraft) -> schemas.ExplanationView:
    find(ctx, Concept, concept_id)
    row = Explanation(
        tenant_id=ctx.tenant_id,
        id=uuid.uuid4(),
        concept_id=concept_id,
        author_id=ctx.member_id,
        synthetic=False,
        created_at=ctx.now,
        **draft.model_dump(),
    )
    ctx.db.add(row)
    try:
        ctx.db.flush()
    except IntegrityError as error:
        raise refusal("variant", "conflict") from error
    audit.record(ctx, "explanation.added", target=("explanation", row.id), concept=str(concept_id))
    return next(item for item in explanations(ctx, concept_id) if item.id == row.id)


def edit_explanation(ctx: Ctx, explanation_id: uuid.UUID, draft: schemas.ExplanationDraft) -> schemas.ExplanationView:
    row = find(ctx, Explanation, explanation_id)
    if row.author_id != ctx.member_id:
        raise ApiError("forbidden")
    for name, value in draft.model_dump().items():
        setattr(row, name, value)
    ctx.db.flush()
    audit.record(ctx, "explanation.updated", target=("explanation", row.id))
    return next(item for item in explanations(ctx, row.concept_id) if item.id == row.id)


def delete_explanation(ctx: Ctx, explanation_id: uuid.UUID) -> None:
    row = find(ctx, Explanation, explanation_id)
    if row.author_id != ctx.member_id:
        raise ApiError("forbidden")
    ctx.db.delete(row)
    audit.record(ctx, "explanation.deleted", target=("explanation", explanation_id))
