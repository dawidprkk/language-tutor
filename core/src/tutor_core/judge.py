"""Judge a student's guess of a word's meaning."""

from dataclasses import dataclass
from enum import StrEnum

from tutor_core.answers import answers_match
from tutor_core.llm import LLMProvider

PROMPT = """You are a language tutor. A student guessed the meaning of a word.
Word: {word}
Context sentence: {context}
Expected translation: {expected}
Student's guess: {guess}
Reply with exactly two lines. Keep the words VERDICT and EXPLANATION and the verdict
value in English. Write the explanation in {native_language}:
VERDICT: right, close or wrong
EXPLANATION: one short sentence"""


class Verdict(StrEnum):
    RIGHT = "right"
    CLOSE = "close"
    WRONG = "wrong"


@dataclass(frozen=True)
class Judgement:
    verdict: Verdict
    explanation: str


class JudgeError(ValueError):
    """The provider reply could not be parsed."""


def parse_reply(reply: str) -> Judgement:
    verdict: Verdict | None = None
    explanation = ""
    for line in reply.splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            continue
        key = key.strip().casefold()
        value = value.strip()
        if key == "verdict":
            try:
                verdict = Verdict(value.casefold().rstrip("."))
            except ValueError:
                raise JudgeError(f"Unknown verdict in reply: {reply!r}") from None
        elif key == "explanation":
            explanation = value
    if verdict is None:
        raise JudgeError(f"No verdict in reply: {reply!r}")
    if not explanation:
        raise JudgeError(f"No explanation in reply: {reply!r}")
    return Judgement(verdict, explanation)


def judge_guess(
    word: str,
    context: str,
    guess: str,
    expected: str,
    native_language: str,
    provider: LLMProvider,
) -> Judgement:
    """Return right for an exact match, otherwise ask the provider."""
    if answers_match(guess, expected):
        return Judgement(Verdict.RIGHT, "Exact match.")
    prompt = PROMPT.format(
        word=word,
        context=context,
        expected=expected,
        guess=guess,
        native_language=native_language,
    )
    return parse_reply(provider.complete(prompt))
