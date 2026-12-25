from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from ascend_api.core.http import DTO
from ascend_api.core.shared import Title
from ascend_api.modules.identity.schemas import RoleName
from ascend_api.modules.learning.diagnosis import MistakeKind
from ascend_api.modules.learning.mastery import State
from ascend_api.modules.simulation.schemas import LabId

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
AssignmentKind = Literal["concept", "exam", "lab"]


class DepartmentView(DTO):
    id: uuid.UUID
    name: str
    head_id: uuid.UUID | None
    head_name: str | None
    class_count: int


class Departments(DTO):
    items: list[DepartmentView]


class DepartmentSave(DTO):
    name: Name
    head_id: uuid.UUID | None = None


class ScheduleSlotView(DTO):
    id: uuid.UUID
    class_id: uuid.UUID
    class_name: str
    subject_title: Title
    teacher_name: str | None
    weekday: int = Field(ge=0, le=6, description="0 is Monday, as in ISO calendars.")
    start_minute: int
    end_minute: int
    room: str


class Schedule(DTO):
    items: list[ScheduleSlotView]


class ScheduleSlotSave(DTO):
    class_id: uuid.UUID
    weekday: int = Field(ge=0, le=6)
    start_minute: int = Field(ge=0, le=1435)
    end_minute: int = Field(ge=5, le=1440)
    room: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]

    @model_validator(mode="after")
    def forward(self) -> Self:
        if self.end_minute <= self.start_minute:
            raise ValueError("a lesson ends after it starts")
        return self


class ClassView(DTO):
    id: uuid.UUID
    name: str
    term: str
    subject_id: uuid.UUID
    subject_title: Title
    department_id: uuid.UUID | None
    department_name: str | None
    teacher_id: uuid.UUID | None
    teacher_name: str | None
    member_count: int
    open_assignments: int


class Classes(DTO):
    items: list[ClassView]


class ClassSave(DTO):
    name: Name
    term: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    subject_id: uuid.UUID
    department_id: uuid.UUID | None = None
    teacher_id: uuid.UUID | None = None


class ClassMembers(DTO):
    learner_ids: list[uuid.UUID] = Field(max_length=300)


class LearnerRowView(DTO):
    learner_id: uuid.UUID
    name: str
    mastered: int
    weak: int
    total: int
    attempts: int = Field(description="Graded answers in the last 14 days.")
    accuracy: float | None
    minutes: int
    last_active_at: datetime | None
    needs_attention: list[Literal["inactive", "weak_concepts", "low_accuracy", "late_work"]]


class ConceptHeat(DTO):
    concept_id: uuid.UUID
    title: Title
    mastered: int
    review: int
    learning: int
    weak: int
    unseen: int


class SharedMistake(DTO):
    concept_id: uuid.UUID
    title: Title
    kind: MistakeKind
    learners: int


class ClassDetail(ClassView):
    learners: list[LearnerRowView]
    concepts: list[ConceptHeat]
    shared_mistakes: list[SharedMistake]
    slots: list[ScheduleSlotView]


class AssignmentView(DTO):
    id: uuid.UUID
    class_id: uuid.UUID
    class_name: str
    title: str
    instructions: str
    kind: AssignmentKind
    concept_id: uuid.UUID | None
    concept_title: Title | None
    exam_id: uuid.UUID | None
    lab_id: LabId | None
    target: int
    due_at: datetime
    status: Literal["draft", "published", "closed"]
    done_count: int
    learner_count: int


class Assignments(DTO):
    items: list[AssignmentView]


class LearnerWork(DTO):
    learner_id: uuid.UUID
    name: str
    progress: int
    done: bool
    late: bool
    percent: float | None


class AssignmentDetail(AssignmentView):
    work: list[LearnerWork]


class AssignmentSave(DTO):
    class_id: uuid.UUID
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    instructions: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""
    kind: AssignmentKind
    concept_id: uuid.UUID | None = None
    exam_id: uuid.UUID | None = None
    lab_id: LabId | None = None
    target: int = Field(default=3, ge=1, le=50, description="Correct answers, or finished lab scenarios.")
    due_at: datetime
    publish: bool = False

    @model_validator(mode="after")
    def one_subject(self) -> Self:
        chosen = {"concept": self.concept_id, "exam": self.exam_id, "lab": self.lab_id}
        if chosen.pop(self.kind) is None or any(value is not None for value in chosen.values()):
            raise ValueError("choose exactly the thing this kind of assignment points to")
        if self.due_at.tzinfo is None:
            raise ValueError("due_at needs a time zone")
        return self


class AssignmentStatus(DTO):
    status: Literal["published", "closed"]


class MyAssignment(DTO):
    id: uuid.UUID
    class_name: str
    subject_id: uuid.UUID
    subject_title: Title
    title: str
    instructions: str
    kind: AssignmentKind
    concept_id: uuid.UUID | None
    exam_id: uuid.UUID | None
    lab_id: LabId | None
    target: int
    progress: int
    done: bool
    late: bool
    due_at: datetime


class MyClass(DTO):
    id: uuid.UUID
    name: str
    term: str
    subject_id: uuid.UUID
    subject_title: Title
    teacher_name: str | None


class MyStudies(DTO):
    classes: list[MyClass]
    assignments: list[MyAssignment]
    schedule: list[ScheduleSlotView]


class ConceptState(DTO):
    concept_id: uuid.UUID
    subject_id: uuid.UUID
    title: Title
    state: State
    score: float


class LearnerReport(DTO):
    """What a teacher may see about a learner of theirs: results and activity, never private notes or answers."""

    learner_id: uuid.UUID
    name: str
    classes: list[str]
    activity: LearnerRowView
    concepts: list[ConceptState]
    exams: list[ExamLine]
    achievements: int
    due_reviews: int


class ExamLine(DTO):
    attempt_id: uuid.UUID
    title: str
    started_at: datetime
    percent: float | None


class RoleCount(DTO):
    role: RoleName
    active: int
    suspended: int


class DepartmentLine(DTO):
    name: str
    classes: int
    learners: int
    accuracy: float | None
    minutes: int


class DayLine(DTO):
    on: date
    learners: int
    answers: int


class InstitutionReport(DTO):
    generated_at: datetime
    synthetic: bool
    people: list[RoleCount]
    classes: int
    classes_without_teacher: int
    learners_without_class: int
    active_learners: int = Field(description="Learners with at least one graded answer in the last 14 days.")
    accuracy: float | None
    minutes: int
    waiting_reviews: int
    departments: list[DepartmentLine]
    days: list[DayLine]


LearnerReport.model_rebuild()
