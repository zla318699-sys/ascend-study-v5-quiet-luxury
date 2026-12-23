from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from ascend_api.core.reasons import ReasonCode, why
from ascend_api.core.shared import Title
from ascend_api.modules.academic.schemas import ConceptBrief
from ascend_api.modules.cortex import engines
from ascend_api.modules.learning.schemas import MasteryView
from ascend_api.modules.learning.service import AttemptFact

NOW = datetime(2026, 12, 21, 16, 0, tzinfo=UTC)
SUBJECT = uuid.uuid4()


def concept(index: int, importance: int = 3, minutes: int = 20) -> ConceptBrief:
    return ConceptBrief(
        id=uuid.uuid4(),
        code=f"c{index}",
        subject_id=SUBJECT,
        chapter_id=uuid.uuid4(),
        title=Title(ar=f"مفهوم {index}", en=f"Concept {index}"),
        difficulty=2,
        importance=importance,
        minutes=minutes,
        lab_id=None,
        lab_scenario=None,
        synthetic=True,
    )


CONCEPTS = [concept(1, 5), concept(2, 4), concept(3, 3), concept(4, 1, 40)]


def mastered(item: ConceptBrief, score: float, state: str = "review", **extra: object) -> MasteryView:
    base = {"attempts": 8, "correct": 6, "distinct_days": 3, "last_attempt_at": NOW - timedelta(days=2)}
    return MasteryView.model_validate(
        {"concept_id": item.id, "state": state, "score": score, "mastered_at": None, "missing": {}, **base, **extra}
    )


def facts(count: int, *, right: int, confidence: int | None = 2, days_ago: float = 1) -> list[AttemptFact]:
    return [
        AttemptFact(
            concept_id=CONCEPTS[0].id,
            subject_id=SUBJECT,
            question_id=uuid.uuid4(),
            origin="practice",
            result="correct" if index < right else "incorrect",
            score=1.0,
            confidence=confidence,
            response_ms=9000,
            difficulty=2,
            at=NOW - timedelta(days=days_ago, minutes=index),
        )
        for index in range(count)
    ]


EMPTY = engines.Snapshot(
    now=NOW,
    today=date(2026, 12, 21),
    zone=ZoneInfo("Africa/Cairo"),
    concepts=CONCEPTS,
    subjects={SUBJECT: Title(ar="الشبكات", en="Networks")},
    mastery={},
    ready=frozenset({CONCEPTS[0].id}),
    with_questions=frozenset(item.id for item in CONCEPTS),
    with_visual=frozenset(),
    reviews=[],
    mistakes=[],
    attempts=[],
    exams={},
    exam_attempt_at={},
    labs_done=frozenset(),
    has_availability=False,
    planned_ahead=False,
    next_concept=(CONCEPTS[0].id, SUBJECT, (why(ReasonCode.PREREQUISITES_READY),)),
)


def test_a_new_learner_gets_no_invented_numbers() -> None:
    shown, withheld = engines.think(EMPTY, frozenset())
    assert {item.kind for item in shown} <= {"learn_next", "set_availability"}
    assert engines.readiness(EMPTY) == [] and engines.hours(EMPTY) == [] and withheld == []
    assert engines.calibration(EMPTY).verdict == "not_enough" and engines.trend(EMPTY).recent is None


def test_every_recommendation_carries_reasons_and_its_evidence() -> None:
    shot = replace(EMPTY, attempts=facts(30, right=12, confidence=3), has_availability=True)
    shown, _ = engines.think(shot, frozenset())
    assert shown and all(item.reasons for item in shown)
    slow = next(item for item in shown if item.kind == "slow_down")
    assert slow.evidence_count == 30 and slow.reasons[0].params == {"percent": 60}


def test_calibration_waits_for_ten_rated_answers() -> None:
    assert engines.calibration(replace(EMPTY, attempts=facts(9, right=1, confidence=3))).verdict == "not_enough"
    assert engines.calibration(replace(EMPTY, attempts=facts(10, right=4, confidence=3))).verdict == "overconfident"
    assert engines.calibration(replace(EMPTY, attempts=facts(10, right=9, confidence=1))).verdict == "underconfident"
    assert engines.calibration(replace(EMPTY, attempts=facts(10, right=9, confidence=3))).verdict == "balanced"
    assert engines.calibration(replace(EMPTY, attempts=facts(30, right=1, confidence=None))).verdict == "not_enough"


def test_readiness_is_a_range_that_narrows_with_evidence_and_never_promises() -> None:
    known = {CONCEPTS[0].id: mastered(CONCEPTS[0], 0.9), CONCEPTS[1].id: mastered(CONCEPTS[1], 0.8)}
    few = engines.readiness(replace(EMPTY, mastery=known, attempts=facts(4, right=4)))[0]
    many = engines.readiness(replace(EMPTY, mastery=known, attempts=facts(60, right=60)))[0]
    assert few.high - few.low > many.high - many.low
    assert many.high < 100 or many.coverage == 1
    everything = {item.id: mastered(item, 1.0, "mastered") for item in CONCEPTS}
    top = engines.readiness(replace(EMPTY, mastery=everything, attempts=facts(200, right=200)))[0]
    assert top.low < 100, "even a perfect record is an estimate"


def test_the_verifier_explains_what_it_held_back() -> None:
    locked = replace(EMPTY, next_concept=(CONCEPTS[1].id, SUBJECT, (why(ReasonCode.HIGH_YIELD),)))
    shown, withheld = engines.think(locked, frozenset())
    assert not [item for item in shown if item.kind == "learn_next"]
    assert [item.why for item in withheld if item.kind == "learn_next"] == ["prerequisite_missing"]
    shown, withheld = engines.think(EMPTY, frozenset({"learn_next:c1"}))
    assert [item.why for item in withheld] == ["dismissed"]
    assert "learn_next" not in {item.kind for item in shown}


def test_a_change_in_accuracy_needs_answers_on_both_sides() -> None:
    better = facts(12, right=11) + facts(12, right=5, days_ago=18)
    shown, _ = engines.think(replace(EMPTY, attempts=better), frozenset())
    change = next(item for item in shown if item.kind == "accuracy_up")
    assert change.reasons[0].params == {"recent": 92, "previous": 42}
    assert engines.trend(replace(EMPTY, attempts=facts(12, right=11))).previous is None


def test_the_rescue_plan_fits_the_time_and_keeps_teaching_order() -> None:
    plan = engines.rescue(EMPTY, SUBJECT, 45)
    assert plan.minutes <= 45 and [item.concept_id for item in plan.items] == [CONCEPTS[0].id, CONCEPTS[1].id]
    assert {title.en for title in plan.left_out} == {"Concept 3", "Concept 4"}
    assert 0 < plan.covered < 1 and all(item.reasons for item in plan.items)
    longer = engines.rescue(EMPTY, SUBJECT, 300)
    assert longer.covered == 1 and longer.left_out == []
    done = replace(EMPTY, mastery={item.id: mastered(item, 0.95, "mastered") for item in CONCEPTS})
    assert engines.rescue(done, SUBJECT, 120).items == []


def test_hours_are_reported_in_the_learners_own_time() -> None:
    band = engines.hours(replace(EMPTY, attempts=facts(8, right=6)))
    assert [(item.band, item.answered, item.accuracy) for item in band] == [("evening", 8, 0.75)]
    assert engines.hours(replace(EMPTY, attempts=facts(7, right=6))) == []
