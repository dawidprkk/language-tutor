"""Tests for save_placement_result. Need DATABASE_URL."""

import os
import uuid

import psycopg
import pytest

from tutor_core.levels import Level
from tutor_core.placement_results import save_placement_result
from tutor_core.profiles import list_enrollments, save_enrollment

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")

# A0 and A1 right, then three wrong in a row at A2: finished, result A1.
FINISHED = [
    {
        "level": "A0",
        "correct": True,
        "question": "Wie heißt du?",
        "options": ["a", "b"],
        "answer": "a",
        "text": "Ich heiße Max",
    },
    {"level": "A1", "correct": True},
    {"level": "A2", "correct": False},
    {"level": "A2", "correct": False},
    {"level": "A2", "correct": False},
]


@pytest.fixture
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        try:
            yield c
        finally:
            c.rollback()


@pytest.fixture
def uid(conn):
    user = uuid.uuid4()
    conn.execute(
        "insert into auth.users (id, email) values (%s, %s)", (user, f"{user}@example.com")
    )
    return user


def _count(conn, uid) -> int:
    row = conn.execute("select count(*) from placement_results where user_id = %s", (uid,))
    return row.fetchone()[0]


def test_sets_enrollment_level_and_source(conn, uid):
    save_enrollment(conn, uid, "de", Level.B2, "manual")
    assert save_placement_result(conn, uid, "de", FINISHED) == Level.A1
    [enrollment] = list_enrollments(conn, uid)
    assert enrollment.level == Level.A1
    assert enrollment.level_source == "test"


def test_creates_enrollment_when_missing(conn, uid):
    save_placement_result(conn, uid, "pl", FINISHED)
    [enrollment] = list_enrollments(conn, uid)
    assert (enrollment.target_language, enrollment.level_source) == ("pl", "test")


def test_stores_answers_as_given(conn, uid):
    save_placement_result(conn, uid, "de", FINISHED)
    row = conn.execute(
        "select answers, result_level from placement_results where user_id = %s", (uid,)
    ).fetchone()
    assert row == (FINISHED, "A1")


def test_unknown_language_saves_nothing(conn, uid):
    with pytest.raises(ValueError):
        save_placement_result(conn, uid, "fr", FINISHED)
    assert _count(conn, uid) == 0
    assert list_enrollments(conn, uid) == []


def test_unfinished_test_saves_nothing(conn, uid):
    with pytest.raises(ValueError):
        save_placement_result(conn, uid, "de", FINISHED[:2])
    assert _count(conn, uid) == 0
    assert list_enrollments(conn, uid) == []


@pytest.mark.parametrize(
    "bad",
    [[{"level": "A0"}], [{"correct": True}], [{"level": "Z9", "correct": True}]],
)
def test_bad_answer_raises(conn, uid, bad):
    with pytest.raises(ValueError):
        save_placement_result(conn, uid, "de", bad)
    assert _count(conn, uid) == 0
