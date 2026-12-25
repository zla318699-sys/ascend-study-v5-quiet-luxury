"""CORTEX: ten small rule engines over one immutable snapshot. No model, no network, no randomness.

Each engine proposes; the Verifier has the last word and drops advice without enough evidence behind it.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from ascend_api.core.reasons import Reason, ReasonCode, why
from ascend_api.core.shared import Title
from ascend_api.modules.academic.schemas import ConceptBrief
from ascend_api.modules.learning.schemas import MasteryView, MistakeView
from ascend_api.modules.learning.service import AttemptFact
from ascend_api.modules.memory.schemas import ReviewItemView

from . import schemas as s


@dataclass(frozen=True, slots=True)
class Snapshot:
    now: datetime
    today: date
    zone: ZoneInfo
    concepts: Sequence[ConceptBrief]
    subjects: Mapping[uuid.UUID, Title]
    mastery: Mapping[uuid.UUID, MasteryView]
    ready: frozenset[uuid.UUID]
    with_questions: frozenset[uuid.UUID]
    with_visual: frozenset[uuid.UUID]
    reviews: Sequence[ReviewItemView]
    mistakes: Sequence[MistakeView]
    attempts: Sequence[AttemptFact]
    exams: Mapping[uuid.UUID, date]
    exam_attempt_at: Mapping[uuid.UUID, datetime]
    labs_done: frozenset[str]
    has_availability: bool
    planned_ahead: bool
    next_concept: tuple[uuid.UUID, uuid.UUID, tuple[Reason, ...]] | None


@dataclass(frozen=True, slots=True)
class Advice:
    engine: s.EngineName
    kind: s.AdviceKind
    priority: float
    reasons: tuple[Reason, ...]
    evidence: int
    needs: int = 0
    concept: ConceptBrief | None = None
    subject_id: uuid.UUID | None = None
    target: s.Target | None = None
    minutes: int | None = None

    @property
    def code(self) -> str:
        subject = self.concept.code if self.concept else (str(self.subject_id) if self.subject_id else "all")
        extra = f":{self.target.mistake_id}" if self.target and self.target.mistake_id else ""
        return f"{self.kind}:{subject}{extra}"[:120]


Engine = Callable[[Snapshot], list[Advice]]


def _by_id(shot: Snapshot) -> dict[uuid.UUID, ConceptBrief]:
    return {item.id: item for item in shot.concepts}


def tutor(shot: Snapshot) -> list[Advice]:
    if shot.next_concept is None:
        return []
    concept_id, _, reasons = shot.next_concept
    concept = _by_id(shot)[concept_id]
    return [Advice("tutor", "learn_next", 0.62, reasons, len(shot.mastery), concept=concept, minutes=concept.minutes)]


def memory(shot: Snapshot) -> list[Advice]:
    due = [item for item in shot.reviews if item.days_overdue >= 0]
    if not due:
        return []
    late = max(item.days_overdue for item in due)
    reasons = [why(ReasonCode.DUE_TODAY, count=len(due))]
    if late:
        reasons.append(why(ReasonCode.OVERDUE, days=late))
    risky = sum(item.risk == "high" for item in due)
    priority = min(0.95, 0.6 + 0.03 * len(due) + 0.08 * risky)
    return [Advice("memory", "review_due", priority, tuple(reasons), len(due), minutes=min(30, 3 * len(due)))]


def planner(shot: Snapshot) -> list[Advice]:
    if not shot.has_availability:
        return [Advice("planner", "set_availability", 0.5, (why(ReasonCode.NEVER_STARTED),), 0)]
    if not shot.exams:
        return [Advice("planner", "set_exam_dates", 0.4, (why(ReasonCode.NO_EXAM_DATES),), 0)]
    if not shot.planned_ahead:
        days = min((day - shot.today).days for day in shot.exams.values())
        return [Advice("planner", "build_plan", 0.55, (why(ReasonCode.EXAM_SOON, days=days),), 0)]
    return []


def examiner(shot: Snapshot) -> list[Advice]:
    advice = []
    for item in readiness(shot):
        if item.exam_on is None or (item.exam_on - shot.today).days > 30:
            continue
        last = shot.exam_attempt_at.get(item.subject_id)
        if item.coverage >= 0.5 and (last is None or shot.now - last > timedelta(days=7)):
            days = (item.exam_on - shot.today).days
            reasons = (
                why(ReasonCode.EXAM_SOON, days=days),
                why(ReasonCode.READINESS_RANGE, low=item.low, high=item.high),
            )
            priority = 0.7 if days <= 10 else 0.58
            advice.append(
                Advice(
                    "examiner", "take_mock", priority, reasons, item.attempts, 6, subject_id=item.subject_id, minutes=30
                )
            )
    return advice


def diagnostician(shot: Snapshot) -> list[Advice]:
    concepts, advice = _by_id(shot), []
    for item in shot.mistakes[:5]:
        target = s.Target(concept_id=item.concept_id, subject_id=item.subject_id, mistake_id=item.id)
        if item.status == "suspected":
            reasons: tuple[Reason, ...] = (
                why(ReasonCode.UNCONFIRMED_DIAGNOSIS, times=item.occurrences),
                *item.suspects[0].reasons[:1],
            )
            kind: s.AdviceKind = "confirm_mistake"
        else:
            reasons = (why(ReasonCode.WRONG_AGAIN, times=item.occurrences),)
            kind = "repair_mistake"
        priority = min(0.9, 0.55 + 0.08 * item.occurrences)
        concept = concepts.get(item.concept_id)
        advice.append(
            Advice(
                "diagnostician", kind, priority, reasons, item.occurrences, 1, concept=concept, target=target, minutes=8
            )
        )
    return advice


def visualizer(shot: Snapshot) -> list[Advice]:
    advice = []
    for concept in shot.concepts:
        view = shot.mastery.get(concept.id)
        if view and view.state == "weak" and concept.id in shot.with_visual:
            reasons = (why(ReasonCode.WEAK_CONCEPT, percent=round(100 * view.score)),)
            advice.append(Advice("visualizer", "see_it", 0.52, reasons, view.attempts, 2, concept=concept, minutes=5))
    return advice


def simulator(shot: Snapshot) -> list[Advice]:
    stuck = {item.concept_id for item in shot.mistakes if "application" in {k.kind for k in item.suspects}}
    advice = []
    for concept in shot.concepts:
        view = shot.mastery.get(concept.id)
        if not concept.lab_id or not view or view.state == "mastered":
            continue
        key = f"{concept.lab_id}/{concept.lab_scenario}"
        if key in shot.labs_done and concept.id not in stuck:
            continue
        reasons = [why(ReasonCode.LAB_AVAILABLE)]
        if concept.id in stuck:
            reasons.insert(0, why(ReasonCode.APPLIED_QUESTION))
        target = s.Target(
            concept_id=concept.id,
            subject_id=concept.subject_id,
            lab_id=concept.lab_id,
            scenario_id=concept.lab_scenario,
        )
        priority = 0.66 if concept.id in stuck else 0.42
        advice.append(
            Advice(
                "simulator",
                "try_lab",
                priority,
                tuple(reasons),
                view.attempts,
                1,
                concept=concept,
                target=target,
                minutes=10,
            )
        )
    return advice


def strategist(shot: Snapshot) -> list[Advice]:
    measure, advice = calibration(shot), []
    if measure.verdict == "overconfident":
        percent = round(100 * (1 - (measure.sure_and_right or 0)))
        reasons = (why(ReasonCode.OVERCONFIDENT, percent=percent),)
        advice.append(Advice("strategist", "slow_down", 0.5, reasons, measure.answered, 10))
    if measure.verdict == "underconfident":
        percent = round(100 * (measure.unsure_but_right or 0))
        reasons = (why(ReasonCode.UNDERCONFIDENT, percent=percent),)
        advice.append(Advice("strategist", "trust_yourself", 0.36, reasons, measure.answered, 10))
    for concept in shot.concepts:
        view = shot.mastery.get(concept.id)
        if view is None or view.state not in {"learning", "review"} or view.missing != {"days": 1}:
            continue
        if view.last_attempt_at and view.last_attempt_at.astimezone(shot.zone).date() < shot.today:
            reasons = (why(ReasonCode.ONE_STEP_FROM_MASTERY),)
            advice.append(
                Advice("strategist", "one_more_day", 0.68, reasons, view.attempts, 3, concept=concept, minutes=5)
            )
    return advice


def analyst(shot: Snapshot) -> list[Advice]:
    change = trend(shot)
    if change.recent is None or change.previous is None:
        return []
    difference = round(100 * (change.recent - change.previous))
    if abs(difference) < 10:
        return []
    params = {"recent": round(100 * change.recent), "previous": round(100 * change.previous)}
    kind: s.AdviceKind = "accuracy_up" if difference > 0 else "accuracy_down"
    priority = 0.3 if difference > 0 else 0.5
    count = min(change.recent_count, change.previous_count)
    return [Advice("analyst", kind, priority, (why(ReasonCode.ACCURACY_CHANGE, **params),), count, 10)]


ENGINES: tuple[Engine, ...] = (
    tutor,
    memory,
    planner,
    examiner,
    diagnostician,
    visualizer,
    simulator,
    strategist,
    analyst,
)


# ------------------------------------------------------------------ measures
def _score(shot: Snapshot, concept: ConceptBrief) -> float:
    view = shot.mastery.get(concept.id)
    return view.score if view else 0.0


def _band(hour: int) -> str:
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    return "evening" if 17 <= hour < 22 else "night"


def readiness(shot: Snapshot) -> list[s.Readiness]:
    groups: dict[uuid.UUID, list[ConceptBrief]] = defaultdict(list)
    for concept in shot.concepts:
        groups[concept.subject_id].append(concept)
    counts = Counter(fact.subject_id for fact in shot.attempts)
    result = []
    for subject_id, concepts in groups.items():
        weight = sum(item.importance for item in concepts)
        seen = [item for item in concepts if item.id in shot.mastery]
        if not seen:
            continue
        attempts = counts[subject_id]
        known = sum(item.importance * shot.mastery[item.id].score for item in seen) / weight
        untouched = sum(item.importance for item in concepts if item.id not in shot.mastery) / weight
        margin = min(0.25, 0.6 / (attempts + 4) ** 0.5)
        low, high = max(0.0, known - margin), min(1.0, known + 0.4 * untouched + margin)
        coverage = 1 - untouched
        confidence: s.Confidence = (
            "low" if attempts < 12 or coverage < 0.4 else ("high" if attempts >= 40 and coverage >= 0.8 else "medium")
        )
        weakest = sorted(concepts, key=lambda item: _score(shot, item) - item.importance / 10)
        result.append(
            s.Readiness(
                subject_id=subject_id,
                title=shot.subjects[subject_id],
                low=round(100 * low),
                high=round(100 * high),
                coverage=round(coverage, 3),
                attempts=attempts,
                exam_on=shot.exams.get(subject_id),
                confidence=confidence,
                weakest=[item.title for item in weakest[:3]],
            )
        )
    return result


def calibration(shot: Snapshot) -> s.Calibration:
    rated = [f for f in shot.attempts if f.confidence is not None and f.result != "needs_review"]
    sure = [f.result == "correct" for f in rated if f.confidence == 3]
    unsure = [f.result == "correct" for f in rated if f.confidence == 1]
    right = sum(sure) / len(sure) if sure else None
    lucky = sum(unsure) / len(unsure) if unsure else None
    verdict = "balanced"
    if len(rated) < 10:
        verdict = "not_enough"
    elif right is not None and len(sure) >= 6 and right < 0.7:
        verdict = "overconfident"
    elif lucky is not None and len(unsure) >= 6 and lucky > 0.75:
        verdict = "underconfident"
    return s.Calibration.model_validate(
        {
            "answered": len(rated),
            "sure_and_right": None if right is None else round(right, 3),
            "unsure_but_right": None if lucky is None else round(lucky, 3),
            "verdict": verdict,
        }
    )


def trend(shot: Snapshot) -> s.Trend:
    fortnight = timedelta(days=14)
    graded = [f for f in shot.attempts if f.result != "needs_review"]
    recent = [f.result == "correct" for f in graded if f.at > shot.now - fortnight]
    previous = [f.result == "correct" for f in graded if shot.now - 2 * fortnight < f.at <= shot.now - fortnight]
    return s.Trend(
        recent=round(sum(recent) / len(recent), 3) if len(recent) >= 5 else None,
        previous=round(sum(previous) / len(previous), 3) if len(previous) >= 5 else None,
        recent_count=len(recent),
        previous_count=len(previous),
    )


def hours(shot: Snapshot) -> list[s.HourBand]:
    """Observed accuracy by time of day, only for bands with at least eight answers."""
    bands: dict[str, list[bool]] = defaultdict(list)
    for fact in shot.attempts:
        if fact.result == "needs_review":
            continue
        bands[_band(fact.at.astimezone(shot.zone).hour)].append(fact.result == "correct")
    return [
        s.HourBand.model_validate({"band": name, "answered": len(seen), "accuracy": round(sum(seen) / len(seen), 3)})
        for name in ("morning", "afternoon", "evening", "night")
        if len(seen := bands[name]) >= 8
    ]


# ------------------------------------------------------------------ verifier
def _confidence(advice: Advice) -> s.Confidence:
    if advice.needs == 0:
        return "high" if advice.kind in {"review_due", "set_availability", "set_exam_dates", "build_plan"} else "medium"
    ratio = advice.evidence / advice.needs
    return "high" if ratio >= 3 else "medium" if ratio >= 1.5 else "low"


def verify(
    shot: Snapshot, proposed: Sequence[Advice], quiet: frozenset[str], limit: int = 6
) -> tuple[list[s.Recommendation], list[s.Withheld]]:
    shown: list[s.Recommendation] = []
    withheld: list[s.Withheld] = []
    concepts: set[uuid.UUID] = set()

    def refuse(advice: Advice, reason: str) -> None:
        withheld.append(s.Withheld.model_validate({"engine": advice.engine, "kind": advice.kind, "why": reason}))

    for advice in sorted(proposed, key=lambda item: (-item.priority, item.code)):
        concept = advice.concept
        if not advice.reasons or advice.evidence < advice.needs:
            refuse(advice, "not_enough_evidence")
        elif advice.code in quiet:
            refuse(advice, "dismissed")
        elif advice.kind == "learn_next" and concept and concept.id not in shot.ready:
            refuse(advice, "prerequisite_missing")
        elif advice.kind == "learn_next" and concept and concept.id not in shot.with_questions:
            refuse(advice, "not_enough_evidence")
        elif concept and concept.id in concepts:
            refuse(advice, "duplicate")  # one next step per concept is enough
        elif len(shown) < limit:
            if concept:
                concepts.add(concept.id)
            subject_id = advice.subject_id or (concept.subject_id if concept else None)
            shown.append(
                s.Recommendation(
                    code=advice.code,
                    engine=advice.engine,
                    kind=advice.kind,
                    priority=round(advice.priority, 2),
                    title=concept.title if concept else (shot.subjects.get(subject_id) if subject_id else None),
                    target=advice.target or s.Target(subject_id=subject_id, concept_id=concept.id if concept else None),
                    reasons=list(advice.reasons),
                    confidence=_confidence(advice),
                    evidence_count=advice.evidence,
                    minutes=advice.minutes,
                )
            )
    return shown, withheld


def think(shot: Snapshot, quiet: frozenset[str]) -> tuple[list[s.Recommendation], list[s.Withheld]]:
    return verify(shot, [advice for engine in ENGINES for advice in engine(shot)], quiet)


# ------------------------------------------------------------------ rescue plan
def rescue(shot: Snapshot, subject_id: uuid.UUID, minutes: int) -> s.RescuePlan:
    """The most important unmastered concepts first, per minute they cost, until the time is used up."""
    inside = [item for item in shot.concepts if item.subject_id == subject_id]
    weight = sum(item.importance for item in inside) or 1

    def score(item: ConceptBrief) -> float:
        return _score(shot, item)

    def cost(item: ConceptBrief) -> int:
        return 10 if score(item) >= 0.6 else 15 if score(item) >= 0.3 else item.minutes

    ranked = sorted(inside, key=lambda item: -(item.importance * (1 - score(item)) / cost(item)))
    chosen: list[ConceptBrief] = []
    left = minutes
    for item in ranked:
        if score(item) < 0.85 and cost(item) <= left:
            chosen.append(item)
            left -= cost(item)
    order = {item.id: index for index, item in enumerate(shot.concepts)}
    chosen.sort(key=lambda item: order[item.id])  # study in teaching order, so prerequisites come first
    picked = {item.id for item in chosen}
    items = []
    for item in chosen:
        reasons = [why(ReasonCode.HIGH_YIELD)] if item.importance >= 4 else []
        if item.id in shot.mastery:
            reasons.append(why(ReasonCode.WEAK_CONCEPT, percent=round(100 * score(item))))
        else:
            reasons.append(why(ReasonCode.NEVER_STARTED))
        gain = item.importance * (1 - score(item)) / weight
        items.append(
            s.RescueItem(
                concept_id=item.id,
                title=item.title,
                minutes=cost(item),
                score=score(item),
                gain=round(gain, 3),
                reasons=reasons,
            )
        )
    covered = sum(item.importance for item in inside if item.id in picked or score(item) >= 0.85) / weight
    return s.RescuePlan(
        subject_id=subject_id,
        minutes=minutes - left,
        items=items,
        covered=round(covered, 3),
        left_out=[item.title for item in inside if item.id not in picked and score(item) < 0.85],
    )
