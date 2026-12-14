"""Row-level security tests for profiles and enrollments. Need DATABASE_URL."""

import json
import os
import uuid

import psycopg
import pytest
from psycopg import errors

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")

INSERT_ENROLLMENT = (
    "insert into enrollments (user_id, target_language, level, level_source)"
    " values (%s, %s, %s, %s)"
)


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


def test_user_reads_and_writes_own_rows(conn):
    uid = _make_user(conn)
    _act_as(conn, uid)
    conn.execute("insert into profiles (id, native_language) values (%s, 'pl')", (uid,))
    conn.execute(INSERT_ENROLLMENT, (uid, "de", "A1", "test"))
    conn.execute("update profiles set native_language = 'en' where id = %s", (uid,))
    conn.execute("update enrollments set level = 'A2' where user_id = %s", (uid,))
    assert conn.execute("select native_language from profiles").fetchall() == [("en",)]
    assert conn.execute("select level from enrollments").fetchall() == [("A2",)]


def test_other_user_cannot_see_or_change_rows(conn):
    a = _make_user(conn)
    b = _make_user(conn)
    _act_as(conn, a)
    conn.execute("insert into profiles (id, native_language) values (%s, 'pl')", (a,))
    conn.execute(INSERT_ENROLLMENT, (a, "de", "A1", "test"))
    conn.execute("reset role")
    _act_as(conn, b)
    assert conn.execute("select * from profiles").fetchall() == []
    assert conn.execute("select * from enrollments").fetchall() == []
    assert conn.execute("update profiles set native_language = 'en'").rowcount == 0
    assert conn.execute("update enrollments set level = 'C1'").rowcount == 0


def test_user_cannot_insert_rows_for_someone_else(conn):
    a = _make_user(conn)
    b = _make_user(conn)
    _act_as(conn, b)
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("insert into profiles (id) values (%s)", (a,))


def test_user_cannot_insert_enrollment_for_someone_else(conn):
    a = _make_user(conn)
    b = _make_user(conn)
    _act_as(conn, b)
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute(INSERT_ENROLLMENT, (a, "de", "A1", "test"))


def test_anon_has_no_access(conn):
    conn.execute("set local role anon")
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("select * from profiles")


def test_invalid_native_language_rejected(conn):
    uid = _make_user(conn)
    _act_as(conn, uid)
    with pytest.raises(errors.CheckViolation):
        conn.execute("insert into profiles (id, native_language) values (%s, 'xx')", (uid,))


@pytest.mark.parametrize(
    ("language", "level", "source"),
    [("xx", "A1", "test"), ("de", "D9", "test"), ("de", "A1", "guess")],
)
def test_invalid_enrollment_values_rejected(conn, language, level, source):
    uid = _make_user(conn)
    _act_as(conn, uid)
    with pytest.raises(errors.CheckViolation):
        conn.execute(INSERT_ENROLLMENT, (uid, language, level, source))
