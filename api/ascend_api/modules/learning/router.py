from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from ascend_api.core.context import Student
from ascend_api.modules.assessment import schemas as exam_schemas
from ascend_api.modules.assessment import service as assessment

from . import schemas, service

router = APIRouter()
Id = uuid.UUID


@router.get("/universe", operation_id="getUniverse")
def get_universe(ctx: Student) -> schemas.Universe:
    service.catch_up(ctx)
    return service.universe(ctx)


# ------------------------------------------------------------------ guided session
@router.post("/sessions", operation_id="startSession", status_code=201)
def start_session(body: schemas.SessionStart, ctx: Student) -> schemas.StudySessionView:
    return service.start_session(ctx, body)


@router.get("/sessions", operation_id="listSessions")
def list_sessions(ctx: Student, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> schemas.SessionHistory:
    return schemas.SessionHistory(items=service.history(ctx, limit))


@router.get("/sessions/current", operation_id="getCurrentSession")
def get_current_session(ctx: Student) -> schemas.CurrentSession:
    return service.current_view(ctx)


@router.get("/sessions/{session_id}", operation_id="getStudySession")
def get_study_session(session_id: Id, ctx: Student) -> schemas.StudySessionView:
    return service.session_view(ctx, session_id)


@router.post("/sessions/{session_id}/advance", operation_id="advanceSession")
def advance_session(session_id: Id, body: schemas.SessionAdvance, ctx: Student) -> schemas.StudySessionView:
    return service.advance(ctx, session_id, body)


@router.post("/sessions/{session_id}/answers", operation_id="answerSession")
def answer_session(session_id: Id, body: schemas.SessionAnswer, ctx: Student) -> schemas.StudySessionView:
    return service.answer(ctx, session_id, body)


@router.post("/sessions/{session_id}/pause", operation_id="pauseSession")
def pause_session(session_id: Id, ctx: Student) -> schemas.StudySessionView:
    return service.pause_session(ctx, session_id)


@router.post("/sessions/{session_id}/resume", operation_id="resumeSession")
def resume_session(session_id: Id, ctx: Student) -> schemas.StudySessionView:
    return service.resume_session(ctx, session_id)


@router.post("/sessions/{session_id}/abandon", operation_id="abandonSession", status_code=204)
def abandon_session(session_id: Id, ctx: Student) -> None:
    service.abandon_session(ctx, session_id)


# ------------------------------------------------------------------ practice and mistakes
@router.get("/practice/next", operation_id="getNextQuestion")
def get_next_question(ctx: Student, subject_id: Id | None = None, concept_id: Id | None = None) -> schemas.NextQuestion:
    return service.next_question(ctx, subject_id, concept_id)


@router.post("/practice/{question_id}/answers", operation_id="answerQuestion")
def answer_question(question_id: Id, body: exam_schemas.PracticeAnswer, ctx: Student) -> schemas.PracticeOutcome:
    return service.practise(ctx, question_id, body, "practice")


@router.get("/mistakes", operation_id="listMistakes")
def list_mistakes(ctx: Student, subject_id: Id | None = None, include_resolved: bool = False) -> schemas.Mistakes:
    return service.mistakes(ctx, subject_id, include_resolved=include_resolved)


@router.post("/mistakes/{mistake_id}/confirm", operation_id="confirmMistake")
def confirm_mistake(mistake_id: Id, body: schemas.MistakeConfirmation, ctx: Student) -> schemas.MistakeView:
    return service.confirm_mistake(ctx, mistake_id, body)


@router.post("/exams/custom", operation_id="createCustomExam", status_code=201)
def create_custom_exam(body: exam_schemas.CustomExam, ctx: Student) -> exam_schemas.ExamView:
    """Lives here because choosing questions for this learner needs their mastery."""
    return assessment.create_custom(ctx, body, service.mastery_scores(ctx))
