"""Home reads the other modules and decides one thing: what deserves the next hour."""

from __future__ import annotations

import uuid
from collections import Counter
from datetime import date, datetime, time, timedelta
from typing import Any, cast
from zoneinfo import ZoneInfo

from ascend_api.core.context import Ctx
from ascend_api.core.reasons import ReasonCode, why
from ascend_api.core.shared import Title
from ascend_api.modules.academic import service as academic
from ascend_api.modules.assessment import service as assessment
from ascend_api.modules.cortex import service as cortex
from ascend_api.modules.cortex.schemas import Recommendation, Target
from ascend_api.modules.identity import service as identity
from ascend_api.modules.learning import service as learning
from ascend_api.modules.memory import service as memory
from ascend_api.modules.planner import service as planner
from ascend_api.modules.studio import service as studio
from ascend_api.modules.studio.schemas import MyAssignment

from . import schemas


def home(ctx: Ctx) -> schemas.Home:
    workspace = identity.tenant(ctx)
    return schemas.Home(
        membership_id=ctx.member_id,
        display_name=ctx.display_name,
        portal=ctx.role,
        tenant_name=workspace.name,
        synthetic=workspace.synthetic,
        student=None if ctx.is_staff else _student(ctx),
        staff=_staff(ctx) if ctx.is_staff else None,
    )


def _open_session(ctx: Ctx) -> schemas.OpenSession | None:
    view = learning.current_view(ctx).session
    if view is None:
        return None
    return schemas.OpenSession(
        id=view.id,
        concept_title=view.concept.title,
        mode=view.mode,
        step=view.step,
        progress=view.progress,
        status=cast(Any, view.status),
    )


def _next_action(
    ctx: Ctx,
    session: schemas.OpenSession | None,
    due: int,
    given: list[MyAssignment],
    advice: list[Recommendation],
) -> schemas.NextAction:
    """In order: what is already running, what someone is waiting for, what is about to be forgotten, what is new."""
    if running := assessment.has_running_exam(ctx):
        return schemas.NextAction(
            kind="running_exam",
            title=None,
            target=Target(),
            exam_attempt_id=running,
            minutes=None,
            reasons=[why(ReasonCode.EXAM_RUNNING)],
        )
    if session:
        return schemas.NextAction(
            kind="continue_session",
            title=session.concept_title,
            target=Target(),
            session_id=session.id,
            minutes=None,
            reasons=[why(ReasonCode.SESSION_OPEN)],
        )
    pressing = [item for item in given if not item.done and item.due_at < ctx.now + timedelta(days=2)]
    if pressing:
        item = pressing[0]
        return schemas.NextAction(
            kind="assignment",
            title=Title(ar=item.title, en=item.title),
            target=Target(subject_id=item.subject_id, concept_id=item.concept_id, lab_id=item.lab_id),
            assignment_id=item.id,
            minutes=None,
            reasons=[why(ReasonCode.ASSIGNED_BY_TEACHER)],
        )
    if due:
        return schemas.NextAction(
            kind="review",
            title=None,
            target=Target(),
            minutes=min(30, max(5, 3 * due)),
            reasons=[why(ReasonCode.DUE_TODAY, count=due)],
        )
    following = planner.next_concept(ctx)
    if following:
        concept_id, subject_id, reasons = following
        concept = academic.concept(ctx, concept_id)
        return schemas.NextAction(
            kind="learn",
            title=concept.title,
            target=Target(subject_id=subject_id, concept_id=concept_id),
            minutes=concept.minutes,
            reasons=reasons,
        )
    if advice:
        first = advice[0]
        return schemas.NextAction(
            kind="explore", title=first.title, target=first.target, minutes=first.minutes, reasons=first.reasons
        )
    return schemas.NextAction(kind="explore", title=None, target=Target(), minutes=None, reasons=[])


def _student(ctx: Ctx) -> schemas.StudentHome:
    learning.catch_up(ctx)
    today = identity.local_today(ctx)
    session, waiting = _open_session(ctx), memory.due(ctx)
    given = [item for item in studio.my_studies(ctx).assignments if not item.done]
    advice = cortex.recommendations(ctx, 4)
    subjects = academic.subject_titles(ctx)
    earned = planner.achievements(ctx).items
    ahead = [item for item in assessment.exam_dates(ctx) if item.exam_on >= today]
    week = _week(ctx, today)
    return schemas.StudentHome(
        today=today,
        next_action=_next_action(ctx, session, len(waiting), given, advice),
        session=session,
        world=learning.progress(ctx),
        due_reviews=len(waiting),
        missions=planner.missions(ctx),
        plan=planner.plan(ctx, today, 1).days[0].items,
        recommendations=advice,
        exams=[
            schemas.Countdown(
                subject_id=item.subject_id,
                title=subjects[item.subject_id],
                exam_on=item.exam_on,
                days=(item.exam_on - today).days,
            )
            for item in ahead
        ],
        assignments=given[:4],
        achievements=earned[:3],
        achievements_total=len(earned),
        week=week,
        week_minutes=learning.study_minutes(ctx, ctx.now - timedelta(days=7)),
    )


def _week(ctx: Ctx, today: date) -> list[schemas.DayActivity]:
    zone = ZoneInfo(identity.preferences(ctx).time_zone)
    first = today - timedelta(days=6)
    answers: Counter[date] = Counter()
    correct: Counter[date] = Counter()
    for fact in learning.attempt_facts(ctx, datetime.combine(first, time.min, zone)):
        day = fact.at.astimezone(zone).date()
        answers[day] += 1
        correct[day] += fact.result == "correct"
    days = [first + timedelta(days=offset) for offset in range(7)]
    return [schemas.DayActivity(on=day, answers=answers[day], correct=correct[day]) for day in days]


def _staff(ctx: Ctx) -> schemas.StaffHome:
    groups = studio.classes(ctx)
    today = identity.local_today(ctx)
    attention: list[schemas.AttentionRow] = []
    seen: set[uuid.UUID] = set()
    for group in groups if ctx.role == "teacher" else []:
        for learner in studio.class_detail(ctx, group.id).learners:
            if learner.needs_attention and learner.learner_id not in seen:
                seen.add(learner.learner_id)
                attention.append(schemas.AttentionRow(class_id=group.id, class_name=group.name, learner=learner))
    attention.sort(key=lambda row: (-len(row.learner.needs_attention), row.learner.name))
    due = [item for item in studio.assignments(ctx).items if item.status == "published" and item.due_at > ctx.now]
    return schemas.StaffHome(
        classes=groups,
        today_lessons=[slot for slot in studio.schedule(ctx) if slot.weekday == today.weekday()],
        waiting_reviews=len(assessment.review_queue(ctx)),
        attention=attention[:6],
        due_assignments=[
            schemas.AssignmentLine(
                id=item.id,
                title=item.title,
                class_name=item.class_name,
                due_at=item.due_at,
                done_count=item.done_count,
                learner_count=item.learner_count,
            )
            for item in sorted(due, key=lambda item: item.due_at)[:5]
        ],
    )
