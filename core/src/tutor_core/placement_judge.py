"""Judge one placement answer as correct or not.

Choice answers are checked by index. Open answers are checked by exact match
first and by the LLM otherwise. No database.
"""

from dataclasses import dataclass

from tutor_core.answers import answers_match
from tutor_core.llm import LLMProvider
from tutor_core.placement_generator import PlacementQuestion

MAX_ANSWER_CHARS = 300

PROMPT = """You are a language tutor checking one answer in a placement test.
Text: {text}
Question: {question}
Model answer: {model_answer}
Student's answer: {answer}
The answer is correct if it answers the question and is right in meaning, even when it
is worded differently from the model answer or has small spelling mistakes.
Small grammar mistakes are fine too when the meaning is clear: a missing article or
preposition, or a wrong ending.
A wrong, meaningless or off-topic answer is wrong.
The answer must be written in {language}. An answer in any other language is wrong, even
when its meaning is right. Names and single borrowed words are fine.
Reply with exactly two lines. Keep the words VERDICT and REASON and the verdict
value in English:
VERDICT: correct or wrong
REASON: one short sentence"""


@dataclass(frozen=True)
class PlacementVerdict:
    correct: bool
    reason: str


class PlacementJudgeError(ValueError):
    """The provider reply could not be parsed."""


def parse_reply(reply: str) -> PlacementVerdict:
    correct: bool | None = None
    reason = ""
    for line in reply.splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            continue
        key = key.strip().casefold()
        value = value.strip()
        if key == "verdict":
            verdict = value.casefold().rstrip(".")
            if verdict not in ("correct", "wrong"):
                raise PlacementJudgeError(f"Unknown verdict in reply: {reply!r}")
            correct = verdict == "correct"
        elif key == "reason":
            reason = value
    if correct is None:
        raise PlacementJudgeError(f"No verdict in reply: {reply!r}")
    if not reason:
        raise PlacementJudgeError(f"No reason in reply: {reply!r}")
    return PlacementVerdict(correct, reason)


def judge_placement_answer(
    question: PlacementQuestion,
    text: str,
    answer: int | str | None,
    language: str,
    provider: LLMProvider,
) -> PlacementVerdict:
    """Judge one answer. `answer` is None for "I don't know", which is always wrong.

    `language` is the name of the tested language; an open answer must be in it.

    Raises ValueError for a bad choice index, an over-long open answer, or an
    answer of the wrong type.
    """
    if question.kind == "choice":
        if answer is None:
            return PlacementVerdict(False, "The student did not know.")
        if not isinstance(answer, int) or isinstance(answer, bool):
            raise ValueError("a choice answer must be an option index")
        if not 0 <= answer < len(question.options):
            raise ValueError(f"the option index must be between 0 and {len(question.options) - 1}")
        if answer == question.answer_index:
            return PlacementVerdict(True, "Right option.")
        return PlacementVerdict(False, "Wrong option.")

    if answer is None:
        return PlacementVerdict(False, "The student did not know.")
    if not isinstance(answer, str):
        raise ValueError("an open answer must be text")
    if len(answer) > MAX_ANSWER_CHARS:
        raise ValueError(f"the answer is longer than {MAX_ANSWER_CHARS} characters")
    if not answer.strip():
        return PlacementVerdict(False, "The answer is empty.")
    model_answer = question.model_answer or ""
    if answers_match(answer, model_answer):
        return PlacementVerdict(True, "Exact match.")
    prompt = PROMPT.format(
        text=text,
        question=question.question,
        model_answer=model_answer,
        answer=answer.strip(),
        language=language,
    )
    return parse_reply(provider.complete(prompt))
