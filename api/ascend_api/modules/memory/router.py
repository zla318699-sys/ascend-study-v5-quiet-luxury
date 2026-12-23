from __future__ import annotations

import uuid

from fastapi import APIRouter

from ascend_api.core.context import Student
from ascend_api.modules.assessment.schemas import PracticeAnswer
from ascend_api.modules.learning import service as learning

from . import schemas, service

router = APIRouter(prefix="/memory")
Id = uuid.UUID


class ReviewAnswer(PracticeAnswer):
    question_id: Id


@router.get("", operation_id="getMemory")
def get_memory(ctx: Student) -> schemas.MemoryOverview:
    learning.catch_up(ctx)
    return service.overview(ctx)


@router.get("/reviews/{item_id}", operation_id="getReview")
def get_review(item_id: Id, ctx: Student) -> schemas.ReviewCard:
    return service.card(ctx, item_id)


@router.post("/reviews/{item_id}/answers", operation_id="answerReview")
def answer_review(item_id: Id, body: ReviewAnswer, ctx: Student) -> schemas.ReviewOutcome:
    sent = PracticeAnswer(**body.model_dump(exclude={"question_id"}))
    return service.answer(ctx, item_id, body.question_id, sent)


@router.get("/concepts/{concept_id}", operation_id="getConceptSchedule")
def get_concept_schedule(concept_id: Id, ctx: Student) -> schemas.ConceptSchedule:
    return service.concept_schedule(ctx, concept_id)


@router.get("/mindmap", operation_id="getMindmap")
def get_mindmap(ctx: Student, subject_id: Id) -> schemas.Mindmap:
    return service.mindmap(ctx, subject_id)


@router.post("/mindmap", operation_id="addMindmapNode", status_code=201)
def add_mindmap_node(body: schemas.MindmapNodeCreate, ctx: Student) -> schemas.MindmapNodeView:
    return service.add_node(ctx, body)


@router.patch("/mindmap/{node_id}", operation_id="updateMindmapNode")
def update_mindmap_node(node_id: Id, body: schemas.MindmapNodeUpdate, ctx: Student) -> schemas.MindmapNodeView:
    return service.edit_node(ctx, node_id, body)


@router.delete("/mindmap/{node_id}", operation_id="deleteMindmapNode", status_code=204)
def delete_mindmap_node(node_id: Id, ctx: Student) -> None:
    service.delete_node(ctx, node_id)


@router.get("/palace", operation_id="getPalace")
def get_palace(ctx: Student) -> schemas.Palace:
    return service.palace(ctx)


@router.put("/palace", operation_id="putLocus")
def put_locus(body: schemas.LocusPut, ctx: Student) -> schemas.Palace:
    return service.put_locus(ctx, body)


@router.delete("/palace/{locus_id}", operation_id="deleteLocus", status_code=204)
def delete_locus(locus_id: Id, ctx: Student) -> None:
    service.delete_locus(ctx, locus_id)
