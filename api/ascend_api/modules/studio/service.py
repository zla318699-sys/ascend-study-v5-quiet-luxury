"""Teacher & Institution Studio. Row security decides whose learners are visible; this module adds the meaning."""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Sequence
from datetime import date, timedelta
from typing import Any, cast
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ascend_api.core import audit
from ascend_api.core.context import Ctx
from ascend_api.core.http import ApiError, Issue, refusal
from ascend_api.core.query import find, within
from ascend_api.modules.academic import service as academic
from ascend_api.modules.assessment import service as assessment
from ascend_api.modules.identity import service as identity
from ascend_api.modules.learning import service as learning
from ascend_api.modules.learning.diagnosis import MistakeKind
from ascend_api.modules.memory import service as memory
from ascend_api.modules.planner import service as planner
from ascend_api.modules.simulation import service as simulation

from . import schemas
from .models import Assignment, ClassGroup, ClassMember, Department, ScheduleSlot

WINDOW = timedelta(days=14)


# ------------------------------------------------------------------ departments
def departments(ctx: Ctx) -> schemas.Departments:
    rows = ctx.db.scalars(within(ctx, Department).order_by(Department.name)).all()
    names = identity.member_names(ctx, {row.head_id for row in rows if row.head_id})
    counts = dict(
        ctx.db.execute(
            select(ClassGroup.department_id, func.count())
            .where(ClassGroup.tenant_id == ctx.tenant_id)
            .group_by(ClassGroup.department_id)
        ).all()
    )
    return schemas.Departments(
        items=[
            schemas.DepartmentView(
                id=row.id,
                name=row.name,
                head_id=row.head_id,
                head_name=names.get(row.head_id) if row.head_id else None,
                class_count=counts.get(row.id, 0),
            )
            for row in rows
        ]
    )


def _teacher(ctx: Ctx, member_id: uuid.UUID | None) -> None:
    if member_id and not identity.members_with_role(ctx, {member_id}, "teacher"):
        raise refusal("teacher_id", "unknown_teacher")


def save_department(
    ctx: Ctx, new: schemas.DepartmentSave, department_id: uuid.UUID | None = None
) -> schemas.Departments:
    _teacher(ctx, new.head_id)
    row = find(ctx, Department, department_id) if department_id else None
    if row is None:
        row = Department(tenant_id=ctx.tenant_id, id=uuid.uuid4())
        ctx.db.add(row)
    row.name, row.head_id = new.name, new.head_id
    _flush(ctx)
    audit.record(ctx, "department.saved", target=("department", row.id))
    return departments(ctx)


def delete_department(ctx: Ctx, department_id: uuid.UUID) -> None:
    """Classes stay; they simply lose the department."""
    ctx.db.delete(find(ctx, Department, department_id))
    ctx.db.flush()
    audit.record(ctx, "department.deleted", target=("department", department_id))


def _flush(ctx: Ctx) -> None:
    try:
        with ctx.db.begin_nested():
            ctx.db.flush()
    except IntegrityError as error:
        raise ApiError("conflict") from error


# ------------------------------------------------------------------ classes
def _rosters(ctx: Ctx, class_ids: Collection[uuid.UUID]) -> dict[uuid.UUID, list[uuid.UUID]]:
    result: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for row in ctx.db.scalars(within(ctx, ClassMember).where(ClassMember.class_id.in_(class_ids))):
        result[row.class_id].append(row.learner_id)
    return result


def _class_views(ctx: Ctx, rows: Sequence[ClassGroup]) -> list[schemas.ClassView]:
    titles = academic.subject_titles(ctx)
    names = identity.member_names(ctx, {row.teacher_id for row in rows if row.teacher_id})
    units = dict(
        ctx.db.execute(select(Department.id, Department.name).where(Department.tenant_id == ctx.tenant_id)).all()
    )
    rosters = _rosters(ctx, [row.id for row in rows])
    waiting = dict(
        ctx.db.execute(
            select(Assignment.class_id, func.count())
            .where(Assignment.tenant_id == ctx.tenant_id, Assignment.status == "published", Assignment.due_at > ctx.now)
            .group_by(Assignment.class_id)
        ).all()
    )
    return [
        schemas.ClassView(
            id=row.id,
            name=row.name,
            term=row.term,
            subject_id=row.subject_id,
            subject_title=titles[row.subject_id],
            department_id=row.department_id,
            department_name=units.get(row.department_id) if row.department_id else None,
            teacher_id=row.teacher_id,
            teacher_name=names.get(row.teacher_id) if row.teacher_id else None,
            member_count=len(rosters.get(row.id, [])),
            open_assignments=waiting.get(row.id, 0),
        )
        for row in rows
    ]


def classes(ctx: Ctx) -> list[schemas.ClassView]:
    return _class_views(ctx, ctx.db.scalars(within(ctx, ClassGroup).order_by(ClassGroup.name)).all())


def save_class(ctx: Ctx, new: schemas.ClassSave, class_id: uuid.UUID | None = None) -> schemas.ClassView:
    row = find(ctx, ClassGroup, class_id) if class_id else None
    _teacher(ctx, new.teacher_id)
    if new.subject_id not in academic.subject_titles(ctx):
        raise refusal("subject_id", "unknown_subject")
    if new.department_id:
        find(ctx, Department, new.department_id)
    if row is None:
        row = ClassGroup(tenant_id=ctx.tenant_id, id=uuid.uuid4())
        ctx.db.add(row)
    elif row.teacher_id != new.teacher_id and new.teacher_id:
        for slot in ctx.db.scalars(within(ctx, ScheduleSlot).where(ScheduleSlot.class_id == row.id)):
            _no_clash(ctx, slot, teacher_id=new.teacher_id)
    for name, value in new.model_dump().items():
        setattr(row, name, value)
    _flush(ctx)
    audit.record(ctx, "class.saved", target=("class", row.id), teacher_id=str(new.teacher_id or ""))
    return _class_views(ctx, [row])[0]


def delete_class(ctx: Ctx, class_id: uuid.UUID) -> None:
    ctx.db.delete(find(ctx, ClassGroup, class_id))
    ctx.db.flush()
    audit.record(ctx, "class.deleted", target=("class", class_id))


def set_members(ctx: Ctx, class_id: uuid.UUID, wanted: schemas.ClassMembers) -> schemas.ClassDetail:
    row = find(ctx, ClassGroup, class_id)
    new, now = set(wanted.learner_ids), set(_rosters(ctx, [class_id]).get(class_id, []))
    joining = new - now
    if identity.members_with_role(ctx, joining, "student") != joining:
        raise refusal("learner_ids", "unknown_learner")
    for member in ctx.db.scalars(
        within(ctx, ClassMember).where(ClassMember.class_id == class_id, ClassMember.learner_id.in_(now - new))
    ):
        ctx.db.delete(member)
    ctx.db.add_all(
        ClassMember(tenant_id=ctx.tenant_id, id=uuid.uuid4(), class_id=class_id, learner_id=who) for who in joining
    )
    ctx.db.flush()
    audit.record(ctx, "class.members", target=("class", row.id), added=len(joining), removed=len(now - new))
    return class_detail(ctx, class_id)


def _attention(seen: learning.LearnerActivity, weak: int, late: int) -> list[str]:
    """Facts a teacher can act on, not a grade for the person."""
    flags = []
    if seen.attempts == 0:
        flags.append("inactive")
    if weak >= 2:
        flags.append("weak_concepts")
    if seen.attempts >= 8 and seen.correct / seen.attempts < 0.5:
        flags.append("low_accuracy")
    if late:
        flags.append("late_work")
    return flags


def _learner_rows(
    ctx: Ctx, learner_ids: Collection[uuid.UUID], concept_ids: Collection[uuid.UUID], late: Counter[uuid.UUID]
) -> list[schemas.LearnerRowView]:
    names = identity.member_names(ctx, set(learner_ids))
    active = learning.activity(ctx, learner_ids, ctx.now - WINDOW)
    known = learning.class_mastery(ctx, learner_ids)
    rows = []
    for who in sorted(names, key=lambda item: names[item]):
        seen = active[who]
        states = Counter(state for concept, (state, _) in known.get(who, {}).items() if concept in concept_ids)
        rows.append(
            schemas.LearnerRowView(
                learner_id=who,
                name=names[who],
                mastered=states["mastered"],
                weak=states["weak"],
                total=len(concept_ids),
                attempts=seen.attempts,
                accuracy=round(seen.correct / seen.attempts, 3) if seen.attempts else None,
                minutes=seen.minutes,
                last_active_at=seen.last_active_at,
                needs_attention=cast(Any, _attention(seen, states["weak"], late[who])),
            )
        )
    return rows


def class_detail(ctx: Ctx, class_id: uuid.UUID) -> schemas.ClassDetail:
    row = find(ctx, ClassGroup, class_id)
    learners = _rosters(ctx, [class_id]).get(class_id, [])
    concepts = academic.concepts(ctx, subject_id=row.subject_id)
    ids = {item.id for item in concepts}
    known = learning.class_mastery(ctx, learners)
    late: Counter[uuid.UUID] = Counter()
    for assignment in ctx.db.scalars(
        within(ctx, Assignment).where(
            Assignment.class_id == class_id, Assignment.status == "published", Assignment.due_at < ctx.now
        )
    ):
        for who, (amount, _) in _work(ctx, assignment, learners).items():
            late[who] += amount < _goal(assignment)
    heat = []
    for concept in concepts:
        states = Counter(known.get(who, {}).get(concept.id, ("unseen", 0.0))[0] for who in learners)
        heat.append(
            schemas.ConceptHeat(
                concept_id=concept.id,
                title=concept.title,
                mastered=states["mastered"],
                review=states["review"],
                learning=states["learning"],
                weak=states["weak"],
                unseen=states["unseen"],
            )
        )
    titles = {item.id: item.title for item in concepts}
    shared = [
        schemas.SharedMistake(
            concept_id=concept_id, title=titles[concept_id], kind=cast(MistakeKind, kind), learners=count
        )
        for (concept_id, kind), count in learning.class_mistakes(ctx, learners).most_common()
        if concept_id in titles
    ]
    return schemas.ClassDetail(
        **_class_views(ctx, [row])[0].model_dump(),
        learners=_learner_rows(ctx, learners, ids, late),
        concepts=heat,
        shared_mistakes=shared[:8],
        slots=[item for item in schedule(ctx) if item.class_id == class_id],
    )


# ------------------------------------------------------------------ schedule
def schedule(ctx: Ctx) -> list[schemas.ScheduleSlotView]:
    groups = {row.id: row for row in ctx.db.scalars(within(ctx, ClassGroup))}
    titles = academic.subject_titles(ctx)
    names = identity.member_names(ctx, {row.teacher_id for row in groups.values() if row.teacher_id})
    rows = ctx.db.scalars(within(ctx, ScheduleSlot).order_by(ScheduleSlot.weekday, ScheduleSlot.start_minute))
    return [
        schemas.ScheduleSlotView(
            id=row.id,
            class_id=row.class_id,
            class_name=group.name,
            subject_title=titles[group.subject_id],
            teacher_name=names.get(group.teacher_id) if group.teacher_id else None,
            weekday=row.weekday,
            start_minute=row.start_minute,
            end_minute=row.end_minute,
            room=row.room,
        )
        for row in rows
        if (group := groups.get(row.class_id))
    ]


def _no_clash(ctx: Ctx, slot: ScheduleSlot, teacher_id: uuid.UUID | None) -> None:
    """A room, a teacher or a learner cannot be in two lessons at once."""
    same_time = (
        within(ctx, ScheduleSlot)
        .where(
            ScheduleSlot.weekday == slot.weekday,
            ScheduleSlot.start_minute < slot.end_minute,
            ScheduleSlot.end_minute > slot.start_minute,
            ScheduleSlot.id != slot.id,
        )
        .execution_options(autoflush=False)
    )
    others = ctx.db.scalars(same_time).all()
    if not others:
        return
    groups = {row.id: row for row in ctx.db.scalars(within(ctx, ClassGroup))}
    rosters = _rosters(ctx, [slot.class_id, *(item.class_id for item in others)])
    mine = set(rosters.get(slot.class_id, []))
    for other in others:
        taken = {
            "room": other.room.casefold() == slot.room.casefold(),
            "teacher": teacher_id is not None and groups[other.class_id].teacher_id == teacher_id,
            "learners": other.class_id == slot.class_id or bool(mine & set(rosters.get(other.class_id, []))),
        }
        if clash := [name for name, value in taken.items() if value]:
            details = [Issue(field=name, code="taken") for name in clash]
            raise ApiError("schedule_conflict", details=[*details, Issue(field="class_id", code=str(other.class_id))])


def save_slot(ctx: Ctx, new: schemas.ScheduleSlotSave, slot_id: uuid.UUID | None = None) -> schemas.Schedule:
    group = find(ctx, ClassGroup, new.class_id)
    row = find(ctx, ScheduleSlot, slot_id) if slot_id else ScheduleSlot(tenant_id=ctx.tenant_id, id=uuid.uuid4())
    with ctx.db.no_autoflush:
        for name, value in new.model_dump().items():
            setattr(row, name, value)
        _no_clash(ctx, row, group.teacher_id)
        if slot_id is None:
            ctx.db.add(row)
    ctx.db.flush()
    audit.record(ctx, "schedule.saved", target=("schedule_slot", row.id))
    return schemas.Schedule(items=schedule(ctx))


def delete_slot(ctx: Ctx, slot_id: uuid.UUID) -> None:
    ctx.db.delete(find(ctx, ScheduleSlot, slot_id))
    ctx.db.flush()
    audit.record(ctx, "schedule.deleted", target=("schedule_slot", slot_id))


# ------------------------------------------------------------------ assignments
def _goal(row: Assignment) -> int:
    return 1 if row.kind == "exam" else row.target


def _work(ctx: Ctx, row: Assignment, learners: Iterable[uuid.UUID]) -> dict[uuid.UUID, tuple[int, float | None]]:
    """Progress is counted from evidence recorded after the assignment was given. Nobody ticks a box."""
    who = list(learners)
    if row.published_at is None:
        return dict.fromkeys(who, (0, None))
    if row.kind == "exam" and row.exam_id:
        taken = assessment.attempts_of_exam(ctx, row.exam_id, row.published_at)
        return {
            learner: ((1, taken[learner][1]) if learner in taken and taken[learner][0] != "in_progress" else (0, None))
            for learner in who
        }
    if row.kind == "lab" and row.lab_id:
        finished = simulation.finished_scenarios(ctx, who, row.lab_id, row.published_at)
        return {learner: (min(row.target, finished.get(learner, 0)), None) for learner in who}
    correct = learning.correct_by_learner(ctx, who, cast(uuid.UUID, row.concept_id), row.published_at)
    return {learner: (min(row.target, correct.get(learner, 0)), None) for learner in who}


def _assignment_view(
    row: Assignment,
    group: str,
    titles: dict[uuid.UUID, Any],
    work: dict[uuid.UUID, tuple[int, float | None]],
) -> schemas.AssignmentView:
    return schemas.AssignmentView(
        id=row.id,
        class_id=row.class_id,
        class_name=group,
        title=row.title,
        instructions=row.instructions,
        kind=cast(schemas.AssignmentKind, row.kind),
        concept_id=row.concept_id,
        concept_title=titles.get(row.concept_id) if row.concept_id else None,
        exam_id=row.exam_id,
        lab_id=cast(Any, row.lab_id),
        target=row.target,
        due_at=row.due_at,
        status=cast(Any, row.status),
        done_count=sum(amount >= _goal(row) for amount, _ in work.values()),
        learner_count=len(work),
    )


def assignments(ctx: Ctx, class_id: uuid.UUID | None = None) -> schemas.Assignments:
    query = within(ctx, Assignment).order_by(Assignment.due_at.desc()).limit(100)
    if class_id:
        query = query.where(Assignment.class_id == class_id)
    rows = ctx.db.scalars(query).all()
    groups = {row.id: row.name for row in ctx.db.scalars(within(ctx, ClassGroup))}
    rosters = _rosters(ctx, {row.class_id for row in rows})
    titles = {i.id: i.title for i in academic.concepts(ctx, ids={row.concept_id for row in rows if row.concept_id})}
    return schemas.Assignments(
        items=[
            _assignment_view(row, groups[row.class_id], titles, _work(ctx, row, rosters.get(row.class_id, [])))
            for row in rows
        ]
    )


def assignment_detail(ctx: Ctx, assignment_id: uuid.UUID) -> schemas.AssignmentDetail:
    row = find(ctx, Assignment, assignment_id)
    learners = _rosters(ctx, [row.class_id]).get(row.class_id, [])
    work = _work(ctx, row, learners)
    names = identity.member_names(ctx, set(learners))
    titles = {i.id: i.title for i in academic.concepts(ctx, ids={row.concept_id})} if row.concept_id else {}
    view = _assignment_view(row, find(ctx, ClassGroup, row.class_id).name, titles, work)
    return schemas.AssignmentDetail(
        **view.model_dump(),
        work=[
            schemas.LearnerWork(
                learner_id=who,
                name=names[who],
                progress=work[who][0],
                done=work[who][0] >= _goal(row),
                late=work[who][0] < _goal(row) and row.due_at < ctx.now,
                percent=work[who][1],
            )
            for who in sorted(names, key=lambda item: names[item])
        ],
    )


def _check_subject(ctx: Ctx, new: schemas.AssignmentSave, group: ClassGroup) -> None:
    if new.concept_id and academic.concept(ctx, new.concept_id).subject_id != group.subject_id:
        raise refusal("concept_id", "other_subject")
    if new.exam_id and assessment.exam_subject(ctx, new.exam_id) != group.subject_id:
        raise refusal("exam_id", "other_subject")
    if new.lab_id and new.target > len(simulation.CATALOG[new.lab_id]):
        raise refusal("target", "too_many")
    if new.due_at <= ctx.now:
        raise refusal("due_at", "in_the_past")


def _publish(ctx: Ctx, row: Assignment) -> None:
    row.status, row.published_at = "published", ctx.now
    if row.exam_id:
        assessment.publish_exam(ctx, row.exam_id)


def save_assignment(
    ctx: Ctx, new: schemas.AssignmentSave, assignment_id: uuid.UUID | None = None
) -> schemas.AssignmentDetail:
    group = find(ctx, ClassGroup, new.class_id)
    if not ctx.is_admin and group.teacher_id != ctx.member_id:
        raise ApiError("forbidden")
    _check_subject(ctx, new, group)
    row = find(ctx, Assignment, assignment_id) if assignment_id else None
    if row is not None and row.status != "draft":
        # Once learners can see it, only the wording and a later deadline may change.
        fixed = ("class_id", "kind", "concept_id", "exam_id", "lab_id", "target")
        if any(getattr(row, name) != getattr(new, name) for name in fixed) or new.due_at < row.due_at:
            raise ApiError("conflict")
    if row is None:
        row = Assignment(tenant_id=ctx.tenant_id, id=uuid.uuid4(), status="draft")
        ctx.db.add(row)
    for name, value in new.model_dump(exclude={"publish"}).items():
        setattr(row, name, value)
    row.author_id = ctx.member_id
    if new.publish and row.status == "draft":
        _publish(ctx, row)
    ctx.db.flush()
    audit.record(ctx, "assignment.saved", target=("assignment", row.id), status=row.status)
    return assignment_detail(ctx, row.id)


def set_assignment_status(ctx: Ctx, assignment_id: uuid.UUID, status: str) -> schemas.AssignmentDetail:
    row = find(ctx, Assignment, assignment_id)
    if (row.status, status) not in {("draft", "published"), ("published", "closed"), ("closed", "published")}:
        raise ApiError("conflict")
    if row.status == "draft":
        _publish(ctx, row)
    row.status, row.author_id = status, ctx.member_id
    ctx.db.flush()
    audit.record(ctx, "assignment.status", target=("assignment", row.id), status=status)
    return assignment_detail(ctx, row.id)


def delete_assignment(ctx: Ctx, assignment_id: uuid.UUID) -> None:
    row = find(ctx, Assignment, assignment_id)
    if row.status != "draft":
        raise ApiError("conflict")
    ctx.db.delete(row)
    ctx.db.flush()


# ------------------------------------------------------------------ the learner's side
def my_studies(ctx: Ctx) -> schemas.MyStudies:
    groups = {row.id: row for row in ctx.db.scalars(within(ctx, ClassGroup).order_by(ClassGroup.name))}
    titles = academic.subject_titles(ctx)
    names = identity.member_names(ctx, {row.teacher_id for row in groups.values() if row.teacher_id})
    given = ctx.db.scalars(
        within(ctx, Assignment).where(Assignment.status == "published").order_by(Assignment.due_at)
    ).all()
    items = []
    for row in given:
        progress, _ = _work(ctx, row, [ctx.member_id])[ctx.member_id]
        done = progress >= _goal(row)
        if done and row.due_at < ctx.now - WINDOW:
            continue
        group = groups[row.class_id]
        items.append(
            schemas.MyAssignment(
                id=row.id,
                class_name=group.name,
                subject_id=group.subject_id,
                subject_title=titles[group.subject_id],
                title=row.title,
                instructions=row.instructions,
                kind=cast(schemas.AssignmentKind, row.kind),
                concept_id=row.concept_id,
                exam_id=row.exam_id,
                lab_id=cast(Any, row.lab_id),
                target=_goal(row),
                progress=progress,
                done=done,
                late=not done and row.due_at < ctx.now,
                due_at=row.due_at,
            )
        )
    return schemas.MyStudies(
        classes=[
            schemas.MyClass(
                id=row.id,
                name=row.name,
                term=row.term,
                subject_id=row.subject_id,
                subject_title=titles[row.subject_id],
                teacher_name=names.get(row.teacher_id) if row.teacher_id else None,
            )
            for row in groups.values()
        ],
        assignments=items,
        schedule=schedule(ctx),
    )


# ------------------------------------------------------------------ reports
def learner_report(ctx: Ctx, learner_id: uuid.UUID) -> schemas.LearnerReport:
    if not identity.members_with_role(ctx, {learner_id}, "student"):
        raise ApiError("not_found")
    mine = ctx.db.scalars(within(ctx, ClassMember).where(ClassMember.learner_id == learner_id)).all()
    groups = {row.id: row for row in ctx.db.scalars(within(ctx, ClassGroup))}
    reach = {groups[row.class_id].subject_id for row in mine if row.class_id in groups}
    # A teacher sees the subject they teach this learner. Administrators see every subject.
    concepts = [item for item in academic.concepts(ctx) if ctx.is_admin or item.subject_id in reach]
    known = learning.mastery(ctx, learner_id)
    subjects = {item.subject_id for item in concepts}
    attempts = [item for item in assessment.attempts(ctx, learner_id) if item.subject_id in subjects]
    row = _learner_rows(ctx, [learner_id], {item.id for item in concepts}, Counter())
    if not row:
        raise ApiError("not_found")
    audit.record(ctx, "learner.report_viewed", target=("membership", learner_id))
    return schemas.LearnerReport(
        learner_id=learner_id,
        name=row[0].name,
        classes=[groups[item.class_id].name for item in mine if item.class_id in groups],
        activity=row[0],
        concepts=[
            schemas.ConceptState(
                concept_id=item.id,
                subject_id=item.subject_id,
                title=item.title,
                state=known[item.id].state if item.id in known else "unseen",
                score=known[item.id].score if item.id in known else 0,
            )
            for item in concepts
        ],
        exams=[
            schemas.ExamLine(attempt_id=item.id, title=item.title, started_at=item.started_at, percent=item.percent)
            for item in attempts
            if item.status != "in_progress"
        ],
        achievements=len(planner.achievements(ctx, learner_id).items),
        due_reviews=sum(item.days_overdue >= 0 for item in memory.items(ctx, learner_id)),
    )


def institution_report(ctx: Ctx) -> schemas.InstitutionReport:
    people = identity.head_count(ctx)
    learners = identity.active_members(ctx, "student")
    groups = ctx.db.scalars(within(ctx, ClassGroup)).all()
    rosters = _rosters(ctx, [row.id for row in groups])
    seen = learning.activity(ctx, learners, ctx.now - WINDOW)
    units: dict[uuid.UUID | None, list[ClassGroup]] = defaultdict(list)
    for row in groups:
        units[row.department_id].append(row)

    def accuracy(ids: Iterable[uuid.UUID]) -> float | None:
        rows = [seen[who] for who in ids if who in seen]
        total = sum(row.attempts for row in rows)
        return round(sum(row.correct for row in rows) / total, 3) if total else None

    lines = []
    for unit in departments(ctx).items:
        inside = {who for row in units.get(unit.id, []) for who in rosters.get(row.id, [])}
        lines.append(
            schemas.DepartmentLine(
                name=unit.name,
                classes=len(units.get(unit.id, [])),
                learners=len(inside),
                accuracy=accuracy(inside),
                minutes=sum(seen[who].minutes for who in inside if who in seen),
            )
        )
    return schemas.InstitutionReport(
        generated_at=ctx.now,
        synthetic=identity.tenant(ctx).synthetic,
        people=[
            schemas.RoleCount(role=role, active=active, suspended=suspended)
            for role, (active, suspended) in people.items()
        ],
        classes=len(groups),
        classes_without_teacher=sum(row.teacher_id is None for row in groups),
        learners_without_class=len(learners - {who for roster in rosters.values() for who in roster}),
        active_learners=sum(row.attempts > 0 for row in seen.values()),
        accuracy=accuracy(learners),
        minutes=sum(row.minutes for row in seen.values()),
        waiting_reviews=len(assessment.review_queue(ctx)),
        departments=lines,
        days=_days(ctx, learners),
    )


def _days(ctx: Ctx, learners: Collection[uuid.UUID]) -> list[schemas.DayLine]:
    zone = ZoneInfo(identity.preferences(ctx).time_zone)
    today = identity.local_today(ctx)
    answers: Counter[date] = Counter()
    who: dict[date, set[uuid.UUID]] = defaultdict(set)
    for learner_id, at in learning.answer_times(ctx, learners, ctx.now - WINDOW):
        day = at.astimezone(zone).date()
        answers[day] += 1
        who[day].add(learner_id)
    days = [today - timedelta(days=offset) for offset in range(13, -1, -1)]
    return [schemas.DayLine(on=day, learners=len(who[day]), answers=answers[day]) for day in days]
