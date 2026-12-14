import os
import uuid
from unittest.mock import MagicMock

import psycopg
import pytest

from tutor_core import profiles
from tutor_core.levels import Level

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


def test_connect_without_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        profiles.connect()


def test_set_native_language_rejects_unknown_code():
    conn = MagicMock()
    with pytest.raises(ValueError):
        profiles.set_native_language(conn, uuid.uuid4(), "xx")
    conn.execute.assert_not_called()


@pytest.mark.parametrize(
    ("lang", "level", "source"),
    [("xx", "A1", "manual"), ("de", "Z9", "manual"), ("de", "A1", "guess")],
)
def test_save_enrollment_validates_before_sql(lang, level, source):
    conn = MagicMock()
    with pytest.raises(ValueError):
        profiles.save_enrollment(conn, uuid.uuid4(), lang, level, source)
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
def test_empty_profile_for_new_user(conn):
    uid = _make_user(conn)
    assert profiles.get_profile(conn, uid) == profiles.Profile(uid, None)


@needs_db
def test_native_language_round_trip_canonical(conn):
    uid = _make_user(conn)
    profiles.set_native_language(conn, uid, "pt-br")
    assert profiles.get_profile(conn, uid).native_language == "pt-BR"
    profiles.set_native_language(conn, uid, "en")
    assert profiles.get_profile(conn, uid).native_language == "en"


@needs_db
def test_enrollment_round_trip_and_update(conn):
    uid = _make_user(conn)
    other = _make_user(conn)
    assert profiles.list_enrollments(conn, uid) == []
    profiles.save_enrollment(conn, uid, "PT-br", "a1", "manual")
    profiles.save_enrollment(conn, other, "de", "C1", "test")
    profiles.save_enrollment(conn, uid, "pt-BR", Level.B1, "test")
    assert profiles.list_enrollments(conn, uid) == [
        profiles.Enrollment(uid, "pt-BR", Level.B1, "test")
    ]
