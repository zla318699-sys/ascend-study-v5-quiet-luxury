"""Spaced retrieval on the 1/4/7/14/30/60 schedule, adapted by evidence.

The learner's schedule stays in charge: a good review moves one step along it. Evidence can only shorten an
interval, repeat a step or stretch the next one slightly, and every change is returned as a reason. Each due date
is counted from the day of the review that produced it, in the learner's own time zone.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from ascend_api.core.events import Result
from ascend_api.core.reasons import Reason, ReasonCode, why

Rating = Literal["again", "hard", "good", "easy"]
BASE_INTERVALS = (1, 4, 7, 14, 30, 60)


@dataclass(frozen=True, slots=True)
class Card:
    step: int
    interval_days: int
    due_on: date
    lapses: int = 0


@dataclass(frozen=True, slots=True)
class Review:
    result: Result
    today: date
    confidence: int | None = None
    response_ms: int | None = None
    expected_ms: int = 60_000
    difficulty: int = 3
    repeated_mistakes: int = 0
    exam_on: date | None = None


@dataclass(frozen=True, slots=True)
class Scheduled:
    rating: Rating
    step: int
    interval_days: int
    due_on: date
    lapses: int
    reasons: tuple[Reason, ...]


def rate(review: Review) -> Rating:
    if review.result == "incorrect":
        return "again"
    pace = review.response_ms / review.expected_ms if review.response_ms is not None and review.expected_ms else None
    # An answer that waits for a person is neither a success nor a failure: the same step is repeated.
    if review.result in {"partial", "needs_review"} or review.confidence == 1 or (pace is not None and pace > 2):
        return "hard"
    if review.confidence == 3 and pace is not None and pace <= 0.75:
        return "easy"
    return "good"


def first(today: date, intervals: tuple[int, ...] = BASE_INTERVALS, exam_on: date | None = None) -> Scheduled:
    """Right after learning: the first review is one interval away, normally tomorrow."""
    days, reasons = _cap(intervals[0], today, exam_on)
    return Scheduled(
        "good", 0, days, today + timedelta(days=days), 0, (why(ReasonCode.FIRST_REVIEW, days=days), *reasons)
    )


def schedule(card: Card, review: Review, intervals: tuple[int, ...] = BASE_INTERVALS) -> Scheduled:
    last = len(intervals) - 1
    current = min(max(card.step, 0), last)
    rating, reasons = rate(review), []
    lapses = card.lapses

    if rating == "again":
        step, lapses = 0, card.lapses + 1
        reasons.append(why(ReasonCode.FORGOTTEN))
    elif rating == "hard":
        step = current
        reasons.append(why(ReasonCode.SLOW_OR_UNSURE))
    else:
        step = min(current + 1, last)
    days = float(intervals[step])
    if rating == "good":
        reasons.append(why(ReasonCode.BASE_SCHEDULE, days=intervals[step]))
    if rating == "easy":
        days *= 1.2
        reasons.append(why(ReasonCode.FAST_AND_SURE))
    if review.repeated_mistakes >= 2 and rating != "again":
        days *= 0.6
        reasons.append(why(ReasonCode.REPEATED_ERROR, times=review.repeated_mistakes))
    if review.difficulty >= 5 and rating != "again":
        days *= 0.85
        reasons.append(why(ReasonCode.HARD_CONCEPT))
    late = (review.today - card.due_on).days
    if late > 0 and rating in {"good", "easy"}:
        reasons.append(why(ReasonCode.LATE_REVIEW, days=late))
    capped, extra = _cap(max(1, round(days)), review.today, review.exam_on)
    return Scheduled(rating, step, capped, review.today + timedelta(days=capped), lapses, tuple(reasons) + tuple(extra))


def _cap(days: int, today: date, exam_on: date | None) -> tuple[int, list[Reason]]:
    """Never schedule the last review after the exam: keep at least one pass, two days before it."""
    if exam_on is None or exam_on <= today:
        return days, []
    latest = max(1, (exam_on - today).days - 2)
    return (latest, [why(ReasonCode.EXAM_CAP, date=exam_on.isoformat())]) if days > latest else (days, [])


def interleave[T](items: list[tuple[object, T]]) -> list[T]:
    """Order by group so that neighbours differ whenever that is possible. Keeps priority order inside a group."""
    groups: dict[object, list[T]] = {}
    for group, item in items:
        groups.setdefault(group, []).append(item)
    ordered: list[T] = []
    previous: object = None
    while groups:
        choices = sorted(groups, key=lambda g: (g == previous, -len(groups[g])))
        previous = choices[0]
        ordered.append(groups[previous].pop(0))
        if not groups[previous]:
            del groups[previous]
    return ordered
