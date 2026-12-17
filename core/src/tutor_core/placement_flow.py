"""Run an adaptive placement test: start it, answer its questions, finish it.

Combines the rules (`placement`), the generator, the judge, the store and the
result saving. The caller owns the transaction. Questions returned to the
caller never contain the expected answer.
"""

from dataclasses import dataclass
from uuid import UUID

import psycopg

from tutor_core.languages import find_language
from tutor_core.levels import Level
from tutor_core.limits import check_placement_limit
from tutor_core.llm import LLMProvider
from tutor_core.placement import Answer, next_level
from tutor_core.placement_generator import (
    PlacementQuestion,
    PlacementText,
    generate_placement_text,
)
from tutor_core.placement_judge import judge_placement_answer
from tutor_core.placement_results import save_placement_result
from tutor_core.placement_store import (
    PlacementItem,
    PlacementItemQuestion,
    PlacementTest,
    add_placement_items,
    create_placement_test,
    finish_placement_test,
    get_placement_test,
    record_placement_answer,
)
from tutor_core.profiles import native_language_name


@dataclass(frozen=True)
class PlacementQuestionView:
    """A question as the student sees it: no expected answer."""

    index: int
    level: Level
    text: str
    kind: str
    question: str
    options: list[str]


@dataclass(frozen=True)
class PlacementStart:
    test_id: UUID
    question: PlacementQuestionView


@dataclass(frozen=True)
class PlacementProgress:
    """Result of one answer: the next question, or the result level when finished."""

    correct: bool
    question: PlacementQuestionView | None = None
    result_level: Level | None = None

    @property
    def finished(self) -> bool:
        return self.question is None


def _view(index: int, item: PlacementItem) -> PlacementQuestionView:
    q = item.question
    return PlacementQuestionView(index, item.level, item.text, q.kind, q.question, list(q.options))


def _to_items(generated: PlacementText) -> list[PlacementItem]:
    return [
        PlacementItem(
            generated.level,
            generated.text,
            PlacementItemQuestion(q.kind, q.question, q.options, q.answer_index, q.model_answer),
        )
        for q in generated.questions
    ]


def _current_index(test: PlacementTest) -> int | None:
    """Index of the first unanswered question of the newest text, or None.

    Unused questions of older texts are skipped: a correct answer moves the
    student to a new text.
    """
    if not test.items:
        return None
    last = test.items[-1]
    start = len(test.items) - 1
    while start > 0 and (test.items[start - 1].level, test.items[start - 1].text) == (
        last.level,
        last.text,
    ):
        start -= 1
    for index in range(start, len(test.items)):
        if test.items[index].correct is None:
            return index
    return None


def _language_name(code: str) -> str:
    language = find_language(code)
    assert language is not None  # the store only holds canonical codes
    return language.name


def start_placement_test(
    conn: psycopg.Connection, user_id: UUID, language: str, provider: LLMProvider
) -> PlacementStart:
    """Create a test, write the A0 text and return the first question.

    Raises DailyLimitError (before any LLM call) when today's limit is used up,
    ValueError for an unknown language.
    """
    check_placement_limit(conn, user_id)
    test = create_placement_test(conn, user_id, language)
    generated = generate_placement_text(
        _language_name(test.language), native_language_name(conn, user_id), Level.A0, provider
    )
    test = add_placement_items(conn, user_id, test.id, _to_items(generated))
    return PlacementStart(test.id, _view(0, test.items[0]))


def answer_placement_question(
    conn: psycopg.Connection,
    user_id: UUID,
    test_id: UUID,
    question_index: int,
    answer: int | str | None,
    provider: LLMProvider,
) -> PlacementProgress:
    """Judge the current question and move on.

    `question_index` is the question the student saw. If it is not the current
    one, or the test is finished, ValueError is raised and nothing changes.
    Raises PlacementTestNotFoundError for a missing or foreign test.
    """
    test = get_placement_test(conn, user_id, test_id, for_update=True)
    if test.finished_at is not None:
        raise ValueError("placement test is already finished")
    current = _current_index(test)
    if current is None or question_index != current:
        raise ValueError(f"question {question_index} is not the current question")
    item = test.items[current]
    q = item.question
    question = PlacementQuestion(q.kind, q.question, q.options, q.answer_index, q.model_answer)
    language_name = _language_name(test.language)
    verdict = judge_placement_answer(question, item.text, answer, language_name, provider)
    stored = "" if answer is None else str(answer)
    test = record_placement_answer(conn, user_id, test_id, current, stored, verdict.correct)

    answered = [i for i in test.items if i.correct is not None]
    level = next_level([Answer(i.level, bool(i.correct)) for i in answered])
    if level is None:
        history = [
            {
                "level": i.level.value,
                "correct": bool(i.correct),
                "text": i.text,
                "question": i.question.question,
                "options": list(i.question.options),
                "answer": i.answer,
            }
            for i in answered
        ]
        result = save_placement_result(conn, user_id, test.language, history)
        finish_placement_test(conn, user_id, test_id, result)
        return PlacementProgress(verdict.correct, result_level=result)

    following = _current_index(test)
    if following is not None and test.items[following].level == level:
        return PlacementProgress(verdict.correct, _view(following, test.items[following]))
    generated = generate_placement_text(
        language_name, native_language_name(conn, user_id), level, provider
    )
    first_new = len(test.items)
    test = add_placement_items(conn, user_id, test_id, _to_items(generated))
    return PlacementProgress(verdict.correct, _view(first_new, test.items[first_new]))


@dataclass(frozen=True)
class PlacementState:
    """Where a test stands: the current question, or the result level when finished."""

    test_id: UUID
    question: PlacementQuestionView | None = None
    result_level: Level | None = None

    @property
    def finished(self) -> bool:
        return self.question is None


def placement_test_state(conn: psycopg.Connection, user_id: UUID, test_id: UUID) -> PlacementState:
    """Load the current question or the result of a test, for a page reload.

    Raises PlacementTestNotFoundError for a missing or foreign test.
    """
    test = get_placement_test(conn, user_id, test_id)
    if test.finished_at is not None:
        return PlacementState(test.id, result_level=test.result_level)
    current = _current_index(test)
    if current is None:
        raise ValueError("placement test has no open question")
    return PlacementState(test.id, _view(current, test.items[current]))
