from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import Field

from ascend_api.core.http import DTO
from ascend_api.core.reasons import Reason
from ascend_api.core.shared import Title
from ascend_api.modules.cortex.schemas import Recommendation, Target
from ascend_api.modules.identity.schemas import RoleName
from ascend_api.modules.learning.machine import Mode, Step
from ascend_api.modules.learning.schemas import SubjectProgress
from ascend_api.modules.planner.schemas import AchievementView, Missions, PlanItemView
from ascend_api.modules.studio.schemas import ClassView, LearnerRowView, MyAssignment, ScheduleSlotView


class NextAction(DTO):
    """The one thing Home asks for. Everything else on the screen is quieter than this."""

    kind: Literal["running_exam", "continue_session", "review", "assignment", "learn", "plan", "explore"]
    title: Title | None
    target: Target
    exam_attempt_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None
    assignment_id: uuid.UUID | None = None
    minutes: int | None
    reasons: list[Reason]


class OpenSession(DTO):
    id: uuid.UUID
    concept_title: Title
    mode: Mode
    step: Step
    progress: float
    status: Literal["active", "paused"]


class Countdown(DTO):
    subject_id: uuid.UUID
    title: Title
    exam_on: date
    days: int


class DayActivity(DTO):
    on: date
    answers: int
    correct: int


class StudentHome(DTO):
    today: date
    next_action: NextAction
    session: OpenSession | None
    world: list[SubjectProgress]
    due_reviews: int
    missions: Missions
    plan: list[PlanItemView]
    recommendations: list[Recommendation]
    exams: list[Countdown]
    assignments: list[MyAssignment]
    achievements: list[AchievementView]
    achievements_total: int
    week: list[DayActivity]
    week_minutes: int


class AttentionRow(DTO):
    class_id: uuid.UUID
    class_name: str
    learner: LearnerRowView


class StaffHome(DTO):
    classes: list[ClassView]
    today_lessons: list[ScheduleSlotView]
    waiting_reviews: int
    attention: list[AttentionRow]
    due_assignments: list[AssignmentLine]


class AssignmentLine(DTO):
    id: uuid.UUID
    title: str
    class_name: str
    due_at: datetime
    done_count: int
    learner_count: int


class Home(DTO):
    membership_id: uuid.UUID
    display_name: str
    portal: RoleName
    tenant_name: str
    synthetic: bool = Field(description="True in the demonstration workspace, which the client labels everywhere.")
    student: StudentHome | None
    staff: StaffHome | None


StaffHome.model_rebuild()
