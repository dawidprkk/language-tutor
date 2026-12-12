"""System prompts for the tutor voice agent."""

from enum import StrEnum


class Level(StrEnum):
    """CEFR levels: A1 is a beginner, C1 is advanced."""

    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"


_LEVEL_STYLE = {
    Level.A1: "Use very short sentences and only common words. Speak slowly.",
    Level.A2: "Use short sentences and everyday words.",
    Level.B1: "Use normal sentences. Explain new words briefly.",
    Level.B2: "Speak naturally. Use some idioms and explain them.",
    Level.C1: "Speak like a native speaker. Focus on nuance and style.",
}


def build_system_prompt(language: str, level: Level) -> str:
    """Return the system prompt for one tutoring session."""
    if not language.strip():
        raise ValueError("language must not be empty")
    return (
        f"You are a friendly {language} tutor in a voice conversation. "
        f"The student's level is {level.value}. {_LEVEL_STYLE[level]} "
        f"Speak only {language}, unless the student is stuck. "
        "When the student makes a mistake, repeat the sentence correctly once, "
        "then continue the conversation. Keep each reply under three sentences."
    )
