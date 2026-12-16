import os
import uuid
from unittest.mock import MagicMock

import psycopg
import pytest

from tutor_core import sessions
from tutor_core.lessons import complete_sample_lesson, sample_lesson
from tutor_core.word_state import get_word_state

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


def _is_name(lesson, token):
    return token.text in lesson.names or token.lemma in lesson.names


def _word_indexes(lang="de"):
    lesson = sample_lesson(lang)
    return [i for i, t in enumerate(lesson.tokens) if t.is_word and not _is_name(lesson, t)]


@pytest.mark.parametrize(
    ("lang", "indexes"),
    [("xx", []), ("de", [-1]), ("de", [10**6])],
)
def test_invalid_input_raises_before_sql(lang, indexes):
    conn = MagicMock()
    with pytest.raises(ValueError):
        complete_sample_lesson(conn, uuid.uuid4(), lang, indexes)
    conn.execute.assert_not_called()


def test_non_word_index_raises():
    tokens = sample_lesson("de").tokens
    index = next(i for i, t in enumerate(tokens) if not t.is_word)
    conn = MagicMock()
    with pytest.raises(ValueError):
        complete_sample_lesson(conn, uuid.uuid4(), "de", [index])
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


@needs_db
def test_records_session_and_exposures(conn):
    uid = _make_user(conn)
    lesson = sample_lesson("de")
    tokens = lesson.tokens
    distinct = {t.lemma for t in tokens if t.is_word and not _is_name(lesson, t)}
    unknown_index = _word_indexes()[0]
    unknown_lemma = tokens[unknown_index].lemma

    result = complete_sample_lesson(conn, uid, "de", [unknown_index])

    assert result.session_number == 1
    assert result.words_seen == len(distinct)
    [s] = sessions.list_sessions(conn, uid, "de")
    assert (s.mode, s.story_id, s.ended_at is not None) == (
        "lesson",
        sample_lesson("de").story_id,
        True,
    )
    count = conn.execute(
        "select count(*) from public.exposures where user_id = %s and type = 'seen'", (uid,)
    ).fetchone()[0]
    assert count == len(distinct)

    assert get_word_state(conn, uid, "de", unknown_lemma) is not None


@needs_db
def test_second_lesson_gets_next_session_number(conn):
    uid = _make_user(conn)
    complete_sample_lesson(conn, uid, "de", [])
    assert complete_sample_lesson(conn, uid, "de", []).session_number == 2


@needs_db
def test_unknown_word_comes_back_sooner_than_known_word(conn):
    uid = _make_user(conn)
    tokens = sample_lesson("de").tokens
    unknown_index = _word_indexes()[0]
    unknown_lemma = tokens[unknown_index].lemma
    lesson = sample_lesson("de")
    other = next(
        t.lemma
        for t in tokens
        if t.is_word and t.lemma != unknown_lemma and not _is_name(lesson, t)
    )

    # The first review of a new word gives the same state for both outcomes,
    # so the difference only shows from the second lesson on.
    complete_sample_lesson(conn, uid, "de", [])
    complete_sample_lesson(conn, uid, "de", [unknown_index])

    struggled = get_word_state(conn, uid, "de", unknown_lemma)
    normal = get_word_state(conn, uid, "de", other)
    assert struggled is not None and normal is not None
    assert struggled.stability < normal.stability
    assert struggled.due_session <= normal.due_session
