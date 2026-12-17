"""Rules of the adaptive placement test. Pure logic: no database, no LLM.

Start at A0. A correct answer moves up one level, a wrong answer stays.
The test stops after too many wrong answers or after a correct C1 answer.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from tutor_core.levels import Level

STOP_AFTER_WRONG_IN_A_ROW = 3
MIN_ANSWERS_PER_LEVEL = 3

_LEVELS = list(Level)


@dataclass(frozen=True)
class Answer:
    """One answer: the level of the question and whether it was correct."""

    level: Level
    correct: bool


def _wrong_in_a_row(answers: Sequence[Answer]) -> int:
    count = 0
    for answer in reversed(answers):
        if answer.correct:
            break
        count += 1
    return count


def _counts(answers: Sequence[Answer]) -> tuple[Counter[Level], Counter[Level]]:
    asked: Counter[Level] = Counter()
    right: Counter[Level] = Counter()
    for answer in answers:
        asked[answer.level] += 1
        if answer.correct:
            right[answer.level] += 1
    return asked, right


def is_finished(answers: Sequence[Answer]) -> bool:
    """Return True when the test must stop."""
    if _wrong_in_a_row(answers) >= STOP_AFTER_WRONG_IN_A_ROW:
        return True
    if any(a.level == Level.C1 and a.correct for a in answers):
        return True
    asked, right = _counts(answers)
    return any(
        total >= MIN_ANSWERS_PER_LEVEL and (total - right[level]) * 2 > total
        for level, total in asked.items()
    )


def next_level(answers: Sequence[Answer]) -> Level | None:
    """Return the level to ask next, or None when the test is over."""
    if is_finished(answers):
        return None
    if not answers:
        return Level.A0
    last = answers[-1]
    if not last.correct:
        return last.level
    # A correct C1 answer already finished the test, so there is a next level.
    return _LEVELS[_LEVELS.index(last.level) + 1]


def placement_result(answers: Sequence[Answer]) -> Level:
    """Return the highest level with at least half of its answers correct.

    Returns A0 when there is no such level.
    """
    asked, right = _counts(answers)
    result = Level.A0
    for level in _LEVELS:
        total = asked[level]
        if total and right[level] * 2 >= total:
            result = level
    return result
