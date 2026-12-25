"""Two synthetic institutions with invented people and four weeks of simulated study.

The people do not exist and their addresses use the reserved .test domain. Their history is produced by the same
services a real learner uses, so the demo cannot show a number the product could not have computed.
"""

from __future__ import annotations

import random
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, cast

from pydantic import SecretStr
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from ascend_api.core.context import AppState, Role, Signed, enter
from ascend_api.core.db import transaction
from ascend_api.core.events import EventBus
from ascend_api.core.security import hash_password
from ascend_api.modules.assessment import schemas as s
from ascend_api.modules.assessment import service as assessment
from ascend_api.modules.identity import service as identity
from ascend_api.modules.identity.models import Membership, Tenant, User
from ascend_api.modules.identity.schemas import Login, UserSettings
from ascend_api.modules.learning import service as learning
from ascend_api.modules.learning.schemas import MistakeConfirmation
from ascend_api.modules.materials import schemas as materials_schemas
from ascend_api.modules.materials import service as materials
from ascend_api.modules.memory import schemas as memory_schemas
from ascend_api.modules.memory import service as memory
from ascend_api.modules.planner import service as planner
from ascend_api.modules.planner.schemas import Availability, AvailabilitySpan
from ascend_api.modules.simulation import service as simulation
from ascend_api.modules.simulation.schemas import LabId, RunEvent, RunEvents, RunStart
from ascend_api.modules.studio import schemas as studio_schemas
from ascend_api.modules.studio import service as studio

from .curriculum import Curriculum, write_curriculum
from .learner import Actor, Learner, SeedClock

DOMAIN = "demo.ascend.test"
DAYS = 28
SLUGS = ("diyaa-demo", "nile-demo")


@dataclass(frozen=True)
class Figure:
    """An invented person. skill and rest shape how the simulation studies on their behalf."""

    handle: str
    name: str
    role: Role
    skill: float = 0
    rest: float = 0.25
    subjects: tuple[str, ...] = ()
    weak: tuple[str, ...] = ()
    days: tuple[int, int] = (0, DAYS)


DIYAA = (
    Figure("owner", "صاحب المعهد (تجريبي)", "owner"),
    Figure("admin", "إدارة المعهد (تجريبي)", "institution_admin"),
    Figure("teacher", "م. هالة سمير", "teacher"),
    Figure("teacher2", "م. كريم نبيل", "teacher"),
    Figure(
        "student",
        "سلمى عادل",
        "student",
        0.63,
        0.2,
        ("switching", "databases", "processors", "visual-basic", "technical-reports"),
        ("sw-stp", "db-join", "vb-loops"),
    ),
    Figure("student2", "يوسف حمدي", "student", 0.92, 0.2, ("switching", "databases")),
    Figure("student3", "مريم فتحي", "student", 0.62, 0.35, ("switching", "visual-basic"), ("sw-trunk",)),
    Figure("student4", "عمر طارق", "student", 0.42, 0.45, ("switching",), ("sw-mac-table", "sw-vlan", "sw-stp")),
    Figure("student5", "نور سامي", "student", 0.66, 0.3, ("switching", "visual-basic"), (), (0, 9)),
    Figure("student6", "آدم شريف", "student", 0.58, 0.4, ("databases", "visual-basic"), ("db-join", "vb-loops")),
    Figure("student7", "ليلى محسن", "student", 0.83, 0.25, ("databases", "technical-reports")),
    Figure("new", "طالب جديد (تجريبي)", "student"),
)
NILE = (
    Figure("admin-nile", "إدارة أكاديمية النيل (تجريبي)", "institution_admin"),
    Figure("student-nile", "حازم رأفت", "student", 0.7, 0.3, ("windows-systems",)),
)


def address(handle: str) -> str:
    return f"{handle}@{DOMAIN}"


def remove(db: Session) -> int:
    """Delete only what this module creates: its two synthetic tenants and its .test accounts."""
    gone = db.scalars(select(Tenant).where(Tenant.slug.in_(SLUGS), Tenant.synthetic.is_(True))).all()
    for tenant in gone:
        db.delete(tenant)
    db.flush()
    db.execute(delete(User).where(User.identifier.like(f"%@{DOMAIN}")))
    return len(gone)


@dataclass
class Demo:
    operator: Engine  # the migrator role, used only to create tenants, people and content
    state: AppState  # the application role, used for everything a person does
    clock: SeedClock
    password: str
    rng: random.Random

    # ---------------------------------------------------------------- people
    def _institution(self, name: str, slug: str, people: Sequence[Figure]) -> tuple[uuid.UUID, Curriculum]:
        tenant_id, secret = uuid.uuid4(), hash_password(self.password)
        with Session(self.operator) as db, db.begin():
            db.add(Tenant(id=tenant_id, name=name, slug=slug, synthetic=True, created_at=self.clock.now))
            db.flush()
            for person in people:
                user = User(
                    id=uuid.uuid4(), identifier=address(person.handle), display_name=person.name, password_hash=secret
                )
                db.add(user)
                db.flush()
                self._join(db, tenant_id, user, person.role)
            made = write_curriculum(db, tenant_id, self.clock.now)
        return tenant_id, made

    def _join(self, db: Session, tenant_id: uuid.UUID, user: User, role: Role) -> None:
        db.add(
            Membership(tenant_id=tenant_id, id=uuid.uuid4(), user_id=user.id, display_name=user.display_name, role=role)
        )
        db.flush()

    def _token(self, handle: str, tenant_id: uuid.UUID) -> str:
        login = Login(identifier=address(handle), password=SecretStr(self.password))
        token = identity.sign_in(self.state, login, f"demo-{handle}")
        with transaction(self.state.sessions) as db:
            who = enter(db, self.state, token)
            assert who is not None
            signed = Signed(db, self.clock.now, self.state, token, who)
            if who.tenant_id == tenant_id:
                return token
            wanted = next(
                m.membership_id for m in identity.session_view(signed).memberships if m.tenant_id == tenant_id
            )
            return identity.select_membership(signed, wanted)

    def _learner(self, person: Figure, tenant_id: uuid.UUID, made: Curriculum) -> Learner:
        return Learner(
            self.state,
            self._token(person.handle, tenant_id),
            clock=self.clock,
            keys=made.keys,
            skill=person.skill,
            rng=random.Random(f"ascend-{person.handle}"),
            weak=frozenset(made.concepts[code] for code in person.weak),
        )

    # ---------------------------------------------------------------- a month of study
    def _live(self, person: Figure, tenant_id: uuid.UUID, made: Curriculum, start: datetime) -> Learner:
        self.clock.now = start + timedelta(days=person.days[0], hours=-2)
        learner = self._learner(person, tenant_id, made)
        with learner.ctx() as ctx:
            planner.replace_availability(ctx, Availability(spans=_week()))
        subjects = {made.subjects[code] for code in person.subjects}
        for day in range(*person.days):
            self.clock.now = start + timedelta(days=day, minutes=learner.rng.randint(0, 90))
            learner.token = self._refresh(learner, person, tenant_id, day)
            with learner.ctx() as ctx:
                planner.missions(ctx)
            if day % 7 == 0:
                learner.plan_ahead()
            if learner.rng.random() < person.rest:
                continue
            learner.review()
            for chance in (0.85, 0.35):
                if learner.rng.random() < chance and (concept := learner.next_concept(subjects)):
                    learner.study(concept, learner.rng.choice(["focus", "focus", "explore", "challenge"]))
                    self.clock.advance(minutes=learner.rng.randint(5, 20))
        return learner

    def _refresh(self, learner: Learner, person: Figure, tenant_id: uuid.UUID, day: int) -> str:
        """Sessions end after seven idle days or thirty days in all, for invented people too."""
        return self._token(person.handle, tenant_id) if day and day % 6 == 0 else learner.token

    def _lab(self, learner: Actor, lab: LabId, scenario: str, correct: Sequence[bool]) -> None:
        with learner.ctx() as ctx:
            run = simulation.start(ctx, RunStart(lab_id=lab, scenario_id=scenario))
        events: list[RunEvent] = []
        for ok in correct:
            self.clock.advance(seconds=25)
            for kind, payload in (("prediction", {"correct": ok}), ("step", {})):
                events.append(RunEvent(sequence=len(events), kind=cast(Literal["step"], kind), payload=payload))
        with learner.ctx() as ctx:
            simulation.append(ctx, run.id, RunEvents(events=events))
        with learner.ctx() as ctx:
            simulation.complete(ctx, run.id)

    # ---------------------------------------------------------------- the institution
    def _staff(self, tenant_id: uuid.UUID, made: Curriculum, start: datetime) -> dict[str, uuid.UUID]:
        """Departments, classes and the weekly schedule, entered by the synthetic administrator."""
        self.clock.now = start - timedelta(days=1)
        admin = Actor(self.state, self._token("admin", tenant_id))
        with admin.ctx() as ctx:
            members = {row.display_name: row.membership_id for row in identity.list_members(ctx, None, None, 50).items}
        by_handle = {person.handle: members[person.name] for person in DIYAA}
        with admin.ctx() as ctx:
            studio.save_department(ctx, studio_schemas.DepartmentSave(name="قسم الشبكات", head_id=by_handle["teacher"]))
            studio.save_department(
                ctx, studio_schemas.DepartmentSave(name="قسم البرمجة", head_id=by_handle["teacher2"])
            )
            departments = {row.name: row.id for row in studio.departments(ctx).items}
        plan = (
            ("تانية شبكات أ", "switching", "قسم الشبكات", "teacher", [0, 2], 540, "معمل 1"),
            ("قواعد بيانات ب", "databases", "قسم البرمجة", "teacher2", [1, 3], 600, "معمل 2"),
            ("برمجة مرئية ج", "visual-basic", "قسم البرمجة", "teacher2", [6], 660, "معمل 3"),
        )
        classes = {}
        for name, subject, department, teacher, weekdays, begin, room in plan:
            learners = [by_handle[p.handle] for p in DIYAA if subject in p.subjects or p.handle == "new"]
            with admin.ctx() as ctx:
                group = studio.save_class(
                    ctx,
                    studio_schemas.ClassSave(
                        name=name,
                        term="الترم الأول",
                        subject_id=made.subjects[subject],
                        department_id=departments[department],
                        teacher_id=by_handle[teacher],
                    ),
                )
                studio.set_members(ctx, group.id, studio_schemas.ClassMembers(learner_ids=learners))
                for weekday in weekdays:
                    studio.save_slot(
                        ctx,
                        studio_schemas.ScheduleSlotSave(
                            class_id=group.id, weekday=weekday, start_minute=begin, end_minute=begin + 90, room=room
                        ),
                    )
            classes[subject] = group.id
        return classes

    def _assign(
        self, tenant_id: uuid.UUID, made: Curriculum, classes: dict[str, uuid.UUID], start: datetime
    ) -> uuid.UUID:
        """Returns the class exam, so the synthetic learners can sit it."""
        end = start + timedelta(days=DAYS)
        self.clock.now = start + timedelta(days=10)
        teacher = Actor(self.state, self._token("teacher", tenant_id))
        with teacher.ctx() as ctx:
            exam = assessment.create_exam(
                ctx,
                s.ExamDraft(
                    subject_id=made.subjects["switching"],
                    title="اختبار الشبكات القصير",
                    minutes=20,
                    kind="class",
                    question_ids=[
                        made.questions[code]
                        for code in ("sw-frame-q1", "sw-mac-table-q3", "sw-broadcast-q1", "sw-vlan-q3", "sw-vlan-q1")
                    ],
                    publish=False,
                ),
            )
            studio.save_assignment(
                ctx,
                studio_schemas.AssignmentSave(
                    class_id=classes["switching"],
                    title="اختبار قصير على أول أربع مفاهيم",
                    instructions="محاولة واحدة. الأسئلة المقالية بصححها بنفسي.",
                    kind="exam",
                    exam_id=exam.id,
                    due_at=start + timedelta(days=20),
                    publish=True,
                ),
            )
        self.clock.now = end - timedelta(days=4)
        teacher = Actor(self.state, self._token("teacher", tenant_id))
        with teacher.ctx() as ctx:
            for title, note, kind, target, due, thing in (
                (
                    "تدريب على STP",
                    "حل تلات أسئلة صح. ابدأ بالمعمل لو المفهوم جديد عليك.",
                    "concept",
                    3,
                    2,
                    {"concept_id": made.concepts["sw-stp"]},
                ),
                (
                    "معمل الشبكات",
                    "كمّل سيناريوهين، واكتب توقعك قبل كل خطوة.",
                    "lab",
                    2,
                    5,
                    {"lab_id": "network"},
                ),
            ):
                studio.save_assignment(
                    ctx,
                    studio_schemas.AssignmentSave.model_validate(
                        {
                            "class_id": classes["switching"],
                            "title": title,
                            "instructions": note,
                            "kind": kind,
                            "target": target,
                            "due_at": end + timedelta(days=due),
                            "publish": True,
                            **thing,
                        }
                    ),
                )
        return exam.id

    # ---------------------------------------------------------------- the main learner's private corner
    def _personal(self, learner: Learner, made: Curriculum) -> None:
        switching = made.subjects["switching"]
        with learner.ctx() as ctx:
            guide = next(d for d in materials.library(ctx, switching, "study_guide").items)
            quote = "اتعلم من المرسِل، ووصّل بالمستقبِل"
            page = 5 if quote in materials.page(ctx, guide.id, 5).body else 4
            text = materials.page(ctx, guide.id, page).body
            at = max(0, text.find(quote))
            materials.add_highlight(
                ctx,
                guide.id,
                materials_schemas.HighlightCreate(
                    page_number=page,
                    start_offset=at,
                    end_offset=at + len(quote),
                    tone="key",
                    comment="دي القاعدة كلها",
                ),
            )
            materials.add_note(
                ctx,
                materials_schemas.NoteCreate(
                    body="بلخبط بين نطاق البث ونطاق التصادم. البث: مين هيسمع. التصادم: مين هيتعطل.",
                    subject_id=switching,
                    concept_id=made.concepts["sw-broadcast"],
                ),
            )
        with learner.ctx() as ctx:
            root = memory.add_node(ctx, memory_schemas.MindmapNodeCreate(subject_id=switching, label="السويتش"))
            for label, code in (("بيتعلم", "sw-mac-table"), ("بيقسّم", "sw-vlan"), ("بيحمي", "sw-stp")):
                memory.add_node(
                    ctx,
                    memory_schemas.MindmapNodeCreate(
                        subject_id=switching, parent_id=root.id, concept_id=made.concepts[code], label=label
                    ),
                )
            memory.put_locus(
                ctx,
                memory_schemas.LocusPut(
                    place="desk",
                    position=0,
                    concept_id=made.concepts["sw-mac-table"],
                    image="دفتر على المكتب فيه أسماء، وكل اسم جنبه رقم درج",
                ),
            )
        with learner.ctx() as ctx:
            waiting = [item for item in learning.mistakes(ctx).items if item.status == "suspected"]
            if waiting:
                learning.confirm_mistake(ctx, waiting[0].id, MistakeConfirmation(kind=waiting[0].suspects[0].kind))
            today = identity.local_today(ctx)
            assessment.replace_exam_dates(
                ctx,
                s.ExamDates(
                    items=[
                        s.ExamDateView(subject_id=switching, exam_on=today + timedelta(days=12), priority=3),
                        s.ExamDateView(subject_id=made.subjects["databases"], exam_on=today + timedelta(days=19)),
                    ]
                ),
            )

    def run(self, now: datetime) -> None:
        evening = now.replace(hour=15, minute=0, second=0, microsecond=0)
        start = evening - timedelta(days=DAYS)
        self.clock.now = start - timedelta(days=2)
        diyaa, made = self._institution("معهد الضياء (تجريبي)", SLUGS[0], DIYAA)
        nile, other = self._institution("أكاديمية النيل (تجريبية)", SLUGS[1], NILE)
        with Session(self.operator) as db, db.begin():  # one teacher works in both places
            teacher = db.scalars(select(User).where(User.identifier == address("teacher"))).one()
            self._join(db, nile, teacher, "teacher")
        classes = self._staff(diyaa, made, start)
        exam_id = self._assign(diyaa, made, classes, start)
        for person in DIYAA:
            if not person.subjects:
                continue
            learner = self._live(person, diyaa, made, start)
            if "switching" in person.subjects and person.days[1] == DAYS:
                self.clock.now = start + timedelta(days=18, hours=3)
                learner.token = self._token(person.handle, diyaa)
                learner.sit_exam(exam_id)
            if person.handle == "student":
                self.clock.now = start + timedelta(days=DAYS - 5, hours=3)
                learner.token = self._token(person.handle, diyaa)
                learner.sit_exam(made.exams["switching", "historical", 2024])
                self._lab(learner, "network", "mac-learning", (True, False, True))
                self._lab(learner, "network", "vlan", (True, True))
                self.clock.now = evening - timedelta(hours=20)
                learner.token = self._token(person.handle, diyaa)
                self._personal(learner, made)
                learner.plan_ahead()
        for person in NILE:
            if person.subjects:
                self._live(person, nile, other, start)


def _week() -> list[AvailabilitySpan]:
    """0 is Monday. Friday is short on purpose: rest is part of the plan."""
    spans = []
    for weekday in range(7):
        begin, end = (17 * 60, 18 * 60) if weekday == 4 else (17 * 60, 20 * 60)
        spans.append(AvailabilitySpan(weekday=weekday, start_minute=begin, end_minute=end, kind="study", energy="high"))
        spans.append(AvailabilitySpan(weekday=weekday, start_minute=0, end_minute=7 * 60, kind="sleep"))
        if weekday not in (4, 5):
            spans.append(AvailabilitySpan(weekday=weekday, start_minute=9 * 60, end_minute=15 * 60, kind="work"))
    return spans


def seed(operator: Engine, state: AppState, bus: EventBus, password: str, now: datetime) -> None:
    clock = SeedClock(now)
    moved = AppState(state.settings, state.engine, state.sessions, bus, clock)
    Demo(operator, moved, clock, password, random.Random("ascend")).run(now)
    # The history was lived on a shifted clock. End those sessions so nobody inherits a signed-in device.
    with Session(operator) as db, db.begin():
        from ascend_api.modules.identity.models import AuthSession, RateLimit

        users = select(User.id).where(User.identifier.like(f"%@{DOMAIN}"))
        db.execute(delete(AuthSession).where(AuthSession.user_id.in_(users)))
        db.execute(delete(RateLimit))


__all__ = ["DOMAIN", "UserSettings", "address", "remove", "seed"]
