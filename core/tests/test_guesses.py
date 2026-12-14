import os
import uuid
from unittest.mock import MagicMock

import psycopg
import pytest

from tutor_core import guesses
from tutor_core.judge import Verdict

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


def test_unknown_language_rejected_before_sql():
    conn = MagicMock()
    with pytest.raises(ValueError):
        guesses.get_or_create_lemma(conn, "xx", "Haus")
    with pytest.raises(ValueError):
        guesses.save_guess(conn, uuid.uuid4(), "xx", "Haus", "s", 0, "house", "right")
    with pytest.raises(ValueError):
        guesses.list_guesses(conn, uuid.uuid4(), "xx")
    conn.execute.assert_not_called()


def test_unknown_verdict_rejected_before_sql():
    conn = MagicMock()
    with pytest.raises(ValueError):
        guesses.save_guess(conn, uuid.uuid4(), "de", "Haus", "s", 0, "house", "maybe")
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
def test_saving_twice_reuses_lemma(conn):
    uid = _make_user(conn)
    a = guesses.save_guess(conn, uid, "de", "zzlemma", "s1", 1, "house", Verdict.RIGHT, "ok")
    b = guesses.save_guess(conn, uid, "de", "zzlemma", "s1", 2, "home", "close")
    assert a.id != b.id
    n = conn.execute("select count(*) from public.lemmas where lemma = 'zzlemma'").fetchone()[0]
    assert n == 1
    assert guesses.get_or_create_lemma(conn, "de", "zzlemma") == guesses.get_or_create_lemma(
        conn, "de", "zzlemma"
    )


@needs_db
def test_list_is_scoped_newest_first_and_filtered(conn):
    u1, u2 = _make_user(conn), _make_user(conn)
    guesses.save_guess(conn, u1, "de", "Haus", "s", 0, "house", "right")
    guesses.save_guess(conn, u1, "es", "casa", "s", 1, "home", "close")
    guesses.save_guess(conn, u2, "de", "Haus", "s", 0, "dog", "wrong")
    mine = guesses.list_guesses(conn, u1)
    assert [g.guess for g in mine] == ["home", "house"]
    assert all(g.user_id == u1 for g in mine)
    de = guesses.list_guesses(conn, u1, "de")
    assert [g.lemma for g in de] == ["Haus"]
    assert de[0].verdict is Verdict.RIGHT
    assert guesses.list_guesses(conn, u1, "pl") == []
