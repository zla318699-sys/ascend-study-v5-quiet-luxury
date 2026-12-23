from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from ascend_api.core.reasons import ReasonCode
from ascend_api.modules.learning.diagnosis import REMEDIES, Symptoms, suspects
from ascend_api.modules.learning.machine import CLOSED_BOOK, MODES, STEPS, Facts, NotAllowed, after, progress
from ascend_api.modules.learning.mastery import Evidence, assess, remaining_for_mastery
from hypothesis import given
from hypothesis import strategies as st

START = datetime(2026, 12, 1, 9, tzinfo=UTC)


def shown(*days_and_results: tuple[int, str]) -> list[Evidence]:
    scores = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0, "needs_review": 0.0}
    return [
        Evidence(
            result, scores[result], 3, "session", START + timedelta(days=day), date(2026, 12, 1) + timedelta(days=day)
        )  # type: ignore[arg-type]
        for day, result in days_and_results
    ]


# ------------------------------------------------------------------ mastery
def test_one_lucky_answer_is_not_mastery() -> None:
    result = assess(shown((0, "correct")))
    assert result.state == "learning" and result.score < 0.8
    assert remaining_for_mastery(result) == {"correct": 2, "days": 1}


def test_three_correct_answers_in_one_sitting_are_not_mastery() -> None:
    result = assess(shown((0, "correct"), (0, "correct"), (0, "correct")))
    assert result.state == "learning" and remaining_for_mastery(result) == {"days": 1}


def test_mastery_needs_three_correct_answers_on_two_days() -> None:
    result = assess(shown((0, "correct"), (0, "correct"), (1, "correct")))
    assert result.state == "mastered" and remaining_for_mastery(result) == {}


def test_an_open_repeated_mistake_blocks_mastery() -> None:
    assert assess(shown((0, "correct"), (0, "correct"), (1, "correct")), blocked=True).state != "mastered"


def test_a_fresh_error_moves_a_mastered_concept_to_review_then_weak() -> None:
    history = shown((0, "correct"), (0, "correct"), (1, "correct"), (5, "incorrect"))
    assert assess(history, was_mastered=True).state == "review"
    assert assess([*history, *shown((6, "incorrect"))], was_mastered=True).state == "weak"


def test_answers_waiting_for_a_person_change_nothing() -> None:
    assert assess(shown((0, "needs_review"))).state == "unseen"
    base = shown((0, "correct"), (1, "correct"))
    assert assess([*base, *shown((2, "needs_review"))]) == assess(base)


@given(st.lists(st.sampled_from(["correct", "partial", "incorrect"]), max_size=40))
def test_score_is_bounded_and_moves_with_the_evidence(results: list[str]) -> None:
    history = shown(*[(index, item) for index, item in enumerate(results)])
    base = assess(history).score if history else 0.3
    assert 0 <= base <= 1
    assert assess([*history, *shown((50, "correct"))]).score >= base - 1e-3
    assert assess([*history, *shown((50, "incorrect"))]).score <= base + 1e-3


# ------------------------------------------------------------------ mistake DNA
@pytest.mark.parametrize(
    ("symptoms", "kind", "reason"),
    [
        (Symptoms("incorrect", "mcq", tags=("confusion:hub-switch",)), "confusion", ReasonCode.KNOWN_CONFUSION),
        (Symptoms("incorrect", "mcq", tags=("misconception:x",)), "misunderstanding", ReasonCode.KNOWN_MISCONCEPTION),
        (
            Symptoms("incorrect", "short", correct_before=2, days_since_correct=20),
            "forgetting",
            ReasonCode.WAS_CORRECT_BEFORE,
        ),
        (Symptoms("incorrect", "sql", recall_accuracy=0.9), "application", ReasonCode.KNOWS_BUT_CANNOT_APPLY),
        (Symptoms("incorrect", "mcq", weak_prerequisites=("العنونة",)), "prerequisite", ReasonCode.WEAK_PREREQUISITE),
        (Symptoms("incorrect", "mcq", wrong_before=3), "recurrence", ReasonCode.WRONG_AGAIN),
        (Symptoms("incorrect", "mcq", wording_flagged=True), "phrasing", ReasonCode.WORDING_FLAGGED),
        (Symptoms("incorrect", "mcq", confidence=3), "misunderstanding", ReasonCode.SURE_BUT_WRONG),
        (Symptoms("incorrect", "mcq", response_ms=2000), "interpretation", ReasonCode.VERY_FAST),
        (Symptoms("incorrect", "mcq"), "misunderstanding", ReasonCode.FIRST_ERROR),
    ],
)
def test_each_pattern_leads_to_its_own_suspect(symptoms: Symptoms, kind: str, reason: ReasonCode) -> None:
    top = suspects(symptoms)[0]
    assert top.kind == kind and reason in {item.code for item in top.reasons}


def test_forgetting_is_not_suspected_for_a_same_day_slip() -> None:
    kinds = {item.kind for item in suspects(Symptoms("incorrect", "mcq", correct_before=1, days_since_correct=0))}
    assert "forgetting" not in kinds


@given(
    st.builds(
        Symptoms,
        result=st.sampled_from(["incorrect", "partial"]),
        question_kind=st.sampled_from(["mcq", "short", "sql", "simulation"]),
        tags=st.lists(
            st.sampled_from(["confusion:a-b", "misconception:c", "gave_up", "interpretation"]), max_size=3
        ).map(tuple),
        confidence=st.none() | st.integers(1, 3),
        response_ms=st.none() | st.integers(0, 600_000),
        correct_before=st.integers(0, 9),
        days_since_correct=st.none() | st.integers(0, 400),
        wrong_before=st.integers(0, 9),
        recall_accuracy=st.none() | st.floats(0, 1),
    )
)
def test_a_diagnosis_always_exists_is_ranked_and_explained(symptoms: Symptoms) -> None:
    found = suspects(symptoms)
    assert 1 <= len(found) <= 3
    assert [item.weight for item in found] == sorted((item.weight for item in found), reverse=True)
    assert all(item.reasons and 0 < item.weight <= 0.95 and REMEDIES[item.kind] for item in found)


# ------------------------------------------------------------------ session machine
def test_the_full_path_visits_the_twelve_steps_in_order() -> None:
    facts = Facts(has_model=True, has_links=True, loops_used=0, loops_allowed=1, questions_left=0, last_correct=False)
    path, step = ["goal"], "goal"
    while step != "done":
        step = "analysis" if step == "answer" else after(step, facts)  # type: ignore[arg-type]
        path.append(step)
        if step == "reteach":
            facts = Facts(True, True, loops_used=1, loops_allowed=1, questions_left=0, last_correct=True)
    assert [item for item in path if item in STEPS][:9] == list(STEPS[:9])
    assert path[-5:] == ["connect", "map", "schedule", "done"][-5:] or path[-4:] == [
        "connect",
        "map",
        "schedule",
        "done",
    ]
    assert set(STEPS) <= set(path)


def test_nothing_but_a_graded_attempt_leaves_the_answer_step() -> None:
    facts = Facts(True, True, 0, 2, 3, True)
    for step in ("answer", "done"):
        with pytest.raises(NotAllowed):
            after(step, facts)  # type: ignore[arg-type]
    with pytest.raises(NotAllowed):
        after("recall", facts, reread=True)


def test_the_book_is_closed_while_recalling() -> None:
    assert {"recall", "answer"} == CLOSED_BOOK


@given(
    st.sampled_from(sorted(MODES)),
    st.booleans(),
    st.booleans(),
    st.integers(0, 4),
    st.lists(st.booleans(), min_size=40, max_size=40),
)
def test_every_session_ends(mode: str, model: bool, links: bool, questions: int, answers: list[bool]) -> None:
    rules = MODES[mode]  # type: ignore[index]
    step, loops, asked, moves = "goal", 0, 0, 0
    correct = True
    while step != "done":
        moves += 1
        assert moves < 60, "the session must not loop forever"
        if step == "answer":
            correct, asked, step = answers[asked], asked + 1, "analysis"
            continue
        if step == "reteach":
            loops += 1
        left = max(0, min(questions, rules.questions) - asked)
        step = after(step, Facts(model, links, loops, rules.reteach_loops, left, correct))  # type: ignore[arg-type]
    assert asked >= 1 and loops <= rules.reteach_loops


def test_progress_grows_along_the_path() -> None:
    values = [progress(step) for step in STEPS]
    assert values == sorted(values) and values[0] == 0 and progress("done") == 1
