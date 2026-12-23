"""Deterministic grading. When a free-text answer cannot be judged reliably it goes to a person, never a guess."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from ascend_api.core.events import Result
from ascend_api.core.text import contains_phrase, normalize, tokens

from . import sandbox
from . import schemas as s

PASS, HALF = 0.75, 0.4


@dataclass(frozen=True, slots=True)
class Part:
    id: str
    label: str
    ok: bool


@dataclass(frozen=True, slots=True)
class Grade:
    result: Result
    score: float
    parts: tuple[Part, ...] = ()
    tags: tuple[str, ...] = ()
    note: str | None = None


@dataclass(frozen=True, slots=True)
class Key:
    """Everything needed to grade one question."""

    payload: s.Payload
    solution: s.SolutionBody
    rubric: tuple[s.RubricIdea, ...] = ()
    error_tags: dict[str, list[str]] = field(default_factory=dict)


def grade(key: Key, answer: s.Answer) -> Grade:
    if isinstance(answer, s.DontKnow):
        return Grade("incorrect", 0, tags=("gave_up",), note="gave_up")
    if answer.kind != key.payload.kind:
        raise ValueError("the answer does not fit this question")
    payload, solution = key.payload, key.solution
    if isinstance(payload, s.McqPayload) and isinstance(answer, s.McqAnswer):
        return _choices(key, payload.options, set(solution.option_ids or ()), set(answer.option_ids), payload.multiple)
    if isinstance(payload, s.SimulationPayload) and isinstance(answer, s.SimulationAnswer):
        return _choices(key, payload.options, set(solution.option_ids or ()), {answer.option_id}, False)
    if isinstance(answer, s.TrueFalseAnswer):
        return _true_false(key, answer)
    if isinstance(answer, s.ClozeAnswer):
        accepted = solution.blanks or {}
        return _fields(key, accepted, answer.blanks, {item: item for item in accepted})
    if isinstance(payload, s.CodeTracePayload) and isinstance(answer, s.CodeTraceAnswer):
        return _fields(key, solution.fields or {}, answer.fields, {item.id: item.text for item in payload.fields})
    if isinstance(payload, s.OrderingPayload) and isinstance(answer, s.OrderingAnswer):
        return _ordering(key, payload, answer)
    if isinstance(payload, s.MatchingPayload) and isinstance(answer, s.MatchingAnswer):
        return _matching(key, payload, answer)
    if isinstance(answer, s.ShortAnswer):
        return _short(key, answer.text)
    if isinstance(payload, s.SqlPayload) and isinstance(answer, s.SqlAnswer):
        return _sql(key, payload, answer)
    raise ValueError("the answer does not fit this question")


def _tags(key: Key, *names: str) -> tuple[str, ...]:
    found: list[str] = []
    for name in (*names, "default"):
        found += [tag for tag in key.error_tags.get(name, []) if tag not in found]
    return tuple(found)


def _band(score: float) -> Result:
    if score >= 0.999:
        return "correct"
    return "partial" if score >= HALF else "incorrect"


def _choices(key: Key, options: list[s.Choice], right: set[str], given: set[str], multiple: bool) -> Grade:
    known = {option.id for option in options}
    if not given <= known or (not multiple and len(given) != 1):
        raise ValueError("unknown option")
    hits, extra = len(given & right), len(given - right)
    score = max(0.0, (hits - extra) / len(right))
    parts = tuple(
        Part(option.id, option.text, (option.id in given) == (option.id in right))
        for option in options
        if option.id in given | right
    )
    return Grade(_band(score), round(score, 3), parts, _tags(key, *sorted(given - right)) if score < 1 else ())


def _true_false(key: Key, answer: s.TrueFalseAnswer) -> Grade:
    if answer.value is not key.solution.value:
        return Grade("incorrect", 0, tags=_tags(key, "value"))
    if not key.rubric:
        return Grade("correct", 1)
    ideas = _ideas(key.rubric, answer.justification)
    covered = _coverage(key.rubric, ideas)
    if covered >= PASS:
        return Grade("correct", 1, ideas)
    # The verdict is right but the reason is missing or worded in a way the rubric cannot confirm.
    return Grade("partial", round(0.5 + covered / 2, 3), ideas, _tags(key, "justification"), "reason_incomplete")


def _fields(key: Key, accepted: dict[str, list[str]], given: dict[str, str], labels: dict[str, str]) -> Grade:
    parts = tuple(
        Part(item, labels.get(item, item), _same(given.get(item, ""), options)) for item, options in accepted.items()
    )
    score = sum(part.ok for part in parts) / len(parts)
    wrong = [part.id for part in parts if not part.ok]
    return Grade(_band(score), round(score, 3), parts, _tags(key, *wrong) if wrong else ())


def _same(given: str, accepted: list[str]) -> bool:
    value = normalize(given)
    if not value:
        return False
    return any(value == normalize(item) or (tokens(value) and tokens(value) == tokens(item)) for item in accepted)


def _ordering(key: Key, payload: s.OrderingPayload, answer: s.OrderingAnswer) -> Grade:
    order = key.solution.order or []
    if Counter(answer.order) != Counter(item.id for item in payload.items):
        raise ValueError("the order must use every step exactly once")
    labels = {item.id: item.text for item in payload.items}
    parts = tuple(Part(item, labels[item], answer.order[index] == item) for index, item in enumerate(order))
    if answer.order == order:
        return Grade("correct", 1, parts)
    # Credit relative order, so one misplaced step does not zero the rest.
    place = {item: index for index, item in enumerate(answer.order)}
    pairs = [(a, b) for i, a in enumerate(order) for b in order[i + 1 :]]
    score = sum(place[a] < place[b] for a, b in pairs) / len(pairs)
    score = max(0.0, 2 * score - 1)
    return Grade("partial" if score >= HALF else "incorrect", round(score, 3), parts, _tags(key, "order"))


def _matching(key: Key, payload: s.MatchingPayload, answer: s.MatchingAnswer) -> Grade:
    pairs = key.solution.pairs or {}
    if not set(answer.pairs) <= {i.id for i in payload.left} or not set(answer.pairs.values()) <= {
        i.id for i in payload.right
    }:
        raise ValueError("unknown item")
    labels = {item.id: item.text for item in payload.left}
    parts = tuple(Part(left, labels[left], answer.pairs.get(left) == right) for left, right in pairs.items())
    score = sum(part.ok for part in parts) / len(parts)
    wrong = [part.id for part in parts if not part.ok]
    return Grade(_band(score), round(score, 3), parts, _tags(key, *wrong) if wrong else ())


def _ideas(rubric: tuple[s.RubricIdea, ...], text: str) -> tuple[Part, ...]:
    words = tokens(text)
    return tuple(
        Part(idea.id, idea.label, any(contains_phrase(words, phrase) for phrase in idea.any_of)) for idea in rubric
    )


def _coverage(rubric: tuple[s.RubricIdea, ...], parts: tuple[Part, ...]) -> float:
    total = sum(idea.points for idea in rubric)
    return sum(idea.points for idea, part in zip(rubric, parts, strict=True) if part.ok) / total


def _short(key: Key, text: str) -> Grade:
    parts = _ideas(key.rubric, text)
    score = _coverage(key.rubric, parts)
    if score >= PASS:
        return Grade("correct", round(score, 3), parts)
    if score >= HALF:
        return Grade("partial", round(score, 3), parts, _tags(key, *[p.id for p in parts if not p.ok]))
    minimum = key.payload.min_words if isinstance(key.payload, s.ShortPayload) else 6
    if len(tokens(text)) >= minimum:
        # Long enough to be a real answer in the learner's own words, which keywords cannot rule out.
        return Grade("needs_review", round(score, 3), parts, note="needs_person")
    return Grade("incorrect", round(score, 3), parts, _tags(key), "too_short")


def _sql(key: Key, payload: s.SqlPayload, answer: s.SqlAnswer) -> Grade:
    expected = sandbox.run(payload.dataset, key.solution.sql or "")
    try:
        given = sandbox.run(payload.dataset, answer.sql)
    except sandbox.QueryRejected:
        return Grade("incorrect", 0, tags=_tags(key, "error"), note="query_failed")
    if given.rows == expected.rows:
        return Grade("correct", 1)
    if Counter(map(repr, given.rows)) == Counter(map(repr, expected.rows)):
        if not key.solution.ordered:
            return Grade("correct", 1)
        return Grade("partial", 0.7, tags=_tags(key, "order"), note="order_differs")
    if len(given.columns) != len(expected.columns):
        return Grade("incorrect", 0.2, tags=_tags(key, "columns"), note="columns_differ")
    return Grade("incorrect", 0.2, tags=_tags(key, "rows"), note="rows_differ")


def check_key(key: Key) -> list[str]:
    """Reject an answer key that cannot grade its own question. Used by authoring and by the content tests."""
    payload, solution, problems = key.payload, key.solution, []
    if isinstance(payload, (s.McqPayload, s.SimulationPayload)):
        ids, right = [option.id for option in payload.options], solution.option_ids or []
        single = not (isinstance(payload, s.McqPayload) and payload.multiple)
        if len(set(ids)) != len(ids) or not right or not set(right) <= set(ids) or (single and len(right) != 1):
            problems.append("option_ids")
    elif isinstance(payload, s.TrueFalsePayload) and solution.value is None:
        problems.append("value")
    elif isinstance(payload, s.ClozePayload):
        shown = {blank for blank in payload.blanks if f"[[{blank}]]" in payload.text}
        accepted = solution.blanks or {}
        if set(accepted) != set(payload.blanks) or shown != set(payload.blanks) or not all(accepted.values()):
            problems.append("blanks")
    elif isinstance(payload, s.OrderingPayload):
        if Counter(solution.order or []) != Counter(item.id for item in payload.items):
            problems.append("order")
        elif solution.order == [item.id for item in payload.items]:
            problems.append("items_already_in_order")
    elif isinstance(payload, s.MatchingPayload):
        pairs = solution.pairs or {}
        if set(pairs) != {i.id for i in payload.left} or not set(pairs.values()) <= {i.id for i in payload.right}:
            problems.append("pairs")
    elif isinstance(payload, s.ShortPayload):
        if not key.rubric or not solution.model_answer:
            problems.append("rubric")
        elif _short(key, solution.model_answer).result != "correct":
            problems.append("model_answer")
    elif isinstance(payload, s.CodeTracePayload):
        if set(solution.fields or {}) != {item.id for item in payload.fields} or not all(
            (solution.fields or {}).values()
        ):
            problems.append("fields")
    elif isinstance(payload, s.SqlPayload):
        try:
            if not solution.sql or not sandbox.run(payload.dataset, solution.sql).rows:
                problems.append("sql")
        except sandbox.QueryRejected:
            problems.append("sql")
    return problems
