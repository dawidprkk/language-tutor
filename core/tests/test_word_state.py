import os
import uuid
from unittest.mock import MagicMock

import psycopg
import pytest

from tutor_core import sessions, word_state
from tutor_core.exposures import ExposureType
from tutor_core.scheduler import Outcome, WordStatus
from tutor_core.word_state import ExposureItem

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


def test_bad_input_rejected_before_sql():
    conn = MagicMock()
    uid = uuid.uuid4()
    with pytest.raises(ValueError):
        word_state.record_exposures(conn, uid, 1, "xx", [])
    with pytest.raises(ValueError):
        word_state.record_exposures(conn, uid, 1, "de", [ExposureItem("Haus", "bogus")])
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


def _seen(lemma, outcome=Outcome.NORMAL):
    return ExposureItem(lemma, ExposureType.SEEN, outcome=outcome)


def _count_exposures(conn, uid):
    return conn.execute(
        "select count(*) from public.exposures where user_id = %s", (uid,)
    ).fetchone()[0]


@needs_db
def test_first_exposure_creates_state(conn):
    uid = _make_user(conn)
    s = sessions.start_session(conn, uid, "de", "lesson")
    assert word_state.get_word_state(conn, uid, "de", "Haus") is None
    word_state.record_exposures(conn, uid, s.id, "de", [_seen("Haus")])
    st = word_state.get_word_state(conn, uid, "de", "Haus")
    assert st is not None
    assert (st.weighted_exposures, st.stability, st.due_session) == (1.0, 0, 2)
    assert st.status == WordStatus.LEARNING


@needs_db
def test_second_session_moves_due_along(conn):
    uid = _make_user(conn)
    s1 = sessions.start_session(conn, uid, "de", "lesson")
    word_state.record_exposures(conn, uid, s1.id, "de", [_seen("Haus")])
    s2 = sessions.start_session(conn, uid, "de", "lesson")
    word_state.record_exposures(conn, uid, s2.id, "de", [_seen("Haus")])
    st = word_state.get_word_state(conn, uid, "de", "Haus")
    assert (st.weighted_exposures, st.stability, st.due_session) == (2.0, 1, 3)


@needs_db
def test_struggled_brings_word_back_next_session(conn):
    uid = _make_user(conn)
    sess = [sessions.start_session(conn, uid, "de", "lesson") for _ in range(3)]
    word_state.record_exposures(conn, uid, sess[0].id, "de", [_seen("Haus")])
    word_state.record_exposures(conn, uid, sess[1].id, "de", [_seen("Haus")])
    word_state.record_exposures(conn, uid, sess[2].id, "de", [_seen("Haus", Outcome.STRUGGLED)])
    st = word_state.get_word_state(conn, uid, "de", "Haus")
    assert (st.stability, st.due_session) == (0, 4)


@needs_db
def test_duplicate_lemma_reviewed_once_all_rows_saved(conn):
    uid = _make_user(conn)
    s = sessions.start_session(conn, uid, "de", "lesson")
    items = [
        _seen("Haus", Outcome.STRONG),
        ExposureItem("Haus", ExposureType.PRODUCED, outcome=Outcome.STRUGGLED),
    ]
    word_state.record_exposures(conn, uid, s.id, "de", items)
    assert _count_exposures(conn, uid) == 2
    st = word_state.get_word_state(conn, uid, "de", "Haus")
    # One review: strongest weight (produced = 3.0), worst outcome (struggled).
    assert (st.weighted_exposures, st.stability, st.due_session) == (3.0, 0, 2)


@needs_db
def test_session_must_belong_to_user_and_language(conn):
    a, b = _make_user(conn), _make_user(conn)
    sa = sessions.start_session(conn, a, "de", "lesson")
    with pytest.raises(ValueError):
        word_state.record_exposures(conn, b, sa.id, "de", [_seen("Haus")])
    with pytest.raises(ValueError):
        word_state.record_exposures(conn, a, sa.id, "es", [_seen("casa")])
    with pytest.raises(ValueError):
        word_state.record_exposures(conn, a, -1, "de", [_seen("Haus")])
    assert _count_exposures(conn, a) == 0


@needs_db
def test_user_isolation(conn):
    a, b = _make_user(conn), _make_user(conn)
    sa = sessions.start_session(conn, a, "de", "lesson")
    word_state.record_exposures(conn, a, sa.id, "de", [_seen("Haus")])
    assert word_state.get_word_state(conn, b, "de", "Haus") is None
    sb = sessions.start_session(conn, b, "de", "lesson")
    word_state.record_exposures(conn, b, sb.id, "de", [_seen("Haus", Outcome.STRONG)])
    assert word_state.get_word_state(conn, a, "de", "Haus").stability == 0
    assert word_state.get_word_state(conn, b, "de", "Haus").stability == 1
