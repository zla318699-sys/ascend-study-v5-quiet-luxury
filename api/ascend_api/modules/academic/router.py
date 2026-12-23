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
