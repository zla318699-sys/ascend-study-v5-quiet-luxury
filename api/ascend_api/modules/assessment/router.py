from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from ascend_api.core.context import Member, Staff, Student
from ascend_api.core.guard import Throttle
from ascend_api.core.http import DTO

from . import schemas as s
from . import service

router = APIRouter()
Id = uuid.UUID
Offset = Annotated[int, Query(ge=0, le=100_000)]
Limit = Annotated[int, Query(ge=1, le=100)]


class ExamList(DTO):
    items: list[s.ExamView]


class AttemptList(DTO):
    items: list[s.AttemptSummary]


class ReviewQueue(DTO):
    items: list[s.ReviewQueueItem]


@router.get("/questions", operation_id="listQuestions")
def list_questions(
    ctx: Member,
    subject_id: Id | None = None,
    concept_id: Id | None = None,
    kind: s.QuestionKind | None = None,
    offset: Offset = 0,
    limit: Limit = 20,
) -> s.QuestionPage:
    return service.practice_page(ctx, subject_id, concept_id, kind, offset, limit)


@router.post(
    "/questions/sql-preview", operation_id="previewSql", dependencies=[Depends(Throttle("sql-preview", 60, 60))]
)
def preview_sql(body: s.SqlRun, _ctx: Member) -> s.SqlTable:
    return service.preview_sql(body)


# ------------------------------------------------------------------ exams
@router.get("/exams", operation_id="listExams")
def list_exams(ctx: Member, subject_id: Id | None = None) -> ExamList:
    return ExamList(items=service.exams(ctx, subject_id))


@router.get("/exams/frequency", operation_id="getTopicFrequency")
def get_topic_frequency(ctx: Member, subject_id: Id) -> s.FrequencyReport:
    return service.frequency(ctx, subject_id)


@router.get("/exams/attempts", operation_id="listExamAttempts")
def list_exam_attempts(ctx: Student) -> AttemptList:
    service.close_overdue(ctx)
    return AttemptList(items=service.attempts(ctx))


@router.post("/exams/{exam_id}/attempts", operation_id="startExam", status_code=201)
def start_exam(exam_id: Id, ctx: Student) -> s.AttemptView:
    return service.start_exam(ctx, exam_id)


@router.get("/exams/attempts/{attempt_id}", operation_id="getExamAttempt")
def get_exam_attempt(attempt_id: Id, ctx: Student) -> s.AttemptView:
    service.close_overdue(ctx)
    return service.attempt(ctx, attempt_id)


@router.put("/exams/attempts/{attempt_id}/answers/{question_id}", operation_id="saveExamAnswer")
def save_exam_answer(attempt_id: Id, question_id: Id, body: s.ExamAnswerSave, ctx: Student) -> s.AnswerReceipt:
    return service.save_answer(ctx, attempt_id, question_id, body)


@router.post("/exams/attempts/{attempt_id}/submit", operation_id="submitExam")
def submit_exam(attempt_id: Id, ctx: Student) -> s.ExamResult:
    return service.submit(ctx, attempt_id)


@router.get("/exams/attempts/{attempt_id}/result", operation_id="getExamResult")
def get_exam_result(attempt_id: Id, ctx: Student) -> s.ExamResult:
    service.close_overdue(ctx)
    return service.result(ctx, attempt_id)


@router.get("/exam-dates", operation_id="listExamDates")
def list_exam_dates(ctx: Student) -> s.ExamDates:
    return s.ExamDates(items=service.exam_dates(ctx))


@router.put("/exam-dates", operation_id="replaceExamDates")
def replace_exam_dates(body: s.ExamDates, ctx: Student) -> s.ExamDates:
    return s.ExamDates(items=service.replace_exam_dates(ctx, body))


# ------------------------------------------------------------------ studio: authoring and grading
@router.post("/studio/exams", operation_id="createExam", status_code=201)
def create_exam(body: s.ExamDraft, ctx: Staff) -> s.ExamView:
    return service.create_exam(ctx, body)


@router.get("/studio/questions", operation_id="listAuthoredQuestions")
def list_authored_questions(
    ctx: Staff,
    subject_id: Id | None = None,
    concept_id: Id | None = None,
    mine: bool = False,
    offset: Offset = 0,
    limit: Limit = 20,
) -> s.AuthoredPage:
    return service.authored_page(ctx, subject_id, concept_id, mine, offset, limit)


@router.post("/studio/questions", operation_id="createQuestion", status_code=201)
def create_question(body: s.QuestionDraft, ctx: Staff) -> s.AuthoredQuestion:
    return service.save_question(ctx, body)


@router.put("/studio/questions/{question_id}", operation_id="updateQuestion")
def update_question(question_id: Id, body: s.QuestionDraft, ctx: Staff) -> s.AuthoredQuestion:
    return service.save_question(ctx, body, question_id)


@router.patch("/studio/questions/{question_id}", operation_id="setQuestionStatus")
def set_question_status(question_id: Id, body: s.QuestionStatus, ctx: Staff) -> s.AuthoredQuestion:
    return service.set_question_status(ctx, question_id, body.status)


@router.get("/studio/reviews", operation_id="listAnswersToReview")
def list_answers_to_review(ctx: Staff) -> ReviewQueue:
    return ReviewQueue(items=service.review_queue(ctx))


@router.post("/studio/reviews/{answer_id}", operation_id="gradeAnswer", status_code=204)
def grade_answer(answer_id: Id, body: s.ManualGrade, ctx: Staff) -> None:
    service.grade_manually(ctx, answer_id, body)
