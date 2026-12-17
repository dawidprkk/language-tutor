"""Schema and RLS tests for placement_results. Need DATABASE_URL."""

import json
import os
import uuid

import psycopg
import pytest
from psycopg import errors
from psycopg.types.json import Jsonb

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


def _make_result(conn, uid: str, language: str = "de", level: str = "A1"):
    return conn.execute(
        "insert into placement_results (user_id, target_language, answers, result_level)"
        " values (%s, %s, %s, %s) returning id",
        (uid, language, Jsonb([{"level": "A0", "correct": True}]), level),
    ).fetchone()[0]


def test_user_sees_only_own_results(conn):
    a = _make_user(conn)
    b = _make_user(conn)
    mine = _make_result(conn, a)
    _make_result(conn, b)
    _act_as(conn, a)
    assert conn.execute("select id from placement_results").fetchall() == [(mine,)]


def test_authenticated_cannot_insert(conn):
    uid = _make_user(conn)
    _act_as(conn, uid)
    with pytest.raises(errors.InsufficientPrivilege):
        _make_result(conn, uid)


def test_anon_has_no_access(conn):
    conn.execute("set local role anon")
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("select id from placement_results")


def test_invalid_level_rejected(conn):
    uid = _make_user(conn)
    with pytest.raises(errors.CheckViolation):
        _make_result(conn, uid, level="C2")


def test_invalid_target_language_rejected(conn):
    uid = _make_user(conn)
    with pytest.raises(errors.CheckViolation):
        _make_result(conn, uid, language="fr")


def test_deleting_user_deletes_results(conn):
    uid = _make_user(conn)
    _make_result(conn, uid)
    conn.execute("delete from auth.users where id = %s", (uid,))
    assert conn.execute("select count(*) from placement_results").fetchone() == (0,)
