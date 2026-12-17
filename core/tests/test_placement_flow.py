import dataclasses
import json
import os
import re
import uuid

import psycopg
import pytest

from tutor_core.levels import Level
from tutor_core.limits import DailyLimitError
from tutor_core.placement_flow import answer_placement_question, start_placement_test
from tutor_core.placement_generator import WORD_RANGES
from tutor_core.placement_store import PlacementTestNotFoundError, get_placement_test
from tutor_core.profiles import list_enrollments

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


class FakeProvider:
    """Writes a valid placement text for the level named in the prompt."""

    def __init__(self):
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        level = Level(re.search(r"CEFR level (\w+)", prompt).group(1))
        words = " ".join(["palabra"] * WORD_RANGES[level][0])
        return json.dumps(
            {
                "text": words,
                "questions": [
                    {
                        "kind": "choice",
                        "question": "Q1?",
                        "options": ["a", "b", "c", "d"],
                        "answer_index": 0,
                    },
                    {"kind": "open", "question": "Q2?", "model_answer": "hola amigo"},
                    {
                        "kind": "choice",
                        "question": "Q3?",
                        "options": ["e", "f", "g", "h"],
                        "answer_index": 1,
                    },
                ],
            }
        )


@pytest.fixture
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        try:
            yield c
        finally:
            c.rollback()


@pytest.fixture(autouse=True)
def _default_limit(monkeypatch):
    monkeypatch.delenv("PLACEMENT_TESTS_PER_DAY", raising=False)


def _make_user(conn) -> uuid.UUID:
    uid = uuid.uuid4()
    conn.execute("insert into auth.users (id, email) values (%s, %s)", (uid, f"{uid}@example.com"))
    return uid


def _answer(conn, uid, test_id, index, correct, provider):
    """Answer question `index` rightly or wrongly (choice by index, open by text)."""
    item = get_placement_test(conn, uid, test_id).items[index]
    q = item.question
    if q.kind == "choice":
        value = q.answer_index if correct else (q.answer_index + 1) % len(q.options)
    else:
        value = "hola amigo" if correct else None
    return answer_placement_question(conn, uid, test_id, index, value, provider)


def _run(conn, uid, test_id, results, provider):
    """Answer in order, following the returned question index. Returns the last progress."""
    index = 0
    progress = None
    for correct in results:
        progress = _answer(conn, uid, test_id, index, correct, provider)
        if progress.question is not None:
            index = progress.question.index
    return progress


@needs_db
def test_start_returns_first_question_without_answer(conn):
    uid = _make_user(conn)
    start = start_placement_test(conn, uid, "es", FakeProvider())
    q = start.question
    assert q.index == 0
    assert q.level == Level.A0
    assert q.question == "Q1?"
    names = {f.name for f in dataclasses.fields(q)}
    assert not names & {"answer_index", "model_answer", "answer"}
    assert len(get_placement_test(conn, uid, start.test_id).items) == 3


@needs_db
def test_climbs_then_stops_on_three_wrong(conn):
    uid = _make_user(conn)
    p = FakeProvider()
    start = start_placement_test(conn, uid, "es", p)
    progress = _run(conn, uid, start.test_id, [True, True, False, False, False], p)
    assert progress.finished
    assert progress.result_level == Level.A1
    test = get_placement_test(conn, uid, start.test_id)
    assert test.finished_at is not None
    assert test.result_level == Level.A1
    assert len(test.items) == 9  # one text per level reached: A0, A1, A2


@needs_db
def test_correct_c1_answer_finishes(conn):
    uid = _make_user(conn)
    p = FakeProvider()
    start = start_placement_test(conn, uid, "es", p)
    progress = _run(conn, uid, start.test_id, [True] * 6, p)
    assert progress.finished
    assert progress.result_level == Level.C1
    assert progress.correct is True


@needs_db
def test_wrong_answer_stays_on_the_same_text(conn):
    uid = _make_user(conn)
    p = FakeProvider()
    start = start_placement_test(conn, uid, "es", p)
    progress = _answer(conn, uid, start.test_id, 0, False, p)
    assert progress.correct is False
    assert progress.question.index == 1
    assert progress.question.level == Level.A0
    assert len(p.prompts) == 1  # no new text


@needs_db
def test_enrollment_level_set_after_test(conn):
    uid = _make_user(conn)
    p = FakeProvider()
    start = start_placement_test(conn, uid, "es", p)
    _run(conn, uid, start.test_id, [True, True, False, False, False], p)
    [enrollment] = list_enrollments(conn, uid)
    assert enrollment.target_language == "es"
    assert enrollment.level == Level.A1
    assert enrollment.level_source == "test"


@needs_db
def test_retake_replaces_level(conn):
    uid = _make_user(conn)
    p = FakeProvider()
    first = start_placement_test(conn, uid, "es", p)
    _run(conn, uid, first.test_id, [True, True, False, False, False], p)
    second = start_placement_test(conn, uid, "es", p)
    _run(conn, uid, second.test_id, [False, False, False], p)
    [enrollment] = list_enrollments(conn, uid)
    assert enrollment.level == Level.A0
    assert enrollment.level_source == "test"


@needs_db
def test_returned_questions_never_hold_expected_answer(conn):
    uid = _make_user(conn)
    p = FakeProvider()
    start = start_placement_test(conn, uid, "es", p)
    progress = _answer(conn, uid, start.test_id, 0, True, p)
    for view in (start.question, progress.question):
        assert not {"answer_index", "model_answer"} & {f.name for f in dataclasses.fields(view)}
        assert "hola amigo" not in repr(view)


@needs_db
def test_same_index_cannot_be_answered_twice(conn):
    uid = _make_user(conn)
    p = FakeProvider()
    start = start_placement_test(conn, uid, "es", p)
    _answer(conn, uid, start.test_id, 0, False, p)
    before = get_placement_test(conn, uid, start.test_id)
    with pytest.raises(ValueError):
        answer_placement_question(conn, uid, start.test_id, 0, 0, p)
    assert get_placement_test(conn, uid, start.test_id) == before


@needs_db
def test_future_index_is_rejected(conn):
    uid = _make_user(conn)
    p = FakeProvider()
    start = start_placement_test(conn, uid, "es", p)
    with pytest.raises(ValueError):
        answer_placement_question(conn, uid, start.test_id, 2, 0, p)


@needs_db
def test_finished_and_foreign_tests(conn):
    uid = _make_user(conn)
    other = _make_user(conn)
    p = FakeProvider()
    start = start_placement_test(conn, uid, "es", p)
    _run(conn, uid, start.test_id, [False, False, False], p)
    with pytest.raises(ValueError):
        answer_placement_question(conn, uid, start.test_id, 2, 0, p)
    with pytest.raises(PlacementTestNotFoundError):
        answer_placement_question(conn, other, start.test_id, 0, 0, p)


@needs_db
def test_third_test_on_one_day_hits_the_limit(conn):
    uid = _make_user(conn)
    p = FakeProvider()
    start_placement_test(conn, uid, "es", p)
    start_placement_test(conn, uid, "es", p)
    calls = len(p.prompts)
    with pytest.raises(DailyLimitError) as exc:
        start_placement_test(conn, uid, "es", p)
    assert exc.value.limit_name == "PLACEMENT_TESTS_PER_DAY"
    assert len(p.prompts) == calls  # checked before any LLM call
