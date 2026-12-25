from __future__ import annotations

from datetime import date, timedelta
from itertools import pairwise

import pytest
from ascend_api.core.reasons import ReasonCode
from ascend_api.modules.memory.scheduler import BASE_INTERVALS, Card, Review, first, interleave, rate, schedule
from ascend_api.modules.planner.engine import Fixed, Limits, Need, Span, free_spans, overload, plan
from hypothesis import given, settings
from hypothesis import strategies as st

TODAY = date(2026, 12, 21)
CORRECT = Review("correct", TODAY, confidence=2, response_ms=60_000)


def codes(item: object) -> set[ReasonCode]:
    return {reason.code for reason in item.reasons}  # type: ignore[attr-defined]


# ------------------------------------------------------------------ spaced retrieval
def test_good_reviews_follow_1_4_7_14_30_60() -> None:
    result, day, seen = first(TODAY), TODAY, []
    seen.append(result.interval_days)
    for _ in range(6):
        day = result.due_on
        card = Card(result.step, result.interval_days, result.due_on, result.lapses)
        result = schedule(card, Review("correct", day, confidence=2, response_ms=60_000))
        seen.append(result.interval_days)
    assert seen == [1, 4, 7, 14, 30, 60, 60]


def test_an_error_restarts_the_schedule_and_counts_a_lapse() -> None:
    result = schedule(Card(4, 30, TODAY, lapses=1), Review("incorrect", TODAY))
    assert (result.rating, result.step, result.interval_days, result.lapses) == ("again", 0, 1, 2)
    assert ReasonCode.FORGOTTEN in codes(result)


@pytest.mark.parametrize(
    ("review", "rating"),
    [
        (Review("partial", TODAY), "hard"),
        (Review("correct", TODAY, confidence=1), "hard"),
        (Review("correct", TODAY, confidence=2, response_ms=150_000), "hard"),
        (Review("correct", TODAY, confidence=3, response_ms=20_000), "easy"),
        (Review("correct", TODAY, confidence=3), "good"),
        (Review("needs_review", TODAY), "hard"),
        (Review("incorrect", TODAY, confidence=3), "again"),
    ],
)
def test_rating_uses_result_confidence_and_time(review: Review, rating: str) -> None:
    assert rate(review) == rating


def test_a_late_review_counts_from_the_day_it_happened() -> None:
    result = schedule(Card(1, 4, TODAY - timedelta(days=9)), CORRECT)
    assert result.due_on == TODAY + timedelta(days=7) and ReasonCode.LATE_REVIEW in codes(result)


def test_repeated_mistakes_and_hard_concepts_shorten_the_gap_with_a_reason() -> None:
    result = schedule(Card(2, 7, TODAY), Review("correct", TODAY, confidence=2, repeated_mistakes=2, difficulty=5))
    assert result.interval_days == round(14 * 0.6 * 0.85)
    assert {ReasonCode.REPEATED_ERROR, ReasonCode.HARD_CONCEPT} <= codes(result)


def test_the_last_review_lands_before_the_exam() -> None:
    exam = TODAY + timedelta(days=10)
    result = schedule(Card(3, 14, TODAY), Review("correct", TODAY, confidence=2, exam_on=exam))
    assert result.due_on == exam - timedelta(days=2) and ReasonCode.EXAM_CAP in codes(result)


def test_the_learner_can_replace_the_base_schedule() -> None:
    mine = (2, 5, 12)
    assert first(TODAY, mine).interval_days == 2
    assert schedule(Card(0, 2, TODAY), CORRECT, mine).interval_days == 5
    assert schedule(Card(5, 60, TODAY), CORRECT, mine).interval_days == 12, "an old step fits the shorter schedule"


@given(
    step=st.integers(0, 9),
    late=st.integers(-3, 200),
    result=st.sampled_from(["correct", "partial", "incorrect", "needs_review"]),
    confidence=st.none() | st.integers(1, 3),
    response=st.none() | st.integers(0, 10**6),
    difficulty=st.integers(1, 5),
    repeats=st.integers(0, 6),
    exam=st.none() | st.integers(-5, 120),
    intervals=st.lists(st.integers(1, 180), min_size=2, max_size=8, unique=True).map(lambda v: tuple(sorted(v))),
)
def test_scheduling_invariants(step, late, result, confidence, response, difficulty, repeats, exam, intervals) -> None:  # type: ignore[no-untyped-def]
    exam_on = None if exam is None else TODAY + timedelta(days=exam)
    review = Review(result, TODAY, confidence, response, 60_000, difficulty, repeats, exam_on)
    value = schedule(Card(step, 1, TODAY - timedelta(days=late)), review, intervals)
    assert value.due_on > TODAY and value.due_on == TODAY + timedelta(days=value.interval_days)
    assert 0 <= value.step < len(intervals)
    assert value.interval_days <= round(intervals[-1] * 1.2)
    assert value.reasons, "a learner can always see why"
    if exam_on and exam_on > TODAY + timedelta(days=3):
        assert value.due_on < exam_on
    if result == "incorrect":
        assert value.step == 0 and value.interval_days <= intervals[0]


@given(st.lists(st.sampled_from("abcd"), max_size=30))
def test_interleaving_keeps_everything_and_avoids_neighbours_when_possible(groups: list[str]) -> None:
    items = [(group, (group, index)) for index, group in enumerate(groups)]
    result = interleave(items)
    assert sorted(result) == sorted(item for _, item in items)
    for group in set(groups):
        inside = [index for g, index in result if g == group]
        assert inside == sorted(inside)
    if groups and max(groups.count(g) for g in set(groups)) <= (len(groups) + 1) // 2:
        assert all(a[0] != b[0] for a, b in pairwise(result))


# ------------------------------------------------------------------ planner
WEEK = [
    Span(day, *span)  # type: ignore[arg-type]
    for day in range(7)
    for span in (
        (0, 420, "sleep", "low"),
        (540, 960, "work", "medium"),
        (480, 600, "study", "high"),
        (1080, 1260, "study", "low"),
    )
]


def test_free_time_excludes_work_and_sleep() -> None:
    assert [(s.start, s.end) for s in free_spans(0, WEEK)] == [(480, 540), (1080, 1260)]


def test_new_learning_goes_to_the_high_energy_window() -> None:
    needs = [Need("review", "db", 20, 1.0, "r"), Need("learn", "net", 30, 1.0, "l")]
    slots = {slot.kind: slot for slot in plan(TODAY, 1, WEEK, needs, Limits())}
    assert slots["learn"].start == 480 and ReasonCode.HIGH_ENERGY in codes(slots["learn"])


def test_a_close_exam_outranks_everything_else() -> None:
    needs = [
        Need("learn", "calm", 30, 1.4, "c"),
        Need("learn", "exam", 30, 1.0, "e", deadline=TODAY + timedelta(days=2)),
    ]
    assert plan(TODAY, 1, WEEK, needs, Limits(daily_minutes=30))[0].subject == "exam"


def test_one_lighter_day_follows_six_study_days() -> None:
    needs = [Need("learn", f"s{i % 3}", 30, 1.0, f"c{i}") for i in range(60)]
    needs += [Need("review", f"s{i % 3}", 15, 0.5, f"r{i}") for i in range(60)]
    slots = plan(TODAY, 7, WEEK, needs, Limits(daily_minutes=120))
    seventh = [slot for slot in slots if slot.day == TODAY + timedelta(days=6)]
    assert seventh and {slot.kind for slot in seventh} <= {"review", "break"}
    assert sum(slot.minutes for slot in seventh if slot.kind != "break") <= 60


def test_work_that_does_not_fit_is_reported_not_squeezed_in() -> None:
    needs = [Need("learn", "s", 30, 1.0, str(i), deadline=TODAY) for i in range(10)]
    slots = plan(TODAY, 1, WEEK, needs, Limits(daily_minutes=60))
    assert overload(needs, slots) == 10 * 30 - 60


spans = st.builds(
    lambda day, start, length, kind, energy: Span(day, start, min(1440, start + length), kind, energy),
    st.integers(0, 6),
    st.integers(0, 1380),
    st.integers(30, 600),
    st.sampled_from(["study", "study", "work", "sleep"]),
    st.sampled_from(["low", "medium", "high"]),
)
needs_strategy = st.lists(
    st.builds(
        Need,
        kind=st.sampled_from(["learn", "review", "practice", "lab", "exam"]),
        subject=st.sampled_from(["a", "b", "c"]),
        minutes=st.integers(10, 60),
        weight=st.floats(0.1, 3),
        concept=st.integers(0, 10**6).map(str),
        not_before=st.none() | st.integers(0, 5).map(lambda n: TODAY + timedelta(days=n)),
        deadline=st.none() | st.integers(0, 9).map(lambda n: TODAY + timedelta(days=n)),
    ),
    max_size=25,
    unique_by=lambda need: need.concept,
)


@settings(max_examples=150)
@given(st.lists(spans, max_size=20), needs_strategy, st.integers(20, 240), st.integers(15, 60), st.integers(5, 20))
def test_planning_invariants(schedule_spans, needs, daily, session, pause) -> None:  # type: ignore[no-untyped-def]
    limits = Limits(daily, session, pause)
    fixed = [Fixed(TODAY, 600, 30)]
    slots = plan(TODAY, 7, schedule_spans, needs, limits, fixed)
    assert slots == plan(TODAY, 7, schedule_spans, needs, limits, fixed), "deterministic"
    placed = [slot.concept for slot in slots if slot.kind != "break"]
    assert len(placed) == len(set(placed))
    by_concept = {need.concept: need for need in needs}
    for offset in range(7):
        day = TODAY + timedelta(days=offset)
        today = sorted((slot for slot in slots if slot.day == day), key=lambda slot: slot.start)
        open_minutes = {
            minute
            for span in schedule_spans
            if span.weekday == day.weekday() and span.kind == "study"
            for minute in range(span.start, span.end)
        }
        for span in schedule_spans:
            if span.weekday == day.weekday() and span.kind != "study":
                open_minutes -= set(range(span.start, span.end))
        if offset == 0:
            open_minutes -= set(range(600, 630))
        used: set[int] = set()
        for slot in today:
            minutes = set(range(slot.start, slot.start + slot.minutes))
            assert minutes <= open_minutes, "never inside sleep, work or a fixed item"
            assert not minutes & used, "never overlapping"
            used |= minutes
            if slot.kind != "break":
                need = by_concept[slot.concept]
                assert slot.minutes <= session and slot.reasons is not None
                assert not need.not_before or day >= need.not_before
                assert not need.deadline or day <= need.deadline
        assert sum(slot.minutes for slot in today if slot.kind != "break") <= daily
        assert not today or today[-1].kind != "break"


def test_base_intervals_match_the_contract() -> None:
    assert BASE_INTERVALS == (1, 4, 7, 14, 30, 60)
