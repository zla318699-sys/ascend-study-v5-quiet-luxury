from __future__ import annotations

import uuid

from fastapi import APIRouter

from ascend_api.core.context import Member, Staff

from . import schemas, service

router = APIRouter()


@router.get("/subjects", operation_id="listSubjects")
def list_subjects(ctx: Member) -> schemas.Subjects:
    return schemas.Subjects(items=service.subjects(ctx))


@router.get("/subjects/{subject_id}", operation_id="getSubject")
def get_subject(subject_id: uuid.UUID, ctx: Member) -> schemas.SubjectOutline:
    return service.outline(ctx, subject_id)


@router.get("/concepts/{concept_id}", operation_id="getConcept")
def get_concept(concept_id: uuid.UUID, ctx: Member) -> schemas.ConceptDetail:
    return service.detail(ctx, concept_id)


@router.post("/subjects/{subject_id}/chapters", operation_id="addChapter", status_code=201)
def add_chapter(subject_id: uuid.UUID, body: schemas.ChapterSave, ctx: Staff) -> schemas.SubjectOutline:
    return service.add_chapter(ctx, subject_id, body)


@router.put("/chapters/{chapter_id}", operation_id="updateChapter")
def update_chapter(chapter_id: uuid.UUID, body: schemas.ChapterSave, ctx: Staff) -> schemas.SubjectOutline:
    return service.edit_chapter(ctx, chapter_id, body)


@router.post("/concepts", operation_id="addConcept", status_code=201)
def add_concept(body: schemas.ConceptSave, ctx: Staff) -> schemas.ConceptDetail:
    return service.save_concept(ctx, body)


@router.put("/concepts/{concept_id}", operation_id="updateConcept")
def update_concept(concept_id: uuid.UUID, body: schemas.ConceptSave, ctx: Staff) -> schemas.ConceptDetail:
    return service.save_concept(ctx, body, concept_id)


@router.put("/concepts/{concept_id}/links", operation_id="replaceConceptLinks")
def replace_links(concept_id: uuid.UUID, body: schemas.ConceptLinks, ctx: Staff) -> schemas.ConceptDetail:
    return service.replace_links(ctx, concept_id, body)


@router.post("/concepts/{concept_id}/explanations", operation_id="addExplanation", status_code=201)
def add_explanation(concept_id: uuid.UUID, body: schemas.ExplanationDraft, ctx: Staff) -> schemas.ExplanationView:
    return service.add_explanation(ctx, concept_id, body)


@router.put("/explanations/{explanation_id}", operation_id="updateExplanation")
def update_explanation(
    explanation_id: uuid.UUID, body: schemas.ExplanationDraft, ctx: Staff
) -> schemas.ExplanationView:
    return service.edit_explanation(ctx, explanation_id, body)


@router.delete("/explanations/{explanation_id}", operation_id="deleteExplanation", status_code=204)
def delete_explanation(explanation_id: uuid.UUID, ctx: Staff) -> None:
    service.delete_explanation(ctx, explanation_id)
