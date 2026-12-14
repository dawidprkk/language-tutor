"""CEFR levels shared by the API and the agent."""

from enum import StrEnum


class Level(StrEnum):
    """CEFR levels, in order: A0 is a total beginner, C1 is advanced."""

    A0 = "A0"
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"


_BEGINNER_LEVELS = frozenset({Level.A0, Level.A1, Level.A2})


def is_beginner(level: Level) -> bool:
    """Return True for A0, A1 and A2."""
    return level in _BEGINNER_LEVELS


def parse_level(text: str) -> Level:
    """Parse a level name, ignoring case and surrounding spaces.

    Raises ValueError for unknown text.
    """
    try:
        return Level(text.strip().upper())
    except ValueError:
        raise ValueError(f"unknown level: {text!r}") from None
