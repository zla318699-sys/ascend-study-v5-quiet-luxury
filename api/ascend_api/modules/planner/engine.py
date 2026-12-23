"""Planning as a pure function: the same inputs always give the same plan, and every slot says why it is there.

Limits come first. Sleep and work are never touched, the daily cap is never exceeded, a break follows each block
and one lighter day follows six. Missed work moves forward without penalty and without cramming.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal

from ascend_api.core.reasons import Reason, ReasonCode, why

Energy = Literal["low", "medium", "high"]
Kind = Literal["learn", "review", "practice", "exam", "lab", "break"]
STEP = 5
LEVEL: dict[Energy, int] = {"low": 0, "medium": 1, "high": 2}
DEMAND: dict[Kind, int] = {"learn": 2, "exam": 2, "practice": 1, "lab": 1, "review": 0, "break": 0}


@dataclass(frozen=True, slots=True)
class Span:
    weekday: int
    start: int
    end: int
    kind: Literal["study", "work", "sleep"]
    energy: Energy = "medium"


@dataclass(frozen=True, slots=True)
class Need:
    kind: Kind
    subject: str
    minutes: int
    weight: float
    concept: str | None = None
    not_before: date | None = None
    deadline: date | None = None
    reasons: tuple[Reason, ...] = ()


@dataclass(frozen=True, slots=True)
class Limits:
    daily_minutes: int = 120
    session_minutes: int = 30
    break_minutes: int = 10


@dataclass(frozen=True, slots=True)
class Fixed:
    """Something already on the plan that must stay: done, or pinned by the learner."""

    day: date
    start: int
    minutes: int
    kind: Kind = "learn"


@dataclass(frozen=True, slots=True)
class Slot:
    day: date
    start: int
    minutes: int
    kind: Kind
    subject: str | None
    concept: str | None
    reasons: tuple[Reason, ...]


def free_spans(weekday: int, spans: Sequence[Span]) -> list[Span]:
    """Study windows with work and sleep cut out of them."""
    blocked = sorted((s.start, s.end) for s in spans if s.weekday == weekday and s.kind != "study")
    result: list[Span] = []
    for span in sorted((s for s in spans if s.weekday == weekday and s.kind == "study"), key=lambda s: s.start):
        cursor = max(span.start, result[-1].end if result else 0)
        for start, end in blocked:
            if end <= cursor or start >= span.end:
                continue
            if start > cursor:
                result.append(replace(span, start=cursor, end=start))
            cursor = max(cursor, end)
        if cursor < span.end:
            result.append(replace(span, start=cursor, end=span.end))
    return result


def plan(
    start: date, days: int, spans: Sequence[Span], needs: Sequence[Need], limits: Limits, fixed: Sequence[Fixed] = ()
) -> list[Slot]:
    waiting, slots = list(needs), []
    active_days = 0
    for offset in range(days):
        day = start + timedelta(days=offset)
        light = active_days >= 6
        today = _plan_day(day, spans, waiting, limits, [f for f in fixed if f.day == day], light)
        for slot, need in today:
            slots.append(slot)
            if need is not None:
                waiting.remove(need)
        active_days = active_days + 1 if any(slot.kind != "break" for slot, _ in today) and not light else 0
    return slots


def _plan_day(
    day: date, spans: Sequence[Span], waiting: list[Need], limits: Limits, fixed: list[Fixed], light: bool
) -> list[tuple[Slot, Need | None]]:
    budget = limits.daily_minutes // (2 if light else 1) - sum(f.minutes for f in fixed if f.kind != "break")
    taken = [Span(day.weekday(), f.start, f.start + f.minutes, "work") for f in fixed]
    windows = free_spans(day.weekday(), [*spans, *taken])
    chosen: list[tuple[Slot, Need | None]] = []
    used: list[Need] = []
    previous: str | None = None
    for window in windows:
        cursor, since_break = window.start, 0
        while budget >= STEP * 2 and cursor + STEP * 2 <= window.end:
            room = min(window.end - cursor, budget)
            candidates = [n for n in waiting if n not in used and _fits(n, day, room, limits, light)]
            if not candidates:
                break
            need = max(candidates, key=lambda n: _value(n, day, window.energy, previous))
            minutes = min(need.minutes, limits.session_minutes, room) // STEP * STEP
            if since_break and since_break + minutes > limits.session_minutes:
                pause = limits.break_minutes
                if cursor + pause + STEP * 2 > window.end:
                    break
                chosen.append(
                    (Slot(day, cursor, pause, "break", None, None, (why(ReasonCode.REST_AFTER_FOCUS),)), None)
                )
                cursor, since_break = cursor + pause, 0
                continue
            reasons = [*need.reasons]
            if DEMAND[need.kind] == 2 and window.energy == "high":
                reasons.append(why(ReasonCode.HIGH_ENERGY))
            if DEMAND[need.kind] == 0 and window.energy == "low":
                reasons.append(why(ReasonCode.LIGHT_SLOT))
            if previous and previous != need.subject:
                reasons.append(why(ReasonCode.INTERLEAVED))
            if light:
                reasons.append(why(ReasonCode.LIGHT_DAY))
            chosen.append((Slot(day, cursor, minutes, need.kind, need.subject, need.concept, tuple(reasons)), need))
            used.append(need)
            cursor, since_break, budget = cursor + minutes, since_break + minutes, budget - minutes
            previous = need.subject
    while chosen and chosen[-1][0].kind == "break":
        chosen.pop()
    return chosen


def _fits(need: Need, day: date, room: int, limits: Limits, light: bool) -> bool:
    if need.not_before and day < need.not_before:
        return False
    if need.deadline and day > need.deadline:
        return False
    if light and DEMAND[need.kind] == 2 and not need.deadline:
        return False
    return room >= min(need.minutes, limits.session_minutes, 15)


def _value(need: Need, day: date, energy: Energy, previous: str | None) -> tuple[float, str, str]:
    value = need.weight
    if need.deadline:
        value *= 1 + 4 / max(1, (need.deadline - day).days + 1)
    if need.kind == "review" and need.not_before:
        value *= 1 + min(1.0, (day - need.not_before).days / 7)
    value *= 1 - 0.18 * abs(DEMAND[need.kind] - LEVEL[energy])
    if previous == need.subject:
        value *= 0.55
    return value, need.subject, need.concept or ""


def overload(needs: Sequence[Need], slots: Sequence[Slot]) -> int:
    """Minutes that did not fit. The planner reports them; it never hides them or borrows from sleep."""
    placed = {(s.kind, s.subject, s.concept) for s in slots}
    return sum(n.minutes for n in needs if n.deadline and (n.kind, n.subject, n.concept) not in placed)
