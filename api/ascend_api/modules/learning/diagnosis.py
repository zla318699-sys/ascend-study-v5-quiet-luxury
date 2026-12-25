"""Mistake DNA: rank what may have gone wrong, show the evidence, and let the learner confirm before any remedy."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from ascend_api.core.events import Result
from ascend_api.core.reasons import Reason, ReasonCode, why

MistakeKind = Literal[
    "forgetting",
    "confusion",
    "misunderstanding",
    "application",
    "phrasing",
    "recurrence",
    "prerequisite",
    "interpretation",
]
RemedyStep = Literal[
    "recall_now",
    "review_sooner",
    "mnemonic",
    "compare",
    "alternate_explanation",
    "explain_in_own_words",
    "lab",
    "worked_steps",
    "rephrase_question",
    "retest",
    "mixed_practice",
    "ask_teacher",
    "study_prerequisite",
    "slow_reading",
]
APPLIED_KINDS = frozenset({"simulation", "code_trace", "sql", "ordering"})

REMEDIES: dict[MistakeKind, tuple[RemedyStep, ...]] = {
    "forgetting": ("recall_now", "mnemonic", "review_sooner"),
    "confusion": ("compare", "explain_in_own_words", "retest"),
    "misunderstanding": ("alternate_explanation", "explain_in_own_words", "retest"),
    "application": ("worked_steps", "lab", "retest"),
    "phrasing": ("rephrase_question", "retest"),
    "recurrence": ("alternate_explanation", "mixed_practice", "ask_teacher"),
    "prerequisite": ("study_prerequisite", "retest"),
    "interpretation": ("slow_reading", "retest"),
}


@dataclass(frozen=True, slots=True)
class Symptoms:
    result: Result
    question_kind: str
    tags: tuple[str, ...] = ()
    confidence: int | None = None
    response_ms: int | None = None
    expected_ms: int = 60_000
    wording_flagged: bool = False
    correct_before: int = 0
    days_since_correct: int | None = None
    wrong_before: int = 0
    recall_accuracy: float | None = None
    weak_prerequisites: Sequence[str] = ()


@dataclass(frozen=True, slots=True)
class Suspect:
    kind: MistakeKind
    weight: float
    reasons: tuple[Reason, ...]
    detail: str | None = None


def suspects(s: Symptoms) -> list[Suspect]:
    """At most three candidates, strongest first. Weights rank them; they are not probabilities."""
    found: dict[MistakeKind, Suspect] = {}

    def add(kind: MistakeKind, weight: float, *reasons: Reason, detail: str | None = None) -> None:
        known = found.get(kind)
        merged = (*(known.reasons if known else ()), *reasons)
        best = max(weight, known.weight if known else 0) + (0.1 if known else 0)
        found[kind] = Suspect(kind, round(min(best, 0.95), 2), merged, detail or (known.detail if known else None))

    for tag in s.tags:
        name, _, value = tag.partition(":")
        if name == "confusion":
            add("confusion", 0.75, why(ReasonCode.KNOWN_CONFUSION, pair=value), detail=value)
        elif name == "misconception":
            add("misunderstanding", 0.7, why(ReasonCode.KNOWN_MISCONCEPTION, idea=value), detail=value)
        elif name == "interpretation":
            add("interpretation", 0.6, why(ReasonCode.HALF_RIGHT))

    if s.correct_before and (s.days_since_correct or 0) >= 3:
        days = s.days_since_correct or 0
        weight = 0.5 + min(0.3, days / 60) + (0.1 if s.confidence == 1 or "gave_up" in s.tags else 0)
        add("forgetting", weight, why(ReasonCode.WAS_CORRECT_BEFORE, days=days))
    if s.weak_prerequisites:
        names = "، ".join(s.weak_prerequisites[:2])
        weight = 0.55 + 0.1 * min(2, len(s.weak_prerequisites))
        add("prerequisite", weight, why(ReasonCode.WEAK_PREREQUISITE, concepts=names))
    if s.wrong_before >= 2:
        add("recurrence", 0.5 + 0.1 * min(4, s.wrong_before), why(ReasonCode.WRONG_AGAIN, times=s.wrong_before + 1))
    if s.wording_flagged:
        add("phrasing", 0.7, why(ReasonCode.WORDING_FLAGGED))
    if s.question_kind in APPLIED_KINDS:
        if s.recall_accuracy is not None and s.recall_accuracy >= 0.7:
            percent = round(100 * s.recall_accuracy)
            add("application", 0.65, why(ReasonCode.KNOWS_BUT_CANNOT_APPLY, percent=percent))
        else:
            add("application", 0.4, why(ReasonCode.APPLIED_QUESTION))
    if s.confidence == 3 and not s.correct_before:
        add("misunderstanding", 0.55, why(ReasonCode.SURE_BUT_WRONG))
    if s.response_ms is not None and s.expected_ms:
        pace = s.response_ms / s.expected_ms
        if pace > 2.5:
            add("phrasing", 0.35, why(ReasonCode.VERY_SLOW, seconds=round(s.response_ms / 1000)))
        elif pace < 0.2 and "gave_up" not in s.tags:
            add("interpretation", 0.45, why(ReasonCode.VERY_FAST, seconds=max(1, round(s.response_ms / 1000))))
    if s.result == "partial" and "interpretation" not in found:
        add("interpretation", 0.35, why(ReasonCode.HALF_RIGHT))
    if not found:
        reason = ReasonCode.GAVE_UP if "gave_up" in s.tags else ReasonCode.FIRST_ERROR
        add("misunderstanding", 0.3, why(reason))
    return sorted(found.values(), key=lambda item: -item.weight)[:3]
