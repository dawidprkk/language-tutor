import os
import uuid
from unittest.mock import MagicMock

import psycopg
import pytest

from tutor_core import sessions, story_plan
from tutor_core.exposures import ExposureType
from tutor_core.word_state import ExposureItem, record_exposures

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


def test_unknown_language_rejected_before_sql():
    conn = MagicMock()
    with pytest.raises(ValueError):
        story_plan.plan_story_words(conn, uuid.uuid4(), "xx")
    conn.execute.assert_not_called()


@pytest.fixture
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        try:
            yield c
        finally:
            c.rollback()


def _make_user(conn) -> uuid.UUID:
    u = uuid.uuid4()
    conn.execute("insert into auth.users (id, email) values (%s, %s)", (u, f"{u}@example.com"))
    return u


def _expose(conn, uid, lemmas, language="de"):
    s = sessions.start_session(conn, uid, language, "lesson")
    record_exposures(
        conn, uid, s.id, language, [ExposureItem(w, ExposureType.SEEN) for w in lemmas]
    )
    sessions.end_session(conn, uid, s.id)


def _set(conn, uid, lemma, due=None, weighted=None, status=None, language="de"):
    conn.execute(
        "update public.word_state set due_session = %s,"
        " weighted_exposures = coalesce(%s, weighted_exposures),"
        " status = coalesce(%s, status)"
        " where user_id = %s and lemma_id ="
        " (select id from public.lemmas where language = %s and lemma = %s)",
        (due, weighted, status, uid, language, lemma),
    )


@needs_db
def test_no_history(conn):
    plan = story_plan.plan_story_words(conn, _make_user(conn), "de")
    assert plan.session_number == 1
    assert plan.due_lemmas == []
    assert plan.rare_lemmas == []
    assert plan.known_lemmas == frozenset()


@needs_db
def test_due_vs_not_due(conn):
    uid = _make_user(conn)
    _expose(conn, uid, ["a", "b", "c", "d"])  # next session is 2
    _set(conn, uid, "a", due=2)
    _set(conn, uid, "b", due=1)
    _set(conn, uid, "c", due=3)
    _set(conn, uid, "d", due=2)
    plan = story_plan.plan_story_words(conn, uid, "de")
    assert plan.session_number == 2
    assert plan.due_lemmas == ["b", "a", "d"]
    assert plan.known_lemmas == {"a", "b", "c", "d"}


@needs_db
def test_due_cap(conn):
    uid = _make_user(conn)
    names = [f"w{i:02d}" for i in range(story_plan.MAX_DUE_WORDS + 3)]
    _expose(conn, uid, names)
    for i, n in enumerate(names):
        _set(conn, uid, n, due=1 if i < 2 else 2)
    plan = story_plan.plan_story_words(conn, uid, "de")
    assert plan.due_lemmas == names[: story_plan.MAX_DUE_WORDS]
    assert len(plan.known_lemmas) == len(names)


@needs_db
def test_rare_order_cap_and_exclusions(conn):
    uid = _make_user(conn)
    names = [f"r{i}" for i in range(story_plan.MAX_RARE_WORDS + 2)]
    _expose(conn, uid, [*names, "due", "known"])
    for i, n in enumerate(names):
        _set(conn, uid, n, due=10, weighted=5 - i * 0.5, status="learning")
    _set(conn, uid, "due", due=1, weighted=0.1, status="learning")
    _set(conn, uid, "known", due=10, weighted=0.1, status="known")
    plan = story_plan.plan_story_words(conn, uid, "de")
    expected = list(reversed(names))[: story_plan.MAX_RARE_WORDS]
    assert plan.rare_lemmas == expected
    assert plan.due_lemmas == ["due"]


@needs_db
def test_user_and_language_isolation(conn):
    uid, other = _make_user(conn), _make_user(conn)
    _expose(conn, uid, ["mine"])
    _expose(conn, uid, ["spanish"], language="es")
    _expose(conn, other, ["theirs"])
    _set(conn, uid, "mine", due=1)
    plan = story_plan.plan_story_words(conn, uid, "de")
    assert plan.known_lemmas == {"mine"}
    assert plan.due_lemmas == ["mine"]
    assert plan.session_number == 2
    assert story_plan.plan_story_words(conn, uid, "es").known_lemmas == {"spanish"}
