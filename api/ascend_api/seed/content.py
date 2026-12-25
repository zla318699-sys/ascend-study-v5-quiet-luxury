"""The demo curriculum as typed data.

Everything here is synthetic teaching content written for this project. It is not an official syllabus and the
papers built from it are not real exams. A question whose answer key cannot grade its own answer stops the load.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints, TypeAdapter

from ascend_api.core.http import DTO
from ascend_api.modules.academic.figures import Visual
from ascend_api.modules.assessment import grading
from ascend_api.modules.assessment import schemas as s

FOLDER = Path(__file__).parent / "content"
Prose = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=4000)]
PAYLOAD: TypeAdapter[s.Payload] = TypeAdapter(s.Payload)
Names = dict[s.Slug, s.Line]


class SeedQuestion(DTO):
    """One question as an author writes it. key() turns it into what the grader stores."""

    kind: s.QuestionKind
    prompt: Prose
    why: Prose
    hint: Prose | None = None
    difficulty: int = Field(ge=1, le=5)
    seconds: int = Field(ge=20, le=600)
    tags: dict[str, list[str]] = {}
    options: Names = {}
    right: list[s.Slug] = []
    wrong: dict[s.Slug, list[str]] = {}
    items: Names = {}
    order: list[s.Slug] = []
    left: Names = {}
    right_side: Names = {}
    pairs: dict[s.Slug, s.Slug] = {}
    text: str = ""
    blanks: dict[s.Slug, list[str]] = {}
    code: str = ""
    fields: Names = {}
    accepted: dict[s.Slug, list[str]] = {}
    dataset: str = ""
    sql: str = ""
    ordered: bool = False
    lab: str = ""
    min_words: int = 6
    ideas: list[dict[str, Any]] = []
    model: str = ""
    value: bool | None = None
    because: list[dict[str, Any]] = []

    def key(self) -> grading.Key:
        payload: dict[str, Any] = {"kind": self.kind}
        solution: dict[str, Any] = {}
        match self.kind:
            case "mcq" | "simulation":
                payload["options"] = _choices(self.options)
                solution["option_ids"] = self.right
                if self.kind == "simulation":
                    payload["lab_id"], payload["scenario_id"] = self.lab.split("/")
                else:
                    payload["multiple"] = len(self.right) > 1
            case "true_false":
                solution["value"] = self.value
            case "cloze":
                payload |= {"text": self.text, "blanks": list(self.blanks)}
                solution["blanks"] = self.blanks
            case "ordering":
                payload["items"] = _choices(self.items)
                solution["order"] = self.order
            case "matching":
                payload |= {"left": _choices(self.left), "right": _choices(self.right_side)}
                solution["pairs"] = self.pairs
            case "short":
                payload["min_words"] = self.min_words
                solution["model_answer"] = self.model
            case "code_trace":
                payload |= {"code": self.code.strip("\n"), "fields": _choices(self.fields)}
                solution["fields"] = self.accepted
            case "sql":
                payload["dataset"] = self.dataset
                solution |= {"sql": self.sql, "ordered": self.ordered}
        rubric = tuple(s.RubricIdea.model_validate(item) for item in (*self.ideas, *self.because))
        return grading.Key(
            PAYLOAD.validate_python(payload), s.SolutionBody(**solution), rubric, {**self.tags, **self.wrong}
        )

    def printed(self) -> str:
        """The question as it reads on paper."""
        lines = [self.prompt]
        for names in (self.options, self.items, self.left, self.right_side):
            lines += [f"• {text}" for text in names.values()]
        if self.kind == "cloze":
            lines.append(_blank(self.text, self.blanks))
        if self.kind == "code_trace":
            lines += [self.code.strip("\n"), *[f"{label} = ……" for label in self.fields.values()]]
        return "\n".join(lines)

    def printed_answer(self) -> str:
        names = {**self.options, **self.items, **self.right_side}
        match self.kind:
            case "mcq" | "simulation":
                return "، ".join(names[item] for item in self.right)
            case "true_false":
                return "صح" if self.value else "غلط"
            case "cloze":
                return "، ".join(accepted[0] for accepted in self.blanks.values())
            case "ordering":
                return "\n".join(f"{index}. {names[item]}" for index, item in enumerate(self.order, 1))
            case "matching":
                return "\n".join(f"{self.left[a]}: {names[b]}" for a, b in self.pairs.items())
            case "short":
                return self.model
            case "code_trace":
                return "\n".join(f"{self.fields[item]} = {accepted[0]}" for item, accepted in self.accepted.items())
            case "sql":
                return self.sql


def _choices(names: Names) -> list[dict[str, str]]:
    return [{"id": key, "text": text} for key, text in names.items()]


def _blank(text: str, blanks: dict[str, list[str]]) -> str:
    for blank in blanks:
        text = text.replace(f"[[{blank}]]", "……")
    return text


class SeedLink(DTO):
    code: str
    why: Prose


class SeedConcept(DTO):
    code: str
    title_ar: str
    title_en: str
    summary: Prose
    difficulty: int = Field(ge=1, le=5)
    importance: int = Field(ge=1, le=5)
    minutes: int = Field(ge=5, le=60)
    lab: str = ""
    needs: list[SeedLink] = []
    related: list[SeedLink] = []
    primary: Prose
    alternate: Prose
    analogy: Prose
    mnemonic: Prose
    visual: Visual | None = None
    question: list[SeedQuestion] = Field(min_length=2)


class SeedChapter(DTO):
    title_ar: str
    title_en: str
    concept: list[SeedConcept] = Field(min_length=1)


class SeedSubject(DTO):
    code: str
    title_ar: str
    title_en: str
    summary: Prose
    lab: str
    chapter: list[SeedChapter] = Field(min_length=1)

    def concepts(self) -> Iterator[SeedConcept]:
        for chapter in self.chapter:
            yield from chapter.concept

    def questions(self) -> Iterator[tuple[SeedConcept, str, SeedQuestion]]:
        for concept in self.concepts():
            for number, question in enumerate(concept.question, 1):
                yield concept, f"{concept.code}-q{number}", question


class Paper(DTO):
    """A synthetic paper: which question codes it holds, in order."""

    kind: Literal["historical", "mock"]
    year: int | None
    questions: list[str]


def papers(subject: SeedSubject, years: tuple[int, ...] = (2023, 2024, 2025)) -> list[Paper]:
    """Important concepts return more often, so topic frequency has something honest to count."""
    made = []
    for turn, year in enumerate(years):
        chosen: list[str] = []
        for index, concept in enumerate(subject.concepts()):
            appears = concept.importance == 5 or (concept.importance == 4 and index % 3 != turn) or index % 3 == turn
            if appears:
                count = len(concept.question)
                picks = {(index + turn) % count, (index + turn + 1) % count} if concept.importance == 5 else {turn % 2}
                chosen += [f"{concept.code}-q{pick + 1}" for pick in sorted(picks)]
        made.append(Paper(kind="historical", year=year, questions=chosen))
    mock = [f"{concept.code}-q{index % len(concept.question) + 1}" for index, concept in enumerate(subject.concepts())]
    extra = [f"{concept.code}-q3" for concept in subject.concepts() if concept.importance == 5]
    made.append(Paper(kind="mock", year=None, questions=list(dict.fromkeys(mock + extra))))
    return made


def _check(subjects: list[SeedSubject]) -> None:
    codes = [concept.code for subject in subjects for concept in subject.concepts()]
    problems = [f"duplicate concept {code}" for code in codes if codes.count(code) > 1]
    for subject in subjects:
        for concept in subject.concepts():
            for link in (*concept.needs, *concept.related):
                if link.code not in codes or link.code == concept.code:
                    problems.append(f"{concept.code}: unknown link {link.code}")
        for _, code, question in subject.questions():
            problems += [f"{code}: {problem}" for problem in grading.check_key(question.key())]
    if problems:
        raise ValueError("; ".join(problems))


@lru_cache(maxsize=1)
def load() -> tuple[SeedSubject, ...]:
    subjects = [
        SeedSubject.model_validate(tomllib.loads(path.read_text("utf-8"))) for path in sorted(FOLDER.glob("*.toml"))
    ]
    _check(subjects)
    return tuple(subjects)
