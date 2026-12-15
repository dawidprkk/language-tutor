"""Start, end and list a student's study sessions in Postgres.

Every function takes an open psycopg connection and only touches the given
user's rows. Callers own the transaction (commit or rollback).
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import psycopg

from tutor_core.profiles import _canonical_code

MODES = ("lesson", "conversation")


@dataclass(frozen=True)
class Session:
    id: int
    user_id: UUID
    language: str
    number: int
    mode: str
    story_id: str | None
    started_at: datetime
    ended_at: datetime | None


_COLUMNS = "id, target_language, number, mode, story_id, started_at, ended_at"


def _from_row(user_id: UUID, r: tuple) -> Session:
    return Session(r[0], user_id, r[1], r[2], r[3], r[4], r[5], r[6])


def start_session(
    conn: psycopg.Connection,
    user_id: UUID,
    language: str,
    mode: str,
    story_id: str | None = None,
) -> Session:
    """Start the user's next session for a language (numbered from 1)."""
    canonical = _canonical_code(language)
    if mode not in MODES:
        raise ValueError(f"Unknown session mode: {mode!r}")
    # Serialize concurrent starts for the same user and language until commit.
    conn.execute(
        "select pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"session:{user_id}:{canonical}",)
    )
    row = conn.execute(
        "insert into public.sessions (user_id, target_language, number, mode, story_id)"
        " select %s, %s, coalesce(max(number), 0) + 1, %s, %s"
        " from public.sessions where user_id = %s and target_language = %s"
        f" returning {_COLUMNS}",
        (user_id, canonical, mode, story_id, user_id, canonical),
    ).fetchone()
    assert row is not None
    return _from_row(user_id, row)


def end_session(conn: psycopg.Connection, user_id: UUID, session_id: int) -> Session:
    """End one of the user's open sessions. Raises ValueError if there is none."""
    row = conn.execute(
        "update public.sessions set ended_at = now()"
        " where id = %s and user_id = %s and ended_at is null"
        f" returning {_COLUMNS}",
        (session_id, user_id),
    ).fetchone()
    if row is None:
        raise ValueError(f"No open session {session_id} for this user")
    return _from_row(user_id, row)


def list_sessions(
    conn: psycopg.Connection, user_id: UUID, language: str | None = None
) -> list[Session]:
    """Return the user's sessions, newest first, optionally for one language."""
    sql = f"select {_COLUMNS} from public.sessions where user_id = %s"
    params: list[object] = [user_id]
    if language is not None:
        sql += " and target_language = %s"
        params.append(_canonical_code(language))
    sql += " order by started_at desc, id desc"
    return [_from_row(user_id, r) for r in conn.execute(sql, params).fetchall()]
