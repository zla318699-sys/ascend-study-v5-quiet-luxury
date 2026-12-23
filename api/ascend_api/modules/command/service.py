"""Command Center: understand, propose, and run only what the person confirmed."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import assert_never

from pydantic import TypeAdapter

from ascend_api.core.context import Ctx
from ascend_api.core.http import ApiError
from ascend_api.core.security import read_claims, sign_claims
from ascend_api.core.shared import Title
from ascend_api.core.text import normalize
from ascend_api.modules.academic import service as academic
from ascend_api.modules.academic.schemas import SubjectView
from ascend_api.modules.assessment import service as assessment
from ascend_api.modules.assessment.schemas import CustomExam, ExamDates, ExamDateView
from ascend_api.modules.identity import service as identity
from ascend_api.modules.learning import service as learning
from ascend_api.modules.learning.schemas import SessionStart
from ascend_api.modules.materials import service as materials
from ascend_api.modules.planner import service as planner

from . import intents, schemas

PURPOSE = "command"
TTL = timedelta(minutes=5)
INTENT: TypeAdapter[intents.Intent] = TypeAdapter(intents.Intent)


def _vocabulary(ctx: Ctx) -> intents.Vocabulary:
    return intents.Vocabulary(
        [intents.named_subject(item.id, item.title.ar, item.title.en, item.code) for item in academic.subjects(ctx)],
        [
            intents.Named(item.id, (item.title.ar, item.title.en, item.code.replace("-", " ")), item.subject_id)
            for item in academic.concepts(ctx)
        ],
        identity.local_today(ctx),
    )


def _title(ctx: Ctx, intent: intents.Intent) -> Title | None:
    if concept_id := getattr(intent, "concept_id", None):
        return academic.concept(ctx, concept_id).title
    subject_id = getattr(intent, "subject_id", None)
    return academic.subject_titles(ctx).get(subject_id) if subject_id else None


def interpret(ctx: Ctx, text: str) -> schemas.Interpretation:
    key = ctx.app.settings.key
    result = []
    for match in intents.interpret(text, _vocabulary(ctx)):
        token = None
        if isinstance(match.intent, intents.CONSEQUENTIAL):
            claims = {
                "member": str(ctx.member_id),
                "id": str(uuid.uuid4()),
                "intent": match.intent.model_dump(mode="json"),
            }
            token = sign_claims(key, PURPOSE, claims, ctx.now, TTL)
        result.append(
            schemas.Suggestion(
                intent=match.intent,
                title=_title(ctx, match.intent),
                confidence="high" if match.score >= 2.4 else "medium" if match.score >= 1.8 else "low",
                confirm_token=token,
            )
        )
    return schemas.Interpretation(suggestions=result)


def run(ctx: Ctx, token: str) -> schemas.Outcome:
    """The token carries the exact action that was shown. It is bound to this member and expires in five minutes."""
    claims = read_claims(ctx.app.settings.key, PURPOSE, token, ctx.now)
    if claims is None or claims.get("member") != str(ctx.member_id):
        raise ApiError("confirmation_required")
    intent = INTENT.validate_python(claims["intent"])
    match intent:
        case intents.Study():
            view = learning.start_session(ctx, SessionStart(concept_id=intent.concept_id, mode=intent.mode))
            return schemas.Outcome(kind="study", session_id=view.id)
        case intents.MakeExam():
            request = CustomExam(**intent.model_dump(exclude={"kind"}))
            exam = assessment.create_custom(ctx, request, learning.mastery_scores(ctx), exam_id=uuid.UUID(claims["id"]))
            return schemas.Outcome(kind="exam", exam_id=exam.id)
        case intents.BuildPlan():
            plan = planner.generate(ctx, intent.days)
            return schemas.Outcome(kind="plan", planned=sum(len(day.items) for day in plan.days))
        case intents.SetExamDate():
            dates = [item for item in assessment.exam_dates(ctx) if item.subject_id != intent.subject_id]
            dates.append(ExamDateView(subject_id=intent.subject_id, exam_on=intent.exam_on))
            assessment.replace_exam_dates(ctx, ExamDates(items=dates))
            return schemas.Outcome(kind="exam_date")
        case intents.EndSession():
            session = learning.current_session(ctx)
            if session is None:
                raise ApiError("not_found")
            learning.abandon_session(ctx, session.id)
            return schemas.Outcome(kind="end_session", session_id=session.id)
        case intents.OpenPage() | intents.SetAppearance() | intents.WhatNext() | intents.HowAmI():
            raise ApiError("invalid_request")  # nothing to confirm: the client handles these itself
        case _:
            assert_never(intent)


def _names(subject: SubjectView) -> str:
    return normalize(f"{subject.title.ar} {subject.title.en} {subject.code}")


def search(ctx: Ctx, query: str) -> schemas.Search:
    wanted = normalize(query)
    return schemas.Search(
        subjects=[item for item in academic.subjects(ctx) if wanted in _names(item)],
        concepts=academic.find_concepts(ctx, query, 6),
        pages=materials.search(ctx, query, None, 8),
        notes=[] if ctx.is_staff else materials.find_notes(ctx, query, 4),
    )
