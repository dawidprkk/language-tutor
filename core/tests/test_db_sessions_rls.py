"""Schema and RLS tests for sessions, exposures and word_state. Need DATABASE_URL."""

import json
import os
import uuid

import psycopg
import pytest
from psycopg import errors

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")

SELECTS = [
    "select user_id from sessions",
    "select user_id from exposures",
    "select user_id from word_state",
]


@pytest.fixture
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        try:
            yield c
        finally:
            c.rollback()


def _make_user(conn) -> str:
    uid = str(uuid.uuid4())
    conn.execute(
        "insert into auth.users (id, email) values (%s, %s)",
        (uid, f"{uid}@example.com"),
    )
    return uid


def _act_as(conn, uid: str) -> None:
    claims = json.dumps({"sub": uid, "role": "authenticated"})
    conn.execute("set local role authenticated")
    conn.execute("select set_config('request.jwt.claims', %s, true)", (claims,))


def _make_lemma(conn) -> int:
    return conn.execute(
        "insert into lemmas (language, lemma) values ('de', %s) returning id",
        (uuid.uuid4().hex,),
    ).fetchone()[0]


def _make_session(conn, uid: str, number: int = 1, mode: str = "lesson") -> int:
    return conn.execute(
        "insert into sessions (user_id, target_language, number, mode)"
        " values (%s, 'de', %s, %s) returning id",
        (uid, number, mode),
    ).fetchone()[0]


def _make_exposure(conn, uid: str, lemma_id: int, session_id: int, type_: str = "seen") -> None:
    conn.execute(
        "insert into exposures (user_id, lemma_id, session_id, type) values (%s, %s, %s, %s)",
        (uid, lemma_id, session_id, type_),
    )


def _make_word_state(conn, uid: str, lemma_id: int, status: str = "new") -> None:
    conn.execute(
        "insert into word_state (user_id, lemma_id, status) values (%s, %s, %s)",
        (uid, lemma_id, status),
    )


def _seed(conn, uid: str) -> None:
    lemma_id = _make_lemma(conn)
    session_id = _make_session(conn, uid)
    _make_exposure(conn, uid, lemma_id, session_id)
    _make_word_state(conn, uid, lemma_id)


@pytest.mark.parametrize("select", SELECTS)
def test_user_sees_only_own_rows(conn, select):
    a = _make_user(conn)
    b = _make_user(conn)
    _seed(conn, a)
    _seed(conn, b)
    _act_as(conn, a)
    assert conn.execute(select).fetchall() == [(uuid.UUID(a),)]


def test_authenticated_cannot_insert_sessions(conn):
    uid = _make_user(conn)
    _act_as(conn, uid)
    with pytest.raises(errors.InsufficientPrivilege):
        _make_session(conn, uid)


def test_authenticated_cannot_insert_exposures(conn):
    uid = _make_user(conn)
    lemma_id = _make_lemma(conn)
    session_id = _make_session(conn, uid)
    _act_as(conn, uid)
    with pytest.raises(errors.InsufficientPrivilege):
        _make_exposure(conn, uid, lemma_id, session_id)


def test_authenticated_cannot_insert_word_state(conn):
    uid = _make_user(conn)
    lemma_id = _make_lemma(conn)
    _act_as(conn, uid)
    with pytest.raises(errors.InsufficientPrivilege):
        _make_word_state(conn, uid, lemma_id)


@pytest.mark.parametrize("select", SELECTS)
def test_anon_has_no_access(conn, select):
    conn.execute("set local role anon")
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute(select)


def test_invalid_session_mode_rejected(conn):
    uid = _make_user(conn)
    with pytest.raises(errors.CheckViolation):
        _make_session(conn, uid, mode="exam")


def test_invalid_exposure_type_rejected(conn):
    uid = _make_user(conn)
    lemma_id = _make_lemma(conn)
    session_id = _make_session(conn, uid)
    with pytest.raises(errors.CheckViolation):
        _make_exposure(conn, uid, lemma_id, session_id, type_="dreamed")


def test_invalid_word_state_status_rejected(conn):
    uid = _make_user(conn)
    lemma_id = _make_lemma(conn)
    with pytest.raises(errors.CheckViolation):
        _make_word_state(conn, uid, lemma_id, status="mastered")


def test_duplicate_session_number_rejected(conn):
    uid = _make_user(conn)
    _make_session(conn, uid, number=1)
    with pytest.raises(errors.UniqueViolation):
        _make_session(conn, uid, number=1, mode="conversation")


def test_same_session_number_allowed_for_other_user(conn):
    a = _make_user(conn)
    b = _make_user(conn)
    _make_session(conn, a, number=1)
    _make_session(conn, b, number=1)
