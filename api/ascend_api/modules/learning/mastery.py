"""Mastery from server-graded evidence only.

The score is a recency-weighted average pulled towards a cautious prior, so one lucky answer never looks like
knowledge. "mastered" additionally needs three correct answers on two different days: that is what the product
calls verified mastery, and the only thing that lights a cell in the Living World.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from ascend_api.core.events import Origin, Result

State = Literal["unseen", "learning", "weak", "review", "mastered"]
PRIOR, PRIOR_WEIGHT, DECAY, WINDOW = 0.3, 1.0, 0.8, 30
MASTERED_SCORE, MASTERED_CORRECT, MASTERED_DAYS = 0.8, 3, 2
ORIGIN_WEIGHT: dict[Origin, float] = {"exam": 1.2, "review": 1.1, "session": 1.0, "practice": 1.0, "lab": 0.6}


@dataclass(frozen=True, slots=True)
class Evidence:
    result: Result
    score: float
    difficulty: int
    origin: Origin
    at: datetime
    day: date


@dataclass(frozen=True, slots=True)
class Mastery:
    state: State
    score: float
    attempts: int
    correct: int
    distinct_days: int
    last_result: Result | None
    last_attempt_at: datetime | None


UNSEEN = Mastery("unseen", 0, 0, 0, 0, None, None)


def assess(evidence: Sequence[Evidence], *, was_mastered: bool = False, blocked: bool = False) -> Mastery:
    """evidence is oldest first. blocked: an unresolved repeated mistake keeps a concept from being mastered."""
    graded = [item for item in evidence if item.result != "needs_review"]
    if not graded:
        return UNSEEN
    total, weight = PRIOR * PRIOR_WEIGHT, PRIOR_WEIGHT
    for age, item in enumerate(reversed(graded[-WINDOW:])):
        w = DECAY**age * ORIGIN_WEIGHT[item.origin] * (0.8 + 0.08 * item.difficulty)
        total, weight = total + w * item.score, weight + w
    score = round(total / weight, 3)
    correct = [item for item in graded if item.result == "correct"]
    days, last = len({item.day for item in correct}), graded[-1]
    verified = (
        score >= MASTERED_SCORE
        and len(correct) >= MASTERED_CORRECT
        and days >= MASTERED_DAYS
        and last.result == "correct"
        and not blocked
    )
    recent = graded[-2:]
    state: State = "learning"
    if verified:
        state = "mastered"
    elif len(graded) >= 2 and (all(i.result != "correct" for i in recent) or score < 0.45):
        state = "weak"
    elif was_mastered:
        state = "review"
    return Mastery(state, score, len(graded), len(correct), days, last.result, last.at)


def remaining_for_mastery(mastery: Mastery) -> dict[str, int]:
    """What is still missing, in the learner's terms. Empty when mastery is verified."""
    if mastery.state == "mastered":
        return {}
    missing = {
        "correct": max(0, MASTERED_CORRECT - mastery.correct),
        "days": max(0, MASTERED_DAYS - mastery.distinct_days),
    }
    return {name: value for name, value in missing.items() if value} or {"correct": 1}
