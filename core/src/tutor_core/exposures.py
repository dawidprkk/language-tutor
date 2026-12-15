"""Exposure types and how much each counts toward learning a word."""

from enum import StrEnum


class ExposureType(StrEnum):
    SEEN = "seen"
    HEARD = "heard"
    GUESSED = "guessed"
    QUIZ = "quiz"
    PRODUCED = "produced"


SEEN_WEIGHT = 1.0
HEARD_WEIGHT = 1.0
GUESSED_WEIGHT = 2.0
GUESSED_CORRECT_WEIGHT = 3.0
QUIZ_WEIGHT = 2.0
PRODUCED_WEIGHT = 3.0

# Weighted total at which a word counts as learned.
LEARNED_THRESHOLD = 15.0

_WEIGHTS: dict[ExposureType, float] = {
    ExposureType.SEEN: SEEN_WEIGHT,
    ExposureType.HEARD: HEARD_WEIGHT,
    ExposureType.GUESSED: GUESSED_WEIGHT,
    ExposureType.QUIZ: QUIZ_WEIGHT,
    ExposureType.PRODUCED: PRODUCED_WEIGHT,
}


def exposure_weight(type: ExposureType, correct: bool | None = None) -> float:
    """Weight of one exposure. A correct guess counts more than a wrong one."""
    type = ExposureType(type)
    if type == ExposureType.GUESSED and correct:
        return GUESSED_CORRECT_WEIGHT
    return _WEIGHTS[type]
