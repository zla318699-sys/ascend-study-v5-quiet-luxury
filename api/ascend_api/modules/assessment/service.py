"""Questions, exams and grading. The server owns the clock, the answer key and the score."""

from __future__ import annotations

import hashlib
import random
import uuid
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Literal, cast

from pydantic import TypeAdapter
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError

from ascend_api.core import audit
from ascend_api.core.context import Ctx
from ascend_api.core.events import ExamAnswerGraded, ExamGraded
from ascend_api.core.http import ApiError, Issue, refusal
from ascend_api.core.query import find, find_mine, mine, within
from ascend_api.core.shared import Title
from ascend_api.modules.academic import service as academic
from ascend_api.modules.identity import service as identity
from ascend_api.modules.materials import service as materials

from . import grading, sandbox
from . import schemas as s
from .models import Exam, ExamAnswer, ExamAttempt, ExamDate, ExamQuestion, Question, QuestionSolution

PAYLOAD: TypeAdapter[s.Payload] = TypeAdapter(s.Payload)
ANSWER: TypeAdapter[s.Answer] = TypeAdapter(s.Answer)
Status = Literal["in_progress", "submitted", "graded"]


# ------------------------------------------------------------------ showing questions
def _order(seed: str) -> random.Random:
    """Repeatable display order. Nothing secret depends on it."""
    return random.Random(hashlib.sha256(seed.encode()).digest())  # noqa: S311


def _shuffled(payload: s.Payload, seed: str) -> s.Payload:
    """Options move around per learner so positions carry no hint. Grading uses ids, never positions."""
    order = _order(seed)
    if isinstance(payload, (s.McqPayload, s.SimulationPayload)):
        return payload.model_copy(update={"options": order.sample(payload.options, len(payload.options))})
    if isinstance(payload, s.MatchingPayload):
        return payload.model_copy(update={"right": order.sample(payload.right, len(payload.right))})
    return payload


def views(ctx: Ctx, rows: Sequence[Question], *, hints: bool = True, salt: str = "") -> list[s.QuestionView]:
    titles = {item.id: item.title for item in academic.concepts(ctx, ids={row.concept_id for row in rows})}
    cited = materials.sources(ctx, [(row.document_id, row.page_number) for row in rows])
    return [
        s.QuestionView(
            id=row.id,
            subject_id=row.subject_id,
            concept_id=row.concept_id,
            concept_title=titles[row.concept_id],
            prompt=row.prompt,
            payload=_shuffled(PAYLOAD.validate_python(row.payload), f"{ctx.member_id}:{row.id}:{salt}"),
            hint=row.hint if hints else None,
            difficulty=row.difficulty,
            expected_seconds=row.expected_seconds,
            source=cited.get((row.document_id, row.page_number)),
            synthetic=row.synthetic,
        )
        for row in rows
    ]


def question(ctx: Ctx, question_id: uuid.UUID, *, hints: bool = True) -> s.QuestionView:
    return views(ctx, [find(ctx, Question, question_id)], hints=hints)[0]


def questions(ctx: Ctx, ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, s.QuestionView]:
    rows = ctx.db.scalars(within(ctx, Question).where(Question.id.in_(set(ids)))).all()
    return {item.id: item for item in views(ctx, rows, hints=False)}


def bank(
    ctx: Ctx,
    *,
    subject_id: uuid.UUID | None = None,
    concept_ids: Iterable[uuid.UUID] | None = None,
    kinds: Iterable[s.QuestionKind] | None = None,
) -> list[Question]:
    """Published practice questions. Exam-only questions never appear here, whatever the caller asks for."""
    query = within(ctx, Question).where(Question.status == "published", Question.purpose.in_(["practice", "both"]))
    if subject_id:
        query = query.where(Question.subject_id == subject_id)
    if concept_ids is not None:
        query = query.where(Question.concept_id.in_(set(concept_ids)))
    if kinds is not None:
        query = query.where(Question.kind.in_(set(kinds)))
    return list(ctx.db.scalars(query.order_by(Question.concept_id, Question.difficulty, Question.id)))


def practice_page(
    ctx: Ctx,
    subject_id: uuid.UUID | None,
    concept_id: uuid.UUID | None,
    kind: s.QuestionKind | None,
    offset: int,
    limit: int,
) -> s.QuestionPage:
    rows = bank(
        ctx,
        subject_id=subject_id,
        concept_ids=[concept_id] if concept_id else None,
        kinds=[kind] if kind else None,
    )
    page = rows[offset : offset + limit]
    more = offset + limit < len(rows)
    return s.QuestionPage(items=views(ctx, page), total=len(rows), next_offset=offset + limit if more else None)


def pick(
    ctx: Ctx, concept_id: uuid.UUID, count: int, seen: Mapping[uuid.UUID, datetime], *, hardest_first: bool = False
) -> list[uuid.UUID]:
    """New questions first, then the ones seen longest ago. Easy to hard unless the mode asks for a challenge."""
    rows = bank(ctx, concept_ids=[concept_id])
    direction = -1 if hardest_first else 1
    rows.sort(key=lambda row: (row.id in seen, seen.get(row.id, ctx.now), direction * row.difficulty, str(row.id)))
    return [row.id for row in rows[:count]]


def concept_question_counts(ctx: Ctx) -> dict[uuid.UUID, int]:
    counts: dict[uuid.UUID, int] = defaultdict(int)
    for row in bank(ctx):
        counts[row.concept_id] += 1
    return counts


# ------------------------------------------------------------------ grading one answer
@dataclass(frozen=True, slots=True)
class Graded:
    question: Question
    grade: grading.Grade
    solution: s.SolutionBody
    explanation: str


def _key(row: Question, solution: QuestionSolution) -> grading.Key:
    return grading.Key(
        PAYLOAD.validate_python(row.payload),
        s.SolutionBody.model_validate(solution.answer),
        tuple(s.RubricIdea.model_validate(item) for item in solution.rubric),
        {name: list(tags) for name, tags in solution.error_tags.items()},
    )


def grade_answer(ctx: Ctx, question_id: uuid.UUID, answer: s.Answer) -> Graded:
    """Call only after the attempt is stored: until then the database does not return the solution row."""
    row = find(ctx, Question, question_id)
    solution = ctx.db.get(QuestionSolution, (ctx.tenant_id, question_id), populate_existing=True)
    if solution is None:
        raise ApiError("attempt_required")
    key = _key(row, solution)
    try:
        grade = grading.grade(key, answer)
    except ValueError as error:
        raise ApiError("invalid_request", details=[Issue(field="answer", code="does_not_fit")]) from error
    return Graded(row, grade, key.solution, solution.explanation)


def feedback(ctx: Ctx, graded: Graded, attempt_id: uuid.UUID) -> s.FeedbackView:
    row = graded.question
    reference = (row.document_id, row.page_number)
    return s.FeedbackView(
        attempt_id=attempt_id,
        question_id=row.id,
        result=graded.grade.result,
        score=graded.grade.score,
        parts=[s.PartView(id=part.id, label=part.label, ok=part.ok) for part in graded.grade.parts],
        note=graded.grade.note,
        solution=graded.solution,
        explanation=graded.explanation,
        source=materials.sources(ctx, [reference]).get(reference),
    )


def preview_sql(run: s.SqlRun) -> s.SqlTable:
    try:
        table = sandbox.run(run.dataset, run.sql)
    except sandbox.QueryRejected as error:
        raise ApiError("query_rejected", details=[Issue(field="sql", code=str(error))]) from error
    rows = [[cell if isinstance(cell, (str, int, float)) else None for cell in row] for row in table.rows]
    return s.SqlTable(columns=list(table.columns), rows=rows, truncated=table.truncated)


# ------------------------------------------------------------------ exams
def _exam_view(row: Exam, attempts: int, best: float | None) -> s.ExamView:
    return s.ExamView(
        id=row.id,
        subject_id=row.subject_id,
        title=row.title,
        kind=cast(Any, row.kind),
        minutes=row.minutes,
        year=row.year,
        question_count=row.question_count,
        total_points=row.total_points,
        status=cast(Any, row.status),
        synthetic=row.synthetic,
        attempts=attempts,
        best_percent=best,
    )


def exams(ctx: Ctx, subject_id: uuid.UUID | None = None) -> list[s.ExamView]:
    query = within(ctx, Exam).where(Exam.status != "archived")
    if subject_id:
        query = query.where(Exam.subject_id == subject_id)
    if ctx.is_staff:
        query = query.where(Exam.kind != "custom")
    stats = {
        row.exam_id: (row.attempts, row.best)
        for row in ctx.db.execute(
            select(
                ExamAttempt.exam_id,
                func.count().label("attempts"),
                func.max(100 * ExamAttempt.score / ExamAttempt.max_score).label("best"),
            )
            .where(
                ExamAttempt.tenant_id == ctx.tenant_id,
                ExamAttempt.learner_id == ctx.member_id,
                ExamAttempt.status != "in_progress",
            )
            .group_by(ExamAttempt.exam_id)
        )
    }
    result = []
    for row in ctx.db.scalars(query.order_by(Exam.year.desc().nulls_last(), Exam.created_at.desc(), Exam.title)):
        attempts, best = stats.get(row.id, (0, None))
        result.append(_exam_view(row, attempts, None if best is None else round(float(best), 1)))
    return result


def _add_exam(
    ctx: Ctx,
    title: str,
    kind: str,
    subject_id: uuid.UUID,
    minutes: int,
    chosen: Sequence[Question],
    status: str,
    exam_id: uuid.UUID | None = None,
) -> Exam:
    row = Exam(
        tenant_id=ctx.tenant_id,
        id=exam_id or uuid.uuid4(),
        subject_id=subject_id,
        title=title,
        kind=kind,
        minutes=minutes,
        status=status,
        owner_id=ctx.member_id,
        question_count=len(chosen),
        total_points=float(len(chosen)),
        synthetic=any(item.synthetic for item in chosen),
        created_at=ctx.now,
    )
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.add_all(
        ExamQuestion(
            tenant_id=ctx.tenant_id, id=uuid.uuid4(), exam_id=row.id, question_id=item.id, position=position, points=1
        )
        for position, item in enumerate(chosen, 1)
    )
    ctx.db.flush()
    return row


def create_custom(
    ctx: Ctx, request: s.CustomExam, mastery: Mapping[uuid.UUID, float], exam_id: uuid.UUID | None = None
) -> s.ExamView:
    """mastery: concept score from 0 to 1. weak favours low scores; adaptive also matches difficulty to them.

    A caller that may repeat the request passes exam_id, and the second call returns the first exam.
    """
    if exam_id and (made := ctx.db.get(Exam, (ctx.tenant_id, exam_id))):
        return _exam_view(made, 0, None)
    if request.subject_id not in academic.subject_titles(ctx):
        raise ApiError("not_found")
    rows = bank(ctx, subject_id=request.subject_id)
    if len(rows) < request.question_count:
        raise ApiError("not_enough_questions")
    noise = _order(f"{ctx.member_id}:{ctx.now.isoformat()}")

    def rank(row: Question) -> float:
        score = mastery.get(row.concept_id, 0.3)
        value = noise.random() * 0.4
        if request.focus != "balanced":
            value += 1 - score
        if request.focus == "adaptive":
            value -= abs(row.difficulty - (1.5 + 3 * score)) / 4
        return value

    groups: dict[uuid.UUID, list[Question]] = defaultdict(list)
    ranks = {row.id: rank(row) for row in rows}
    for row in sorted(rows, key=lambda row: -ranks[row.id]):
        groups[row.concept_id].append(row)
    chosen: list[Question] = []
    # One round per concept keeps the exam broad before it repeats a concept.
    while len(chosen) < request.question_count:
        for group in sorted((g for g in groups.values() if g), key=lambda group: -ranks[group[0].id]):
            chosen.append(group.pop(0))
            if len(chosen) == request.question_count:
                break
    chosen.sort(key=lambda row: (row.difficulty, ranks[row.id]))
    label = {"balanced": "متوازن", "weak": "على نقاط ضعفك", "adaptive": "على مستواك"}[request.focus]
    title = f"امتحان {label}، {request.question_count} أسئلة"
    exam = _add_exam(ctx, title, "custom", request.subject_id, request.minutes, chosen, "published", exam_id)
    return _exam_view(exam, 0, None)


def create_exam(ctx: Ctx, draft: s.ExamDraft) -> s.ExamView:
    if len(set(draft.question_ids)) != len(draft.question_ids):
        raise ApiError("invalid_request", details=[Issue(field="question_ids", code="duplicate")])
    found = {row.id: row for row in ctx.db.scalars(within(ctx, Question).where(Question.id.in_(draft.question_ids)))}
    usable = all(
        (row := found.get(item)) is not None and row.status == "published" and row.subject_id == draft.subject_id
        for item in draft.question_ids
    )
    if not usable:
        raise ApiError("invalid_request", details=[Issue(field="question_ids", code="unavailable")])
    chosen = [found[item] for item in draft.question_ids]
    status = "published" if draft.publish else "draft"
    exam = _add_exam(ctx, draft.title, draft.kind, draft.subject_id, draft.minutes, chosen, status)
    audit.record(ctx, "exam.created", target=("exam", exam.id), kind=draft.kind, questions=len(chosen))
    return _exam_view(exam, 0, None)


def exam_title(ctx: Ctx, exam_id: uuid.UUID) -> str:
    return find(ctx, Exam, exam_id).title


def exam_subject(ctx: Ctx, exam_id: uuid.UUID) -> uuid.UUID:
    """The subject of an exam that can be given to a class. A learner's own custom exam cannot."""
    row = find(ctx, Exam, exam_id)
    if row.kind == "custom" or row.status == "archived":
        raise ApiError("not_found")
    return row.subject_id


def publish_exam(ctx: Ctx, exam_id: uuid.UUID) -> None:
    row = find(ctx, Exam, exam_id)
    if row.status == "draft":
        if row.owner_id != ctx.member_id and not ctx.is_admin:
            raise ApiError("forbidden")
        row.status = "published"
        ctx.db.flush()
        audit.record(ctx, "exam.published", target=("exam", exam_id))


def start_exam(ctx: Ctx, exam_id: uuid.UUID) -> s.AttemptView:
    close_overdue(ctx)
    exam = find(ctx, Exam, exam_id)
    running = ctx.db.scalars(mine(ctx, ExamAttempt).where(ExamAttempt.status == "in_progress")).one_or_none()
    if running:
        if running.exam_id != exam_id:
            raise ApiError("exam_in_progress")
        return attempt(ctx, running.id)
    if exam.status != "published":
        raise ApiError("not_found")
    if exam.kind == "class" and ctx.db.scalars(mine(ctx, ExamAttempt).where(ExamAttempt.exam_id == exam_id)).first():
        raise ApiError("already_submitted")
    row = ExamAttempt(
        tenant_id=ctx.tenant_id,
        id=uuid.uuid4(),
        learner_id=ctx.member_id,
        exam_id=exam_id,
        status="in_progress",
        started_at=ctx.now,
        deadline_at=ctx.now + timedelta(minutes=exam.minutes),
        max_score=exam.total_points,
    )
    ctx.db.add(row)
    try:
        ctx.db.flush()
    except IntegrityError as error:  # two tabs pressed start at the same moment
        raise ApiError("conflict") from error
    return attempt(ctx, row.id)


def _exam_questions(ctx: Ctx, exam_id: uuid.UUID) -> list[tuple[ExamQuestion, Question]]:
    rows = ctx.db.execute(
        select(ExamQuestion, Question)
        .join(Question, (Question.tenant_id == ExamQuestion.tenant_id) & (Question.id == ExamQuestion.question_id))
        .where(ExamQuestion.tenant_id == ctx.tenant_id, ExamQuestion.exam_id == exam_id)
        .order_by(ExamQuestion.position)
    )
    return [(row[0], row[1]) for row in rows]


def _answers(ctx: Ctx, attempt_id: uuid.UUID) -> dict[uuid.UUID, ExamAnswer]:
    rows = ctx.db.scalars(within(ctx, ExamAnswer).where(ExamAnswer.attempt_id == attempt_id))
    return {row.question_id: row for row in rows}


def attempt(ctx: Ctx, attempt_id: uuid.UUID) -> s.AttemptView:
    row = find_mine(ctx, ExamAttempt, attempt_id)
    exam = find(ctx, Exam, row.exam_id)
    pairs, answers = _exam_questions(ctx, exam.id), _answers(ctx, row.id)
    shown = views(ctx, [item for _, item in pairs], hints=False, salt=str(row.id))
    items = []
    for (link, _), view in zip(pairs, shown, strict=True):
        saved = answers.get(view.id)
        items.append(
            s.ExamItem(
                position=link.position,
                points=link.points,
                question=view,
                answer=ANSWER.validate_python(saved.answer) if saved and saved.answer else None,
                revision=saved.revision if saved else 0,
                saved_at=saved.saved_at if saved else None,
                flagged=saved.flagged if saved else False,
                confidence=saved.confidence if saved else None,
            )
        )
    return s.AttemptView(
        id=row.id,
        exam_id=exam.id,
        title=exam.title,
        subject_id=exam.subject_id,
        status=cast(Status, row.status),
        started_at=row.started_at,
        deadline_at=row.deadline_at,
        server_now=ctx.now,
        remaining_seconds=_remaining(ctx, row),
        items=items,
        synthetic=exam.synthetic,
    )


def _remaining(ctx: Ctx, row: ExamAttempt) -> int:
    if row.status != "in_progress":
        return 0
    return max(0, int((row.deadline_at - ctx.now).total_seconds()))


def save_answer(ctx: Ctx, attempt_id: uuid.UUID, question_id: uuid.UUID, save: s.ExamAnswerSave) -> s.AnswerReceipt:
    """Autosave. An older revision that arrives late is acknowledged but never overwrites a newer one."""
    row = find_mine(ctx, ExamAttempt, attempt_id, lock=True)
    if row.status != "in_progress" or ctx.now >= row.deadline_at:
        raise ApiError("exam_closed")
    asked = ctx.db.scalars(
        within(ctx, ExamQuestion).where(ExamQuestion.exam_id == row.exam_id, ExamQuestion.question_id == question_id)
    ).one_or_none()
    if asked is None:
        raise ApiError("not_found")
    kind = find(ctx, Question, question_id).kind
    if save.answer is not None and save.answer.kind not in {kind, "unknown"}:
        raise ApiError("invalid_request", details=[Issue(field="answer", code="does_not_fit")])
    saved = _answers(ctx, attempt_id).get(question_id)
    if saved is None:
        saved = ExamAnswer(
            tenant_id=ctx.tenant_id,
            id=uuid.uuid4(),
            learner_id=ctx.member_id,
            attempt_id=attempt_id,
            question_id=question_id,
            revision=0,
            saved_at=ctx.now,
        )
        ctx.db.add(saved)
    if save.revision > saved.revision:
        saved.answer = save.answer.model_dump(mode="json") if save.answer else None
        saved.revision, saved.saved_at = save.revision, ctx.now
        saved.flagged, saved.confidence = save.flagged, save.confidence
    ctx.db.flush()
    return s.AnswerReceipt(
        question_id=question_id,
        revision=saved.revision,
        saved_at=saved.saved_at,
        remaining_seconds=_remaining(ctx, row),
    )


def submit(ctx: Ctx, attempt_id: uuid.UUID) -> s.ExamResult:
    """Handing in twice, from two tabs or after a lost response, returns the same result."""
    row = find_mine(ctx, ExamAttempt, attempt_id, lock=True)
    if row.status == "in_progress":
        _close(ctx, row)
    return result(ctx, attempt_id)


def close_overdue(ctx: Ctx) -> None:
    """Hand in an exam whose time ran out. Runs when the learner comes back, with the time that was fixed at start."""
    overdue = mine(ctx, ExamAttempt).where(ExamAttempt.status == "in_progress", ExamAttempt.deadline_at <= ctx.now)
    for row in ctx.db.scalars(overdue.with_for_update()):
        _close(ctx, row)


def _close(ctx: Ctx, row: ExamAttempt) -> None:
    late = ctx.now >= row.deadline_at
    row.status, row.submitted_by = "submitted", "deadline" if late else "learner"
    row.submitted_at = row.deadline_at if late else ctx.now
    ctx.db.flush()  # from here on the row policy opens the solutions of this attempt
    answers, earned, waiting = _answers(ctx, row.id), 0.0, 0
    for link, item in _exam_questions(ctx, row.exam_id):
        saved = answers.get(item.id)
        if saved is None or saved.answer is None:
            if saved is None:
                saved = ExamAnswer(
                    tenant_id=ctx.tenant_id,
                    id=uuid.uuid4(),
                    learner_id=ctx.member_id,
                    attempt_id=row.id,
                    question_id=item.id,
                    revision=0,
                    saved_at=row.submitted_at,
                    flagged=False,
                )
                ctx.db.add(saved)
            # A blank costs its points, but it says nothing about what the learner knows: no evidence is recorded.
            saved.result, saved.points, saved.feedback = "incorrect", 0, {"note": "blank", "parts": []}
            continue
        answer = ANSWER.validate_python(saved.answer)
        try:
            grade = grade_answer(ctx, item.id, answer).grade
        except ApiError:
            grade = grading.Grade("incorrect", 0, note="invalid")
        saved.result = grade.result
        saved.feedback = {"note": grade.note, "parts": [[part.id, part.label, part.ok] for part in grade.parts]}
        if grade.result == "needs_review":
            waiting += 1
        else:
            saved.points = round(link.points * grade.score, 2)
            earned += saved.points
        ctx.app.bus.publish(
            ctx,
            ExamAnswerGraded(
                exam_attempt_id=row.id,
                question_id=item.id,
                concept_id=item.concept_id,
                subject_id=item.subject_id,
                question_kind=item.kind,
                difficulty=item.difficulty,
                expected_ms=item.expected_seconds * 1000,
                answer=saved.answer,
                result=grade.result,
                score=grade.score,
                tags=grade.tags,
                confidence=saved.confidence,
                at=row.submitted_at,
            ),
        )
    row.score = round(earned, 2)
    if not waiting:
        row.status = "graded"
    ctx.db.flush()
    if not waiting:
        _announce(ctx, row)


def _announce(ctx: Ctx, row: ExamAttempt) -> None:
    exam = find(ctx, Exam, row.exam_id)
    percent = round(100 * (row.score or 0) / row.max_score, 1)
    at = row.submitted_at or ctx.now
    ctx.app.bus.publish(ctx, ExamGraded(row.learner_id, exam.id, row.id, exam.subject_id, percent, at))


def result(ctx: Ctx, attempt_id: uuid.UUID, learner_id: uuid.UUID | None = None) -> s.ExamResult:
    """The learner's own result, or a learner of theirs when a teacher asks: row security decides."""
    row = find(ctx, ExamAttempt, attempt_id)
    if row.learner_id != (learner_id or ctx.member_id):
        raise ApiError("not_found")
    if row.status == "in_progress":
        raise ApiError("attempt_required")
    exam = find(ctx, Exam, row.exam_id)
    pairs, answers = _exam_questions(ctx, exam.id), _answers(ctx, row.id)
    keys = {
        item.id: item
        for item in ctx.db.scalars(
            within(ctx, QuestionSolution).where(QuestionSolution.id.in_([q.id for _, q in pairs]))
        )
    }
    shown = views(ctx, [item for _, item in pairs], hints=False, salt=str(row.id))
    items: list[s.ResultItem] = []
    scores: dict[uuid.UUID, list[float]] = defaultdict(lambda: [0.0, 0.0])
    titles: dict[uuid.UUID, Title] = {}
    for (link, _), view in zip(pairs, shown, strict=True):
        saved, key = answers[view.id], keys[view.id]
        details = saved.feedback or {}
        items.append(
            s.ResultItem(
                position=link.position,
                points=link.points,
                earned=saved.points,
                question=view,
                answer=ANSWER.validate_python(saved.answer) if saved.answer else None,
                feedback=s.FeedbackView(
                    attempt_id=saved.id,
                    question_id=view.id,
                    result=cast(s.ResultName, saved.result),
                    score=round((saved.points or 0) / link.points, 3),
                    parts=[s.PartView(id=p[0], label=p[1], ok=p[2]) for p in details.get("parts", [])],
                    note=details.get("comment") or details.get("note"),
                    solution=s.SolutionBody.model_validate(key.answer),
                    explanation=key.explanation,
                    source=view.source,
                ),
            )
        )
        titles[view.concept_id] = view.concept_title
        scores[view.concept_id][0] += saved.points or 0
        scores[view.concept_id][1] += link.points
    submitted_at = row.submitted_at or row.deadline_at
    return s.ExamResult(
        attempt_id=row.id,
        exam_id=exam.id,
        title=exam.title,
        subject_id=exam.subject_id,
        status=cast(Any, row.status),
        submitted_by=cast(Any, row.submitted_by),
        submitted_at=submitted_at,
        minutes_used=max(1, round((submitted_at - row.started_at).total_seconds() / 60)),
        earned=row.score or 0,
        max_score=row.max_score,
        percent=round(100 * (row.score or 0) / row.max_score, 1),
        waiting_for_review=sum(item.feedback is not None and item.feedback.result == "needs_review" for item in items),
        items=items,
        by_concept=[
            s.ConceptScore(concept_id=concept, title=titles[concept], earned=round(earned, 2), points=points)
            for concept, (earned, points) in sorted(scores.items(), key=lambda pair: pair[1][0] / pair[1][1])
        ],
        synthetic=exam.synthetic,
    )


def attempts(ctx: Ctx, learner_id: uuid.UUID | None = None, limit: int = 50) -> list[s.AttemptSummary]:
    rows = ctx.db.execute(
        select(ExamAttempt, Exam)
        .join(Exam, (Exam.tenant_id == ExamAttempt.tenant_id) & (Exam.id == ExamAttempt.exam_id))
        .where(ExamAttempt.tenant_id == ctx.tenant_id, ExamAttempt.learner_id == (learner_id or ctx.member_id))
        .order_by(ExamAttempt.started_at.desc())
        .limit(limit)
    )
    return [
        s.AttemptSummary(
            id=row.id,
            exam_id=exam.id,
            title=exam.title,
            subject_id=exam.subject_id,
            status=cast(Status, row.status),
            started_at=row.started_at,
            percent=None if row.status == "in_progress" else round(100 * (row.score or 0) / row.max_score, 1),
        )
        for row, exam in rows
    ]


def attempts_of_exam(
    ctx: Ctx, exam_id: uuid.UUID, since: datetime | None = None
) -> dict[uuid.UUID, tuple[str, float | None]]:
    """learner → (status, percent) of the latest attempt. Row security limits this to the caller's learners."""
    query = within(ctx, ExamAttempt).where(ExamAttempt.exam_id == exam_id).order_by(ExamAttempt.started_at)
    rows = ctx.db.scalars(query.where(ExamAttempt.started_at >= since) if since else query)
    return {
        row.learner_id: (row.status, None if row.score is None else round(100 * row.score / row.max_score, 1))
        for row in rows
    }


def has_running_exam(ctx: Ctx) -> uuid.UUID | None:
    return ctx.db.scalars(
        select(ExamAttempt.id).where(
            ExamAttempt.tenant_id == ctx.tenant_id,
            ExamAttempt.learner_id == ctx.member_id,
            ExamAttempt.status == "in_progress",
        )
    ).one_or_none()


def frequency(ctx: Ctx, subject_id: uuid.UUID) -> s.FrequencyReport:
    if subject_id not in academic.subject_titles(ctx):
        raise ApiError("not_found")
    rows = ctx.db.execute(text("SELECT * FROM ascend.topic_frequency(:subject)"), {"subject": subject_id}).all()
    titles = {item.id: item.title for item in academic.concepts(ctx, subject_id=subject_id)}
    topics = [
        s.TopicFrequency(
            concept_id=row.concept_id,
            title=titles[row.concept_id],
            appearances=row.appearances,
            papers=row.papers,
            years=row.years or [],
        )
        for row in rows
        if row.concept_id in titles
    ]
    return s.FrequencyReport(
        subject_id=subject_id,
        papers=rows[0].subject_papers if rows else 0,
        synthetic=any(row.synthetic for row in rows),
        topics=sorted(topics, key=lambda topic: (-topic.papers, -topic.appearances, topic.title.ar)),
    )


# ------------------------------------------------------------------ the learner's exam calendar
def exam_dates(ctx: Ctx, learner_id: uuid.UUID | None = None) -> list[s.ExamDateView]:
    query = within(ctx, ExamDate).where(ExamDate.learner_id == (learner_id or ctx.member_id)).order_by(ExamDate.exam_on)
    return [
        s.ExamDateView(subject_id=row.subject_id, exam_on=row.exam_on, priority=row.priority)
        for row in ctx.db.scalars(query)
    ]


def next_exam(ctx: Ctx, subject_id: uuid.UUID, today: date) -> date | None:
    return next(
        (item.exam_on for item in exam_dates(ctx) if item.subject_id == subject_id and item.exam_on > today), None
    )


def replace_exam_dates(ctx: Ctx, dates: s.ExamDates) -> list[s.ExamDateView]:
    if len({item.subject_id for item in dates.items}) != len(dates.items):
        raise ApiError("invalid_request", details=[Issue(field="items", code="duplicate_subject")])
    ctx.db.execute(delete(ExamDate).where(ExamDate.tenant_id == ctx.tenant_id, ExamDate.learner_id == ctx.member_id))
    ctx.db.add_all(
        ExamDate(tenant_id=ctx.tenant_id, id=uuid.uuid4(), learner_id=ctx.member_id, **item.model_dump())
        for item in dates.items
    )
    try:
        ctx.db.flush()
    except IntegrityError as error:
        raise ApiError("invalid_request", details=[Issue(field="items", code="unknown_subject")]) from error
    return exam_dates(ctx)


# ------------------------------------------------------------------ answers that wait for a teacher
def review_queue(ctx: Ctx, limit: int = 50) -> list[s.ReviewQueueItem]:
    rows = ctx.db.execute(
        select(ExamAnswer, ExamAttempt, Exam, Question, QuestionSolution, ExamQuestion.points)
        .join(ExamAttempt, (ExamAttempt.tenant_id == ExamAnswer.tenant_id) & (ExamAttempt.id == ExamAnswer.attempt_id))
        .join(Exam, (Exam.tenant_id == ExamAttempt.tenant_id) & (Exam.id == ExamAttempt.exam_id))
        .join(Question, (Question.tenant_id == ExamAnswer.tenant_id) & (Question.id == ExamAnswer.question_id))
        .join(
            QuestionSolution, (QuestionSolution.tenant_id == Question.tenant_id) & (QuestionSolution.id == Question.id)
        )
        .join(
            ExamQuestion,
            (ExamQuestion.tenant_id == Exam.tenant_id)
            & (ExamQuestion.exam_id == Exam.id)
            & (ExamQuestion.question_id == Question.id),
        )
        .where(ExamAnswer.tenant_id == ctx.tenant_id, ExamAnswer.result == "needs_review")
        .order_by(ExamAttempt.submitted_at, ExamAnswer.id)
        .limit(limit)
    ).all()
    names = identity.member_names(ctx, {row[0].learner_id for row in rows})
    shown = views(ctx, [row[3] for row in rows], hints=False)
    items = []
    for (answer, taken, exam, _, solution, points), view in zip(rows, shown, strict=True):
        parts = (answer.feedback or {}).get("parts", [])
        rubric = [s.RubricIdea.model_validate(item) for item in solution.rubric]
        met = {part[0] for part in parts if part[2]}
        share = sum(idea.points for idea in rubric if idea.id in met) / (sum(idea.points for idea in rubric) or 1)
        items.append(
            s.ReviewQueueItem(
                answer_id=answer.id,
                attempt_id=taken.id,
                learner_id=answer.learner_id,
                learner_name=names.get(answer.learner_id, ""),
                exam_title=exam.title,
                question=view,
                answer=ANSWER.validate_python(answer.answer),
                points=points,
                model_answer=solution.answer.get("model_answer"),
                rubric=rubric,
                suggested=round(points * share, 2),
                submitted_at=taken.submitted_at or taken.deadline_at,
            )
        )
    return items


def grade_manually(ctx: Ctx, answer_id: uuid.UUID, mark: s.ManualGrade) -> None:
    query = within(ctx, ExamAnswer).where(ExamAnswer.id == answer_id, ExamAnswer.result == "needs_review")
    row = ctx.db.scalars(query.with_for_update()).one_or_none()
    if row is None:
        raise ApiError("not_found")
    taken = find(ctx, ExamAttempt, row.attempt_id)
    points = ctx.db.scalars(
        select(ExamQuestion.points).where(
            ExamQuestion.tenant_id == ctx.tenant_id,
            ExamQuestion.exam_id == taken.exam_id,
            ExamQuestion.question_id == row.question_id,
        )
    ).one()
    if mark.points > points:
        raise ApiError("invalid_request", details=[Issue(field="points", code="too_many")])
    share = mark.points / points
    row.points, row.graded_by = mark.points, ctx.member_id
    row.result = "correct" if share >= 0.999 else ("partial" if share >= grading.HALF else "incorrect")
    row.feedback = {**(row.feedback or {}), "comment": mark.comment or None}
    ctx.db.flush()
    answers = _answers(ctx, taken.id).values()
    taken.score = round(sum(item.points or 0 for item in answers), 2)
    if all(item.result != "needs_review" for item in answers):
        taken.status = "graded"
    ctx.db.flush()
    audit.record(ctx, "answer.graded", target=("exam_answer", answer_id), points=mark.points)


@dataclass(frozen=True, slots=True)
class HumanGrade:
    exam_attempt_id: uuid.UUID
    question_id: uuid.UUID
    result: s.ResultName
    score: float


def human_grades(ctx: Ctx, waiting: Iterable[tuple[uuid.UUID, uuid.UUID]]) -> list[HumanGrade]:
    """Which of these (exam attempt, question) answers a teacher has graded since."""
    wanted = set(waiting)
    if not wanted:
        return []
    rows = ctx.db.execute(
        select(ExamAnswer, ExamQuestion.points)
        .join(ExamAttempt, (ExamAttempt.tenant_id == ExamAnswer.tenant_id) & (ExamAttempt.id == ExamAnswer.attempt_id))
        .join(
            ExamQuestion,
            (ExamQuestion.tenant_id == ExamAttempt.tenant_id)
            & (ExamQuestion.exam_id == ExamAttempt.exam_id)
            & (ExamQuestion.question_id == ExamAnswer.question_id),
        )
        .where(
            ExamAnswer.tenant_id == ctx.tenant_id,
            ExamAnswer.learner_id == ctx.member_id,
            ExamAnswer.attempt_id.in_({pair[0] for pair in wanted}),
            ExamAnswer.result != "needs_review",
            ExamAnswer.graded_by.is_not(None),
        )
    )
    return [
        HumanGrade(
            row.attempt_id, row.question_id, cast(s.ResultName, row.result), round((row.points or 0) / points, 3)
        )
        for row, points in rows
        if (row.attempt_id, row.question_id) in wanted
    ]


# ------------------------------------------------------------------ authoring
def _authored(ctx: Ctx, rows: Sequence[Question]) -> list[s.AuthoredQuestion]:
    keys = {
        item.id: item
        for item in ctx.db.scalars(
            within(ctx, QuestionSolution).where(QuestionSolution.id.in_([row.id for row in rows]))
        )
    }
    names = identity.member_names(ctx, {row.author_id for row in rows if row.author_id})
    return [
        s.AuthoredQuestion(
            question=view,
            solution=s.SolutionBody.model_validate(keys[row.id].answer),
            explanation=keys[row.id].explanation,
            rubric=[s.RubricIdea.model_validate(item) for item in keys[row.id].rubric],
            purpose=cast(Any, row.purpose),
            status=cast(Any, row.status),
            author_name=names.get(row.author_id) if row.author_id else None,
            editable=ctx.is_admin or row.author_id == ctx.member_id,
        )
        for row, view in zip(rows, views(ctx, rows), strict=True)
    ]


def authored_page(
    ctx: Ctx, subject_id: uuid.UUID | None, concept_id: uuid.UUID | None, only_mine: bool, offset: int, limit: int
) -> s.AuthoredPage:
    query = within(ctx, Question)
    if subject_id:
        query = query.where(Question.subject_id == subject_id)
    if concept_id:
        query = query.where(Question.concept_id == concept_id)
    if only_mine:
        query = query.where(Question.author_id == ctx.member_id)
    total = ctx.db.scalar(select(func.count()).select_from(query.subquery())) or 0
    page = ctx.db.scalars(query.order_by(Question.updated_at.desc(), Question.id).offset(offset).limit(limit)).all()
    more = offset + limit < total
    return s.AuthoredPage(items=_authored(ctx, page), total=total, next_offset=offset + limit if more else None)


def _check(draft: s.QuestionDraft) -> None:
    problems = grading.check_key(grading.Key(draft.payload, draft.solution, tuple(draft.rubric)))
    if problems:
        raise ApiError("invalid_request", details=[Issue(field=f"solution.{name}", code="key") for name in problems])


def save_question(ctx: Ctx, draft: s.QuestionDraft, question_id: uuid.UUID | None = None) -> s.AuthoredQuestion:
    """Create, or edit one's own question. The key must be able to grade its own model answer before it is saved."""
    _check(draft)
    concept = academic.concept(ctx, draft.concept_id)
    values = {
        "subject_id": concept.subject_id,
        "concept_id": concept.id,
        "kind": draft.payload.kind,
        "prompt": draft.prompt,
        "payload": draft.payload.model_dump(mode="json"),
        "hint": draft.hint,
        "difficulty": draft.difficulty,
        "expected_seconds": draft.expected_seconds,
        "purpose": draft.purpose,
        "status": draft.status,
        "document_id": draft.document_id,
        "page_number": draft.page_number,
        "updated_at": ctx.now,
    }
    key: dict[str, Any] = {
        "answer": draft.solution.model_dump(mode="json", exclude_none=True),
        "explanation": draft.explanation,
        "rubric": [idea.model_dump(mode="json") for idea in draft.rubric],
    }
    if question_id is None:
        row = Question(tenant_id=ctx.tenant_id, id=uuid.uuid4(), author_id=ctx.member_id, synthetic=False, **values)
        ctx.db.add(row)
        ctx.db.flush()
        ctx.db.add(QuestionSolution(tenant_id=ctx.tenant_id, id=row.id, error_tags={}, **key))
    else:
        row = _editable(ctx, question_id)
        for name, value in values.items():
            setattr(row, name, value)
        solution = find(ctx, QuestionSolution, question_id)
        for name, value in key.items():
            setattr(solution, name, value)
    try:
        ctx.db.flush()
    except IntegrityError as error:
        raise refusal("concept_id", "unknown_concept") from error
    audit.record(ctx, "question.saved", target=("question", row.id), status=draft.status)
    return _authored(ctx, [row])[0]


def _editable(ctx: Ctx, question_id: uuid.UUID) -> Question:
    row = find(ctx, Question, question_id)
    if not ctx.is_admin and row.author_id != ctx.member_id:
        raise ApiError("forbidden")
    return row


def set_question_status(ctx: Ctx, question_id: uuid.UUID, status: str) -> s.AuthoredQuestion:
    row = _editable(ctx, question_id)
    row.status, row.updated_at = status, ctx.now
    ctx.db.flush()
    audit.record(ctx, "question.status", target=("question", row.id), status=status)
    return _authored(ctx, [row])[0]
