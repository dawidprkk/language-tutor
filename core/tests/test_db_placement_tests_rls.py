"""Schema and RLS tests for placement_tests. Need DATABASE_URL."""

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


def _make_test(conn, uid: str, language: str = "de", level: str | None = None):
    return conn.execute(
        "insert into placement_tests (user_id, target_language, result_level)"
        " values (%s, %s, %s) returning id",
        (uid, language, level),
    ).fetchone()[0]


def test_owner_can_write_and_defaults_apply(conn):
    uid = _make_user(conn)
    tid = _make_test(conn, uid)
    row = conn.execute(
        "select items, result_level, finished_at from placement_tests where id = %s", (tid,)
    ).fetchone()
    assert row == ([], None, None)
    conn.execute(
        "update placement_tests set items = %s where id = %s",
        (Jsonb([{"level": "A0", "expected": "x"}]), tid),
    )


def test_authenticated_cannot_select_own_row(conn):
    uid = _make_user(conn)
    _make_test(conn, uid)
    _act_as(conn, uid)
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("select id from placement_tests")


def test_authenticated_cannot_insert(conn):
    uid = _make_user(conn)
    _act_as(conn, uid)
    with pytest.raises(errors.InsufficientPrivilege):
        _make_test(conn, uid)


def test_authenticated_cannot_update(conn):
    uid = _make_user(conn)
    tid = _make_test(conn, uid)
    _act_as(conn, uid)
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("update placement_tests set items = '[]' where id = %s", (tid,))


def test_anon_has_no_access(conn):
    uid = _make_user(conn)
    conn.execute("set local role anon")
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("select id from placement_tests")
    conn.rollback()
    conn.execute("set local role anon")
    with pytest.raises(errors.InsufficientPrivilege):
        _make_test(conn, uid)
    conn.rollback()
    conn.execute("set local role anon")
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("update placement_tests set items = '[]'")


def test_invalid_level_rejected(conn):
    uid = _make_user(conn)
    with pytest.raises(errors.CheckViolation):
        _make_test(conn, uid, level="C2")


def test_invalid_target_language_rejected(conn):
    uid = _make_user(conn)
    with pytest.raises(errors.CheckViolation):
        _make_test(conn, uid, language="fr")


def test_deleting_user_deletes_tests(conn):
    uid = _make_user(conn)
    _make_test(conn, uid)
    conn.execute("delete from auth.users where id = %s", (uid,))
    assert conn.execute("select count(*) from placement_tests").fetchone() == (0,)
