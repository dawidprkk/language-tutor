"""Tests for daily limits. Database tests need DATABASE_URL."""

import os
import threading
import uuid

import psycopg
import pytest

from tutor_core.guesses import save_guess
from tutor_core.limits import (
    GUESSES_PER_DAY,
    STORIES_PER_DAY,
    TALKS_PER_DAY,
    DailyLimitError,
    LimitConfigError,
    check_guess_limit,
    check_story_limit,
    check_talk_limit,
    get_limit,
)
from tutor_core.talks import make_brief, save_talk

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")

INSERT_STORY = (
    "insert into public.stories (user_id, target_language, level, title, body)"
    " values (%s, 'de', 'A1', 't', 'b') returning id"
)


def test_defaults(monkeypatch):
    for name in ("STORIES_PER_DAY", "GUESSES_PER_DAY", "TALKS_PER_DAY"):
        monkeypatch.delenv(name, raising=False)
    assert (STORIES_PER_DAY, GUESSES_PER_DAY, TALKS_PER_DAY) == (5, 50, 1)
    assert get_limit("STORIES_PER_DAY") == 5
    assert get_limit("GUESSES_PER_DAY") == 50
    assert get_limit("TALKS_PER_DAY") == 1


def test_placement_limit_default_and_override(monkeypatch):
    monkeypatch.delenv("PLACEMENT_TESTS_PER_DAY", raising=False)
    assert get_limit("PLACEMENT_TESTS_PER_DAY") == 2
    monkeypatch.setenv("PLACEMENT_TESTS_PER_DAY", "4")
    assert get_limit("PLACEMENT_TESTS_PER_DAY") == 4


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("TALKS_PER_DAY", "3")
    monkeypatch.setenv("STORIES_PER_DAY", "0")
    monkeypatch.setenv("GUESSES_PER_DAY", "")
    assert get_limit("TALKS_PER_DAY") == 3
    assert get_limit("STORIES_PER_DAY") == 0
    assert get_limit("GUESSES_PER_DAY") == 50


@pytest.mark.parametrize("bad", ["abc", "-1", "1.5", "2 3"])
def test_bad_env_raises(monkeypatch, bad):
    monkeypatch.setenv("STORIES_PER_DAY", bad)
    with pytest.raises(LimitConfigError, match="STORIES_PER_DAY"):
        get_limit("STORIES_PER_DAY")


def test_config_error_is_not_a_value_error():
    assert issubclass(LimitConfigError, RuntimeError)
    assert not issubclass(LimitConfigError, ValueError)


def test_error_carries_details():
    err = DailyLimitError("STORIES_PER_DAY", 5)
    assert err.limit_name == "STORIES_PER_DAY"
    assert err.allowed == 5


@pytest.fixture
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        try:
            yield c
        finally:
            c.rollback()


def _make_user(conn) -> uuid.UUID:
    uid = uuid.uuid4()
    conn.execute("insert into auth.users (id, email) values (%s, %s)", (uid, f"{uid}@example.com"))
    return uid


def _add_stories(conn, uid, n: int) -> None:
    for _ in range(n):
        conn.execute(INSERT_STORY, (uid,))


@needs_db
def test_story_limit_under_passes_and_at_limit_raises(conn, monkeypatch):
    monkeypatch.setenv("STORIES_PER_DAY", "2")
    uid = _make_user(conn)
    _add_stories(conn, uid, 1)
    check_story_limit(conn, uid)
    _add_stories(conn, uid, 1)
    with pytest.raises(DailyLimitError) as exc:
        check_story_limit(conn, uid)
    assert exc.value.limit_name == "STORIES_PER_DAY"
    assert exc.value.allowed == 2


@needs_db
def test_env_changes_story_limit(conn, monkeypatch):
    uid = _make_user(conn)
    _add_stories(conn, uid, 1)
    monkeypatch.setenv("STORIES_PER_DAY", "1")
    with pytest.raises(DailyLimitError):
        check_story_limit(conn, uid)
    monkeypatch.setenv("STORIES_PER_DAY", "2")
    check_story_limit(conn, uid)


@needs_db
def test_guess_limit(conn, monkeypatch):
    monkeypatch.setenv("GUESSES_PER_DAY", "2")
    uid = _make_user(conn)
    save_guess(conn, uid, "de", "haus", "s1", 0, "house", "right")
    check_guess_limit(conn, uid)
    save_guess(conn, uid, "de", "haus", "s1", 1, "home", "right")
    with pytest.raises(DailyLimitError) as exc:
        check_guess_limit(conn, uid)
    assert exc.value.limit_name == "GUESSES_PER_DAY"
    assert exc.value.allowed == 2


@needs_db
def test_talk_limit_and_save_talk(conn, monkeypatch):
    monkeypatch.delenv("TALKS_PER_DAY", raising=False)
    uid = _make_user(conn)
    other = _make_user(conn)
    check_talk_limit(conn, uid)
    save_talk(conn, other, make_brief("de", "A1"))
    check_talk_limit(conn, uid)
    save_talk(conn, uid, make_brief("pl", "B1"))
    rows = conn.execute(
        "select target_language, level from public.talks where user_id = %s", (uid,)
    ).fetchall()
    assert rows == [("pl", "B1")]
    with pytest.raises(DailyLimitError) as exc:
        check_talk_limit(conn, uid)
    assert exc.value.limit_name == "TALKS_PER_DAY"
    assert exc.value.allowed == 1


@needs_db
def test_talk_from_yesterday_does_not_count(conn, monkeypatch):
    monkeypatch.delenv("TALKS_PER_DAY", raising=False)
    uid = _make_user(conn)
    save_talk(conn, uid, make_brief("de", "A1"))
    conn.execute(
        "update public.talks set created_at = now() - interval '2 days' where user_id = %s",
        (uid,),
    )
    check_talk_limit(conn, uid)


@needs_db
def test_yesterday_and_other_users_do_not_count(conn, monkeypatch):
    monkeypatch.setenv("STORIES_PER_DAY", "1")
    monkeypatch.setenv("GUESSES_PER_DAY", "1")
    uid = _make_user(conn)
    other = _make_user(conn)
    _add_stories(conn, other, 3)
    save_guess(conn, other, "de", "haus", "s1", 0, "house", "right")
    row = conn.execute(INSERT_STORY, (uid,)).fetchone()
    save_guess(conn, uid, "de", "haus", "s1", 0, "house", "right")
    conn.execute(
        "update public.stories set created_at = now() - interval '2 days' where id = %s",
        (row[0],),
    )
    conn.execute(
        "update public.guesses set created_at = now() - interval '2 days' where user_id = %s",
        (uid,),
    )
    check_story_limit(conn, uid)
    check_guess_limit(conn, uid)


@needs_db
def test_concurrent_checks_cannot_both_pass(monkeypatch):
    monkeypatch.setenv("STORIES_PER_DAY", "2")
    url = os.environ["DATABASE_URL"]
    setup = psycopg.connect(url, autocommit=True)
    uid = _make_user(setup)
    setup.execute(INSERT_STORY, (uid,))

    a = psycopg.connect(url)
    b = psycopg.connect(url)
    results: dict[str, str] = {}
    a_checked = threading.Event()

    def run_b() -> None:
        try:
            check_story_limit(b, uid)
            results["b"] = "passed"
        except DailyLimitError:
            results["b"] = "limit"
        finally:
            b.rollback()

    try:
        check_story_limit(a, uid)  # one below the limit: passes, holds the lock
        a_checked.set()
        t = threading.Thread(target=run_b)
        t.start()
        t.join(timeout=0.5)
        assert t.is_alive(), "second check should wait for the first transaction"
        a.execute(INSERT_STORY, (uid,))
        a.commit()
        t.join(timeout=10)
        assert results["b"] == "limit"
    finally:
        a.close()
        b.close()
        setup.execute("delete from auth.users where id = %s", (uid,))
        setup.close()
