"""Generate a beginner micro-story with a short quiz.

Asks the LLM, checks the story with the coverage checker and regenerates with
feedback when the check fails.
"""

import json
import random
import re
from dataclasses import dataclass, field

from tutor_core.coverage import MIN_KNOWN_LEMMAS, CoverageReport, check_coverage, new_word_budget
from tutor_core.levels import Level
from tutor_core.llm import LLMProvider
from tutor_core.names import name_parts
from tutor_core.shuffle import shuffle_options
from tutor_core.story_plan import StoryWordPlan

MIN_WORDS = 20
MAX_WORDS = 100
BUDGET_WORDS = 60  # story length used to compute the new-word budget in the prompt
QUESTION_COUNT = 3
OPTION_COUNT = 3
MAX_KNOWN_IN_PROMPT = 1000

PROMPT = """You are a language tutor. Write a short story in {language}
for a student at CEFR level {level}.
Rules:
- The story body has {min_words} to {max_words} words.
- Use these words: {due}.
- Also use these rarely seen words: {rare}.
{vocabulary_rules}
- Use simple sentences. Character names are fine.
Then write exactly {question_count} multiple-choice questions about the story, in simple {language}.
Each question has {option_count} options and one correct answer.
Reply with JSON only, no other text, in this shape:
{{"title": "...", "body": "...", "names": ["character names used"],
"questions": [{{"question": "...", "options": ["...", "...", "..."], "answer_index": 0}}]}}
"answer_index" is the position (starting at 0) of the correct option."""

KNOWN_RULES = """- Mostly reuse words the student already knows: {known}.
- You may add at most {budget} new words that are not in that list."""

COLD_START_RULES = """- The student knows very few words.
- Use only very common, simple words for the level.
- Do not use rare or difficult words."""

RETRY_SUFFIX = """

Your previous attempt was rejected. Fix this and reply with JSON only: {feedback}"""


class StoryGenerationError(ValueError):
    """No reply could be parsed into a valid story."""


@dataclass(frozen=True)
class QuizQuestion:
    question: str
    options: list[str]
    answer_index: int


@dataclass(frozen=True)
class GeneratedStory:
    title: str
    body: str
    questions: list[QuizQuestion]
    new_word_ratio: float
    coverage_ok: bool
    names: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Parsed:
    title: str
    body: str
    names: list[str]
    questions: list[QuizQuestion]


def _nonempty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _parse_question(raw: object, rng: random.Random | None = None) -> QuizQuestion:
    if not isinstance(raw, dict):
        raise ValueError("each question must be an object")
    question = raw.get("question")
    options = raw.get("options")
    answer = raw.get("answer_index")
    if not _nonempty_str(question):
        raise ValueError("a question has no text")
    if (
        not isinstance(options, list)
        or len(options) != OPTION_COUNT
        or not all(_nonempty_str(o) for o in options)
    ):
        raise ValueError(f"each question needs exactly {OPTION_COUNT} non-empty options")
    if not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer < OPTION_COUNT:
        raise ValueError("answer_index must be 0, 1 or 2")
    shuffled, new_answer = shuffle_options([o.strip() for o in options], answer, rng)
    return QuizQuestion(question.strip(), shuffled, new_answer)


def parse_reply(reply: str, rng: random.Random | None = None) -> _Parsed:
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
    for key in ("title", "body", "names", "questions"):
        if key not in data:
            raise ValueError(f"the field '{key}' is missing")
    title, body, names, questions = data["title"], data["body"], data["names"], data["questions"]
    if not _nonempty_str(title) or not _nonempty_str(body):
        raise ValueError("title and body must be non-empty text")
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise ValueError("names must be a list of strings")
    word_count = len(body.split())
    if not MIN_WORDS <= word_count <= MAX_WORDS:
        raise ValueError(
            f"the body has {word_count} words but must have {MIN_WORDS} to {MAX_WORDS}"
        )
    if not isinstance(questions, list) or len(questions) != QUESTION_COUNT:
        raise ValueError(f"there must be exactly {QUESTION_COUNT} questions")
    return _Parsed(
        title.strip(),
        body.strip(),
        [n.strip() for n in names if n.strip()],
        [_parse_question(q, rng) for q in questions],
    )


def build_prompt(language: str, level: Level, plan: StoryWordPlan) -> str:
    if len(plan.known_lemmas) < MIN_KNOWN_LEMMAS:
        rules = COLD_START_RULES
    else:
        known_set = set(plan.known_lemmas)
        partial = len(known_set) > MAX_KNOWN_IN_PROMPT
        if partial:
            must = (set(plan.due_lemmas) | set(plan.rare_lemmas)) & known_set
            rest = sorted(known_set - must)
            room = max(MAX_KNOWN_IN_PROMPT - len(must), 0)
            known_set = must | set(random.sample(rest, min(room, len(rest))))
        rules = KNOWN_RULES.format(
            known=", ".join(sorted(known_set)), budget=new_word_budget(level, BUDGET_WORDS)
        )
        if partial:
            rules += "\n- This list is only part of the words the student knows."
    return PROMPT.format(
        language=language,
        level=level.name,
        min_words=MIN_WORDS,
        max_words=MAX_WORDS,
        due=", ".join(plan.due_lemmas) or "(none)",
        rare=", ".join(plan.rare_lemmas) or "(none)",
        vocabulary_rules=rules,
        question_count=QUESTION_COUNT,
        option_count=OPTION_COUNT,
    )


def generate_story(
    provider: LLMProvider,
    language: str,
    level: Level,
    plan: StoryWordPlan,
    max_attempts: int = 3,
) -> GeneratedStory:
    """Ask the provider for a story until one passes the coverage check.

    Returns the parsed attempt with the fewest new words (`coverage_ok=False`) when
    none passes. Raises StoryGenerationError when no attempt parses.
    """
    base_prompt = build_prompt(language, level, plan)
    prompt = base_prompt
    best: tuple[_Parsed, CoverageReport] | None = None
    last_error = "no attempts were made"
    for _ in range(max_attempts):
        reply = provider.complete(prompt)
        try:
            parsed = parse_reply(reply)
        except ValueError as e:
            last_error = str(e)
            prompt = base_prompt + RETRY_SUFFIX.format(feedback=f"{last_error}.")
            continue
        report = check_coverage(
            parsed.body,
            language,
            level,
            plan.known_lemmas,
            plan.due_lemmas,
            name_parts(parsed.names),
        )
        if best is None or len(report.new_lemmas) < len(best[1].new_lemmas):
            best = (parsed, report)
        if report.ok:
            best = (parsed, report)
            break
        prompt = base_prompt + RETRY_SUFFIX.format(feedback=report.feedback())
    if best is None:
        raise StoryGenerationError(f"Could not generate a valid story: {last_error}")
    parsed, report = best
    return GeneratedStory(
        parsed.title, parsed.body, parsed.questions, report.new_ratio, report.ok, parsed.names
    )
