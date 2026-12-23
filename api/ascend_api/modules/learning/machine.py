"""The twelve-step learning session as a pure state machine. The server owns it; the client only asks to move.

goal → explain → model → pause → recall → answer → analysis → correction → reteach ↺ recall
                                                            └→ connect → map → schedule → done
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Step = Literal[
    "goal",
    "explain",
    "model",
    "pause",
    "recall",
    "answer",
    "analysis",
    "correction",
    "reteach",
    "connect",
    "map",
    "schedule",
    "done",
]
Mode = Literal["focus", "explore", "revision", "exam", "relaxed", "challenge"]
STEPS: tuple[Step, ...] = (
    "goal",
    "explain",
    "model",
    "pause",
    "recall",
    "answer",
    "analysis",
    "correction",
    "reteach",
    "connect",
    "map",
    "schedule",
)
# Steps where the explanation must not be on screen, because the learner is retrieving from memory.
CLOSED_BOOK: frozenset[Step] = frozenset({"recall", "answer"})


@dataclass(frozen=True, slots=True)
class ModeRules:
    questions: int
    reteach_loops: int
    hints: bool
    timer: bool
    nova: bool
    hardest_first: bool = False


MODES: dict[Mode, ModeRules] = {
    "focus": ModeRules(questions=2, reteach_loops=2, hints=True, timer=True, nova=False),
    "explore": ModeRules(questions=1, reteach_loops=1, hints=True, timer=False, nova=True),
    "revision": ModeRules(questions=2, reteach_loops=1, hints=False, timer=True, nova=True),
    "exam": ModeRules(questions=3, reteach_loops=0, hints=False, timer=True, nova=False),
    "relaxed": ModeRules(questions=1, reteach_loops=2, hints=True, timer=False, nova=True),
    "challenge": ModeRules(questions=3, reteach_loops=2, hints=False, timer=True, nova=True, hardest_first=True),
}


class NotAllowed(Exception):
    """The requested move is not possible from this step."""


@dataclass(frozen=True, slots=True)
class Facts:
    """What the machine needs to know about the session to choose the next step."""

    has_model: bool
    has_links: bool
    loops_used: int
    loops_allowed: int
    questions_left: int
    last_correct: bool


def after(step: Step, facts: Facts, *, reread: bool = False) -> Step:
    """The step that follows. 'answer' has no successor here: only a stored, graded attempt moves it on."""
    if reread:
        if step != "pause":
            raise NotAllowed(step)
        return "explain"
    match step:
        case "goal":
            return "explain"
        case "explain":
            return "model" if facts.has_model else "pause"
        case "model":
            return "pause"
        case "pause" | "reteach":
            return "recall"
        case "recall":
            return "answer"
        case "analysis":
            return "correction"
        case "correction":
            if not facts.last_correct and facts.loops_used < facts.loops_allowed:
                return "reteach"
            if facts.questions_left > 0:
                return "recall"
            return "connect" if facts.has_links else "map"
        case "connect":
            return "map"
        case "map":
            return "schedule"
        case "schedule":
            return "done"
        case _:
            raise NotAllowed(step)


def progress(step: Step) -> float:
    """Position on the visible path, 0 to 1."""
    return 1.0 if step == "done" else round(STEPS.index(step) / len(STEPS), 3)
