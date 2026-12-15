import os
import uuid
from unittest.mock import MagicMock

import psycopg
import pytest

from tutor_core import sessions, word_state, words
from tutor_core.exposures import LEARNED_THRESHOLD, ExposureType
from tutor_core.word_state import ExposureItem

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


def test_bad_input_rejected_before_sql():
    conn = MagicMock()
    with pytest.raises(ValueError):
        words.list_words(conn, uuid.uuid4(), "de", "bogus")
    with pytest.raises(ValueError):
        words.list_words(conn, uuid.uuid4(), "xx")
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


def _seen(lemma):
    return ExposureItem(lemma, ExposureType.SEEN)


def _wrong_guess(conn, uid, lemma):
    lemma_id = conn.execute(
        "select id from public.lemmas where language = 'de' and lemma = %s", (lemma,)
    ).fetchone()[0]
    conn.execute(
        "insert into public.guesses (user_id, lemma_id, story_id, token_index, guess, verdict)"
        " values (%s, %s, 's', 0, 'x', 'wrong')",
        (uid, lemma_id),
    )


def _set_state(conn, uid, lemma, weighted=None, due=None):
    conn.execute(
        "update public.word_state set weighted_exposures = coalesce(%s, weighted_exposures),"
        " due_session = coalesce(%s, due_session)"
        " where user_id = %s and lemma_id ="
        " (select id from public.lemmas where language = 'de' and lemma = %s)",
        (weighted, due, uid, lemma),
    )


def _names(conn, uid, f):
    return [w.lemma for w in words.list_words(conn, uid, "de", f)]


@needs_db
def test_fields_and_timeline(conn):
    uid = _make_user(conn)
    for _ in range(3):
        s = sessions.start_session(conn, uid, "de", "lesson")
        word_state.record_exposures(conn, uid, s.id, "de", [_seen("Haus")])
        sessions.end_session(conn, uid, s.id)
    s = sessions.start_session(conn, uid, "de", "lesson")
    word_state.record_exposures(conn, uid, s.id, "de", [_seen("Baum")])
    _wrong_guess(conn, uid, "Haus")
    found = {w.lemma: w for w in words.list_words(conn, uid, "de")}
    haus = found["Haus"]
    assert haus.exposure_count == 3
    assert haus.timeline == [1, 2, 3]
    assert haus.wrong_guesses == 1
    assert haus.weighted_exposures == 3.0
    assert haus.sessions_until_due == haus.due_session - 4
    assert found["Baum"].timeline == [4]
    assert words.list_words(conn, uid, "en") == []


@needs_db
def test_filters(conn):
    uid = _make_user(conn)
    s = sessions.start_session(conn, uid, "de", "lesson")
    word_state.record_exposures(conn, uid, s.id, "de", [_seen("Haus"), _seen("Baum")])
    _wrong_guess(conn, uid, "Baum")
    _wrong_guess(conn, uid, "Baum")
    _wrong_guess(conn, uid, "Haus")
    _set_state(conn, uid, "Haus", weighted=words.ALMOST_LEARNED_SHARE * LEARNED_THRESHOLD, due=50)
    _set_state(conn, uid, "Baum", due=50)
    assert _names(conn, uid, "struggling") == ["Baum"]
    assert _names(conn, uid, "almost_learned") == ["Haus"]
    assert _names(conn, uid, "due_soon") == []
    _set_state(conn, uid, "Haus", due=2)
    _set_state(conn, uid, "Baum", due=2)
    assert _names(conn, uid, "due_soon") == ["Baum", "Haus"]
    assert _names(conn, uid, None) == ["Baum", "Haus"]


@needs_db
def test_user_isolation(conn):
    a, b = _make_user(conn), _make_user(conn)
    s = sessions.start_session(conn, a, "de", "lesson")
    word_state.record_exposures(conn, a, s.id, "de", [_seen("Haus")])
    assert _names(conn, a, None) == ["Haus"]
    assert words.list_words(conn, b, "de") == []
