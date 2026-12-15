"""Session-based word scheduler.

A simple FSRS-style rule, not full FSRS. It is small on purpose so it can be
replaced later. Time is counted in sessions, not days.

``stability`` is an index into the gap list: ``GAPS`` first, then each later
gap is the previous one plus 1. The first review of a new word uses gap index
0, so a word first met in session 1 and reviewed on time is due in sessions
2, 3, 4, 6, 9, 13, 17, 22, ...
"""

from dataclasses import dataclass, replace
from enum import StrEnum

from tutor_core.exposures import LEARNED_THRESHOLD

GAPS: tuple[int, ...] = (1, 1, 1, 2, 3, 4, 4)

NORMAL_STEP = 1
STRONG_STEP = 2


class WordStatus(StrEnum):
    NEW = "new"
    LEARNING = "learning"
    KNOWN = "known"


class Outcome(StrEnum):
    NORMAL = "normal"
    # Marked unknown or guessed wrong.
    STRUGGLED = "struggled"
    # Used correctly by the student.
    STRONG = "strong"


@dataclass(frozen=True)
class WordState:
    weighted_exposures: float
    stability: int
    due_session: int | None
    status: WordStatus

    @classmethod
    def new(cls) -> "WordState":
        return cls(0.0, 0, None, WordStatus.NEW)


def gap(stability: int) -> int:
    """Sessions until the next review for a given stability."""
    if stability < len(GAPS):
        return GAPS[max(stability, 0)]
    return GAPS[-1] + (stability - len(GAPS) + 1)


def review(state: WordState, session_number: int, outcome: Outcome, weight: float) -> WordState:
    """Return the new state after the word was reviewed in a session."""
    outcome = Outcome(outcome)
    # A new word has no history: its first review starts at gap index 0.
    base = -1 if state.status == WordStatus.NEW else state.stability
    if outcome == Outcome.STRUGGLED:
        stability = 0
    elif outcome == Outcome.STRONG:
        stability = max(base + STRONG_STEP, 0)
    else:
        stability = max(base + NORMAL_STEP, 0)
    exposures = state.weighted_exposures + weight
    status = WordStatus.KNOWN if exposures >= LEARNED_THRESHOLD else WordStatus.LEARNING
    return replace(
        state,
        weighted_exposures=exposures,
        stability=stability,
        due_session=session_number + gap(stability),
        status=status,
    )
