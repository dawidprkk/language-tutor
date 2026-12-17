"""Schema and RLS tests for talks. Need DATABASE_URL."""

import json
import os
import uuid

import psycopg
import pytest
from psycopg import errors

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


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


def _make_talk(conn, uid: str, language: str = "de", level: str = "A1"):
    return conn.execute(
        "insert into talks (user_id, target_language, level) values (%s, %s, %s) returning id",
        (uid, language, level),
    ).fetchone()[0]


def test_user_sees_only_own_talks(conn):
    a = _make_user(conn)
    b = _make_user(conn)
    talk_a = _make_talk(conn, a)
    _make_talk(conn, b)
    _act_as(conn, a)
    assert conn.execute("select id from talks").fetchall() == [(talk_a,)]


def test_authenticated_cannot_insert(conn):
    uid = _make_user(conn)
    _act_as(conn, uid)
    with pytest.raises(errors.InsufficientPrivilege):
        _make_talk(conn, uid)


def test_anon_has_no_access(conn):
    conn.execute("set local role anon")
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("select id from talks")


def test_invalid_level_rejected(conn):
    uid = _make_user(conn)
    with pytest.raises(errors.CheckViolation):
        _make_talk(conn, uid, level="C2")


def test_invalid_target_language_rejected(conn):
    uid = _make_user(conn)
    with pytest.raises(errors.CheckViolation):
        _make_talk(conn, uid, language="fr")


def test_created_at_defaults(conn):
    uid = _make_user(conn)
    talk_id = _make_talk(conn, uid)
    row = conn.execute("select created_at is not null from talks where id = %s", (talk_id,))
    assert row.fetchone() == (True,)
