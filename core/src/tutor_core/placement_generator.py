"""Generate a short placement text with three questions for one CEFR level.

Pure function over an LLM provider: no database. Spoken answers are out of
scope; open answers are typed.
"""

import json
import random
import re
from dataclasses import dataclass
from typing import Literal

from tutor_core.levels import Level, is_beginner
from tutor_core.llm import LLMProvider
from tutor_core.shuffle import shuffle_options

QUESTION_COUNT = 3
CHOICE_OPTION_COUNT = 4
MAX_ATTEMPTS = 2  # the first try plus one retry

# (min, max) words in the text, per level. Length grows with level.
WORD_RANGES: dict[Level, tuple[int, int]] = {
    Level.A0: (3, 25),
    Level.A1: (10, 45),
    Level.A2: (20, 80),
    Level.B1: (40, 120),
    Level.B2: (60, 180),
    Level.C1: (60, 220),
}

LENGTH_HINTS: dict[Level, str] = {
    Level.A0: "one or two very simple sentences",
    Level.A1: "two to four simple sentences",
    Level.A2: "a few short sentences",
    Level.B1: "a short paragraph",
    Level.B2: "a short paragraph with some detail",
    Level.C1: "a short, richer paragraph",
}

PROMPT = """You are a language tutor writing a placement test.
Write a short text in {language} for a student at CEFR level {level}
whose native language is {native_language}.
Rules:
- The text is {length_hint} ({min_words} to {max_words} words).
- The text is in {language}. Every "question" and every choice option is in {question_language}.
Then write exactly {question_count} questions about the text, in this order:
1. "kind": "choice": {option_count} options and one correct answer, all in {question_language}.
2. "kind": "open": the question is in {question_language}. It asks the student to answer or write a short sentence in {language}.
   It has no options and a short model answer in {language}.
3. "kind": "choice" again, about another detail, in {question_language}.
Reply with JSON only, no other text, in this shape:
{{"text": "...", "questions": [
{{"kind": "choice", "question": "...", "options": ["...", "...", "...", "..."], "answer_index": 0}},
{{"kind": "open", "question": "...", "model_answer": "..."}},
{{"kind": "choice", "question": "...", "options": ["...", "...", "...", "..."], "answer_index": 2}}]}}
"answer_index" is the position (starting at 0) of the correct option."""  # noqa: E501 (the prompt text is kept as specified)

RETRY_SUFFIX = """

Your previous attempt was rejected. Fix this and reply with JSON only: {feedback}"""


class PlacementGenerationError(ValueError):
    """No reply could be parsed into a valid placement text."""


@dataclass(frozen=True)
class PlacementQuestion:
    kind: Literal["choice", "open"]
    question: str
    options: list[str]
    answer_index: int | None = None  # set for "choice"
    model_answer: str | None = None  # set for "open"


@dataclass(frozen=True)
class PlacementText:
    level: Level
    text: str
    questions: list[PlacementQuestion]


def _nonempty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _parse_question(raw: object, rng: random.Random | None = None) -> PlacementQuestion:
    if not isinstance(raw, dict):
        raise ValueError("each question must be an object")
    kind = raw.get("kind")
    question = raw.get("question")
    if not _nonempty_str(question):
        raise ValueError("a question has no text")
    question = question.strip()
    if kind == "choice":
        options = raw.get("options")
        answer = raw.get("answer_index")
        if (
            not isinstance(options, list)
            or len(options) != CHOICE_OPTION_COUNT
            or not all(_nonempty_str(o) for o in options)
        ):
            raise ValueError(f"a choice question needs exactly {CHOICE_OPTION_COUNT} options")
        if (
            not isinstance(answer, int)
            or isinstance(answer, bool)
            or not 0 <= answer < CHOICE_OPTION_COUNT
        ):
            raise ValueError(f"answer_index must be between 0 and {CHOICE_OPTION_COUNT - 1}")
        shuffled, new_answer = shuffle_options([o.strip() for o in options], answer, rng)
        return PlacementQuestion("choice", question, shuffled, answer_index=new_answer)
    if kind == "open":
        model_answer = raw.get("model_answer")
        if raw.get("options"):
            raise ValueError("an open question must have no options")
        if not _nonempty_str(model_answer):
            raise ValueError("an open question needs a model_answer")
        return PlacementQuestion("open", question, [], model_answer=model_answer.strip())
    raise ValueError("a question kind must be 'choice' or 'open'")


def parse_reply(reply: str, level: Level, rng: random.Random | None = None) -> PlacementText:
    """Parse a provider reply. Raises ValueError (with a reason) when it is not valid."""
    text = reply.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise ValueError("the reply was not valid JSON") from None
    if not isinstance(data, dict):
        raise ValueError("the reply must be a JSON object")
    for key in ("text", "questions"):
        if key not in data:
            raise ValueError(f"the field '{key}' is missing")
    body, questions = data["text"], data["questions"]
    if not _nonempty_str(body):
        raise ValueError("text must be non-empty")
    low, high = WORD_RANGES[level]
    word_count = len(body.split())
    if not low <= word_count <= high:
        raise ValueError(f"the text has {word_count} words but must have {low} to {high}")
    if not isinstance(questions, list) or len(questions) != QUESTION_COUNT:
        raise ValueError(f"there must be exactly {QUESTION_COUNT} questions")
    parsed = [_parse_question(q, rng) for q in questions]
    kinds = {q.kind for q in parsed}
    if kinds != {"choice", "open"}:
        raise ValueError("the questions must include at least one choice and one open question")
    return PlacementText(level, body.strip(), parsed)


def build_prompt(language: str, native_language: str, level: Level) -> str:
    low, high = WORD_RANGES[level]
    question_language = native_language if is_beginner(level) else language
    return PROMPT.format(
        language=language,
        native_language=native_language,
        level=level.name,
        length_hint=LENGTH_HINTS[level],
        min_words=low,
        max_words=high,
        question_language=question_language,
        question_count=QUESTION_COUNT,
        option_count=CHOICE_OPTION_COUNT,
    )


def generate_placement_text(
    language: str, native_language: str, level: Level, provider: LLMProvider
) -> PlacementText:
    """Ask the provider for a placement text, with one retry on a bad reply.

    Raises PlacementGenerationError when no attempt is valid.
    """
    base_prompt = build_prompt(language, native_language, level)
    prompt = base_prompt
    last_error = "no attempts were made"
    for _ in range(MAX_ATTEMPTS):
        reply = provider.complete(prompt)
        try:
            return parse_reply(reply, level)
        except ValueError as e:
            last_error = str(e)
            prompt = base_prompt + RETRY_SUFFIX.format(feedback=f"{last_error}.")
    raise PlacementGenerationError(f"Could not generate a placement text: {last_error}")
