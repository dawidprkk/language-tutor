"""Row-level security tests for lemmas and guesses. Need DATABASE_URL."""

import json
import os
import uuid

import psycopg
import pytest
from psycopg import errors

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")

INSERT_GUESS = (
    "insert into guesses (user_id, lemma_id, story_id, token_index, guess, verdict)"
    " values (%s, %s, 'story-1', 3, 'house', %s)"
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


def _make_lemma(conn) -> int:
    row = conn.execute(
        "insert into lemmas (language, lemma, part_of_speech) values ('de', %s, 'noun')"
        " returning id",
        (f"haus-{uuid.uuid4()}",),
    ).fetchone()
    return row[0]


def _act_as(conn, uid: str) -> None:
    claims = json.dumps({"sub": uid, "role": "authenticated"})
    conn.execute("set local role authenticated")
    conn.execute("select set_config('request.jwt.claims', %s, true)", (claims,))


def test_user_sees_only_own_guesses(conn):
    a = _make_user(conn)
    b = _make_user(conn)
    lemma = _make_lemma(conn)
    _act_as(conn, a)
    conn.execute(INSERT_GUESS, (a, lemma, "right"))
    assert len(conn.execute("select * from guesses").fetchall()) == 1
    conn.execute("reset role")
    _act_as(conn, b)
    assert conn.execute("select * from guesses").fetchall() == []


def test_user_cannot_insert_guess_for_someone_else(conn):
    a = _make_user(conn)
    b = _make_user(conn)
    lemma = _make_lemma(conn)
    _act_as(conn, b)
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute(INSERT_GUESS, (a, lemma, "right"))


def test_bad_verdict_rejected(conn):
    uid = _make_user(conn)
    lemma = _make_lemma(conn)
    _act_as(conn, uid)
    with pytest.raises(errors.CheckViolation):
        conn.execute(INSERT_GUESS, (uid, lemma, "maybe"))


def test_authenticated_reads_lemmas_but_cannot_write(conn):
    uid = _make_user(conn)
    lemma = _make_lemma(conn)
    _act_as(conn, uid)
    assert conn.execute("select id from lemmas where id = %s", (lemma,)).fetchall() == [(lemma,)]
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("insert into lemmas (language, lemma) values ('de', 'x')")


@pytest.mark.parametrize("table", ["lemmas", "guesses"])
def test_anon_has_no_access(conn, table):
    conn.execute("set local role anon")
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute(f"select * from {table}")
