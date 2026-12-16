"""Read and save profiles and enrollments in Postgres.

Every function takes an open psycopg connection and the user id, and only
touches that user's rows. Callers own the transaction (commit or rollback).
"""

import os
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

import psycopg

from tutor_core.languages import find_language
from tutor_core.levels import Level, parse_level

LevelSource = Literal["test", "manual"]
_LEVEL_SOURCES: tuple[str, ...] = ("test", "manual")


@dataclass(frozen=True)
class Profile:
    user_id: UUID
    native_language: str | None = None


@dataclass(frozen=True)
class Enrollment:
    user_id: UUID
    target_language: str
    level: Level
    level_source: LevelSource


def connect() -> psycopg.Connection:
    """Open a connection using DATABASE_URL. Raises RuntimeError when it is unset."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return psycopg.connect(url)


def _canonical_code(code: str) -> str:
    language = find_language(code)
    if language is None:
        raise ValueError(f"unknown language code: {code!r}")
    return language.code


def get_profile(conn: psycopg.Connection, user_id: UUID) -> Profile:
    """Return the user's profile, or an empty one when the user has no row."""
    row = conn.execute(
        "select native_language from public.profiles where id = %s", (user_id,)
    ).fetchone()
    return Profile(user_id=user_id, native_language=row[0] if row else None)


def native_language_name(conn: psycopg.Connection, user_id: UUID) -> str:
    """English name of the user's native language; "English" if unset or unknown."""
    language = find_language(get_profile(conn, user_id).native_language or "en")
    return language.name if language else "English"


def set_native_language(conn: psycopg.Connection, user_id: UUID, code: str) -> Profile:
    """Set the native language, creating the profile row if needed."""
    canonical = _canonical_code(code)
    conn.execute(
        "insert into public.profiles (id, native_language) values (%s, %s)"
        " on conflict (id) do update set native_language = excluded.native_language",
        (user_id, canonical),
    )
    return Profile(user_id=user_id, native_language=canonical)


def list_enrollments(conn: psycopg.Connection, user_id: UUID) -> list[Enrollment]:
    """Return the user's enrollments, ordered by target language."""
    rows = conn.execute(
        "select target_language, level, level_source from public.enrollments"
        " where user_id = %s order by target_language",
        (user_id,),
    ).fetchall()
    return [Enrollment(user_id, lang, Level(level), source) for lang, level, source in rows]


def save_enrollment(
    conn: psycopg.Connection,
    user_id: UUID,
    target_language: str,
    level: str | Level,
    level_source: LevelSource,
) -> Enrollment:
    """Create or update the enrollment for one target language."""
    canonical = _canonical_code(target_language)
    parsed = parse_level(level)
    if level_source not in _LEVEL_SOURCES:
        raise ValueError(f"unknown level source: {level_source!r}")
    conn.execute(
        "insert into public.enrollments (user_id, target_language, level, level_source)"
        " values (%s, %s, %s, %s)"
        " on conflict (user_id, target_language) do update set"
        " level = excluded.level, level_source = excluded.level_source, updated_at = now()",
        (user_id, canonical, parsed.value, level_source),
    )
    return Enrollment(user_id, canonical, parsed, level_source)
