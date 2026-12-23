"""Every "why" the product shows is a code plus numbers from the learner's own data. The client translates it."""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from .http import DTO


class ReasonCode(StrEnum):
    # memory
    DUE_TODAY = "due_today"
    OVERDUE = "overdue"
    BASE_SCHEDULE = "base_schedule"
    FAST_AND_SURE = "fast_and_sure"
    SLOW_OR_UNSURE = "slow_or_unsure"
    FORGOTTEN = "forgotten"
    REPEATED_ERROR = "repeated_error"
    HARD_CONCEPT = "hard_concept"
    EXAM_CAP = "exam_cap"
    LATE_REVIEW = "late_review"
    FIRST_REVIEW = "first_review"
    # diagnosis
    WAS_CORRECT_BEFORE = "was_correct_before"
    SURE_BUT_WRONG = "sure_but_wrong"
    KNOWN_CONFUSION = "known_confusion"
    KNOWN_MISCONCEPTION = "known_misconception"
    KNOWS_BUT_CANNOT_APPLY = "knows_but_cannot_apply"
    APPLIED_QUESTION = "applied_question"
    WORDING_FLAGGED = "wording_flagged"
    VERY_SLOW = "very_slow"
    VERY_FAST = "very_fast"
    WRONG_AGAIN = "wrong_again"
    WEAK_PREREQUISITE = "weak_prerequisite"
    HALF_RIGHT = "half_right"
    GAVE_UP = "gave_up"
    FIRST_ERROR = "first_error"
    # planning and recommendations
    PREREQUISITES_READY = "prerequisites_ready"
    HIGH_YIELD = "high_yield"
    EXAM_SOON = "exam_soon"
    WEAK_CONCEPT = "weak_concept"
    HIGH_ENERGY = "high_energy"
    LIGHT_SLOT = "light_slot"
    INTERLEAVED = "interleaved"
    REST_AFTER_FOCUS = "rest_after_focus"
    LIGHT_DAY = "light_day"
    MOVED_FORWARD = "moved_forward"
    NEVER_STARTED = "never_started"
    UNCONFIRMED_DIAGNOSIS = "unconfirmed_diagnosis"
    OVERCONFIDENT = "overconfident"
    UNDERCONFIDENT = "underconfident"
    LAB_AVAILABLE = "lab_available"
    COVERAGE = "coverage"
    READINESS_RANGE = "readiness_range"
    FEW_DATA = "few_data"
    ACCURACY_CHANGE = "accuracy_change"
    MISSED_ITEMS = "missed_items"
    OVERLOAD = "overload"
    NO_EXAM_DATES = "no_exam_dates"
    DOMINANT_MISTAKE = "dominant_mistake"
    VERIFIED_DAYS = "verified_days"
    ONE_STEP_FROM_MASTERY = "one_step_from_mastery"
    ASSIGNED_BY_TEACHER = "assigned_by_teacher"
    EXAM_RUNNING = "exam_running"
    SESSION_OPEN = "session_open"


class Reason(DTO):
    code: ReasonCode
    params: dict[str, str | int | float] = Field(default_factory=dict)


def why(code: ReasonCode, **params: str | int | float) -> Reason:
    return Reason(code=code, params=params)
