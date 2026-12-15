import os
import uuid
from unittest.mock import MagicMock

import psycopg
import pytest

from tutor_core import sessions

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


def test_bad_input_rejected_before_sql():
    conn = MagicMock()
    uid = uuid.uuid4()
    with pytest.raises(ValueError):
        sessions.start_session(conn, uid, "xx", "lesson")
    with pytest.raises(ValueError):
        sessions.start_session(conn, uid, "de", "party")
    with pytest.raises(ValueError):
        sessions.list_sessions(conn, uid, "xx")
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
def test_numbering_per_user_and_language(conn):
    a, b = _make_user(conn), _make_user(conn)
    assert sessions.start_session(conn, a, "de", "lesson", "s1").number == 1
    assert sessions.start_session(conn, a, "de", "conversation").number == 2
    assert sessions.start_session(conn, a, "pt-br", "lesson").number == 1
    assert sessions.start_session(conn, b, "de", "lesson").number == 1
    s = sessions.start_session(conn, a, "de", "lesson", "s2")
    assert (s.number, s.language, s.story_id, s.ended_at) == (3, "de", "s2", None)


@needs_db
def test_end_session(conn):
    uid = _make_user(conn)
    s = sessions.start_session(conn, uid, "de", "lesson")
    ended = sessions.end_session(conn, uid, s.id)
    assert ended.ended_at is not None
    with pytest.raises(ValueError):
        sessions.end_session(conn, uid, s.id)
    with pytest.raises(ValueError):
        sessions.end_session(conn, uid, -1)


@needs_db
def test_user_isolation(conn):
    a, b = _make_user(conn), _make_user(conn)
    s = sessions.start_session(conn, a, "de", "lesson")
    with pytest.raises(ValueError):
        sessions.end_session(conn, b, s.id)
    assert sessions.list_sessions(conn, b) == []
    assert [x.id for x in sessions.list_sessions(conn, a)] == [s.id]


@needs_db
def test_list_newest_first_and_filter(conn):
    uid = _make_user(conn)
    s1 = sessions.start_session(conn, uid, "de", "lesson")
    s2 = sessions.start_session(conn, uid, "de", "lesson")
    s3 = sessions.start_session(conn, uid, "pl", "lesson")
    assert [x.id for x in sessions.list_sessions(conn, uid)] == [s3.id, s2.id, s1.id]
    assert [x.id for x in sessions.list_sessions(conn, uid, "de")] == [s2.id, s1.id]
