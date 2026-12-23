"""Synthetic learners who study through the real services on a movable clock.

No demo number is typed in by hand. Mastery, mistakes, reviews, plans and achievements are whatever the engines
decide after these invented people answer questions.
"""

from __future__ import annotations

import random
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from ascend_api.core.context import AppState, Ctx, Signed, enter, member_context
from ascend_api.core.db import transaction
from ascend_api.modules.assessment import schemas as s
from ascend_api.modules.assessment import service as assessment
from ascend_api.modules.learning import service as learning
from ascend_api.modules.learning.machine import Mode
from ascend_api.modules.learning.schemas import SessionAdvance, SessionAnswer, SessionStart, StudySessionView
from ascend_api.modules.memory import service as memory
from ascend_api.modules.planner import service as planner

from .content import SeedQuestion

UNSURE = "مش متأكد، بس حاسس إن السبب له علاقة بالطريقة اللي اتشرحت في أول الدرس وبالمثال اللي بعدها"


@dataclass
class SeedClock:
    now: datetime

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@dataclass
class Actor:
    """A signed-in person outside HTTP. Every step is one transaction with the same row security as a request."""

    state: AppState
    token: str

    @contextmanager
    def ctx(self) -> Iterator[Ctx]:
        with transaction(self.state.sessions) as db:
            identity = enter(db, self.state, self.token)
            if identity is None:
                raise RuntimeError("the demo session ended")
            yield member_context(Signed(db, self.state.clock(), self.state, self.token, identity), ())


def right_answer(question: SeedQuestion) -> s.Answer:
    match question.kind:
        case "mcq":
            return s.McqAnswer(option_ids=question.right)
        case "simulation":
            return s.SimulationAnswer(option_id=question.right[0])
        case "true_false":
            because = "، ".join(str(idea["any_of"][0]) for idea in question.because)
            return s.TrueFalseAnswer(value=bool(question.value), justification=because)
        case "cloze":
            return s.ClozeAnswer(blanks={key: accepted[0] for key, accepted in question.blanks.items()})
        case "ordering":
            return s.OrderingAnswer(order=question.order)
        case "matching":
            return s.MatchingAnswer(pairs=question.pairs)
        case "short":
            return s.ShortAnswer(text=question.model)
        case "code_trace":
            return s.CodeTraceAnswer(fields={key: accepted[0] for key, accepted in question.accepted.items()})
        case "sql":
            return s.SqlAnswer(sql=question.sql)


def wrong_answer(question: SeedQuestion, rng: random.Random) -> s.Answer:
    """A plausible slip for this kind of question, never a random string."""
    match question.kind:
        case "mcq" | "simulation":
            slip = rng.choice([key for key in question.options if key not in question.right])
            return s.McqAnswer(option_ids=[slip]) if question.kind == "mcq" else s.SimulationAnswer(option_id=slip)
        case "true_false":
            return s.TrueFalseAnswer(value=not question.value, justification="")
        case "cloze":
            return s.ClozeAnswer(blanks=dict.fromkeys(question.blanks, "مش فاكر"))
        case "ordering":
            return s.OrderingAnswer(order=[*question.order[2:], *question.order[:2]])
        case "matching":
            values = list(question.pairs.values())
            return s.MatchingAnswer(pairs=dict(zip(question.pairs, values[1:] + values[:1], strict=True)))
        case "code_trace":
            return s.CodeTraceAnswer(fields=dict.fromkeys(question.accepted, "0"))
        case "short":
            # Long enough to be a real attempt, so it goes to a teacher instead of being guessed at.
            return s.ShortAnswer(text=UNSURE) if rng.random() < 0.6 else s.DontKnow()
        case "sql":
            return s.DontKnow()


@dataclass
class Learner(Actor):
    clock: SeedClock
    keys: dict[uuid.UUID, SeedQuestion]
    skill: float
    rng: random.Random
    weak: frozenset[uuid.UUID] = frozenset()
    practice: dict[uuid.UUID, int] = field(default_factory=dict)

    def _answer(self, question: s.QuestionView) -> s.Answer:
        """Practice helps, hard questions hurt, and a few topics stay difficult."""
        seen = self.practice.get(question.concept_id, 0)
        chance = self.skill + 0.07 * seen - 0.05 * (question.difficulty - 2)
        if question.concept_id in self.weak:
            chance -= 0.45
        self.practice[question.concept_id] = seen + 1
        key = self.keys[question.id]
        return right_answer(key) if self.rng.random() < min(0.96, chance) else wrong_answer(key, self.rng)

    def _sent(self, question: s.QuestionView) -> s.PracticeAnswer:
        spent = int(question.expected_seconds * self.rng.uniform(0.45, 1.2))
        self.clock.advance(seconds=spent)
        return s.PracticeAnswer(
            answer=self._answer(question),
            confidence=self.rng.choice([1, 2, 2, 3, 3]),
            response_ms=spent * 1000,
            idempotency_key=uuid.UUID(int=self.rng.getrandbits(128)).hex,
        )

    def study(self, concept_id: uuid.UUID, mode: Mode = "focus") -> None:
        """One full guided session, from the goal to the scheduled review."""
        with self.ctx() as ctx:
            view: StudySessionView = learning.start_session(ctx, SessionStart(concept_id=concept_id, mode=mode))
        while view.step != "done":
            self.clock.advance(seconds=self.rng.randint(20, 150))
            if view.step == "answer" and view.question:
                sent = self._sent(view.question)
                with self.ctx() as ctx:
                    view = learning.answer(ctx, view.id, SessionAnswer(**sent.model_dump()))
            else:
                with self.ctx() as ctx:
                    view = learning.advance(ctx, view.id, SessionAdvance(expected_step=view.step))

    def next_concept(self, subjects: set[uuid.UUID]) -> uuid.UUID | None:
        """An unfinished concept whose prerequisites are in place. New topics come first, nearest ones more often."""
        with self.ctx() as ctx:
            nodes = learning.universe(ctx).nodes
        wanted = [
            node for node in nodes if node.subject_id in subjects and node.ready and node.mastery.state != "mastered"
        ]
        fresh = [node for node in wanted if node.mastery.state in {"unseen", "weak"}]
        near = (fresh or wanted)[:4]
        return self.rng.choice(near).id if near else None

    def review(self, limit: int = 4) -> int:
        with self.ctx() as ctx:
            due = memory.due(ctx)[:limit]
        for item in due:
            with self.ctx() as ctx:
                card = memory.card(ctx, item.id)
            sent = self._sent(card.question)
            with self.ctx() as ctx:
                memory.answer(ctx, item.id, card.question.id, sent)
        return len(due)

    def sit_exam(self, exam_id: uuid.UUID) -> uuid.UUID:
        with self.ctx() as ctx:
            attempt = assessment.start_exam(ctx, exam_id)
        for item in attempt.items:
            sent = self._sent(item.question)
            with self.ctx() as ctx:
                assessment.save_answer(
                    ctx,
                    attempt.id,
                    item.question.id,
                    s.ExamAnswerSave(answer=sent.answer, revision=1, confidence=sent.confidence),
                )
        with self.ctx() as ctx:
            assessment.submit(ctx, attempt.id)
        return attempt.id

    def plan_ahead(self) -> None:
        with self.ctx() as ctx:
            planner.generate(ctx, 7)
