"""Save, load and list a student's generated stories in Postgres.

Every function takes an open psycopg connection and only touches the given
user's rows. Callers own the transaction (commit or rollback).
"""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from tutor_core.levels import Level, parse_level
from tutor_core.profiles import _canonical_code


@dataclass(frozen=True)
class SavedStory:
    id: UUID
    user_id: UUID
    language: str
    level: Level
    title: str
    body: str
    questions: list[dict]
    translations: dict[str, str]
    new_word_ratio: float | None
    created_at: datetime
    names: list[str] = field(default_factory=list)


_COLUMNS = (
    "id, target_language, level, title, body, questions, translations, new_word_ratio,"
    " created_at, names"
)


def _from_row(user_id: UUID, r: tuple) -> SavedStory:
    ratio = None if r[7] is None else float(r[7])
    return SavedStory(r[0], user_id, r[1], Level(r[2]), r[3], r[4], r[5], r[6], ratio, r[8], r[9])


def save_story(
    conn: psycopg.Connection,
    user_id: UUID,
    language: str,
    level: str | Level,
    title: str,
    body: str,
    questions: list[dict],
    new_word_ratio: float | None,
    names: list[str] | None = None,
) -> SavedStory:
    """Store a generated story (with its character names) for the user and return it."""
    canonical = _canonical_code(language)
    parsed = parse_level(str(level))
    row = conn.execute(
        "insert into public.stories"
        " (user_id, target_language, level, title, body, questions, new_word_ratio, names,"
        " created_at)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s, clock_timestamp())"
        f" returning {_COLUMNS}",
        (
            user_id,
            canonical,
            parsed.value,
            title,
            body,
            Jsonb(questions),
            new_word_ratio,
            Jsonb(names or []),
        ),
    ).fetchone()
    assert row is not None
    return _from_row(user_id, row)


def get_saved_story(conn: psycopg.Connection, user_id: UUID, story_id: UUID) -> SavedStory | None:
    """Return one of the user's stories, or None if it is missing or someone else's."""
    row = conn.execute(
        f"select {_COLUMNS} from public.stories where id = %s and user_id = %s",
        (story_id, user_id),
    ).fetchone()
    return None if row is None else _from_row(user_id, row)


def list_saved_stories(
    conn: psycopg.Connection, user_id: UUID, language: str | None = None
) -> list[SavedStory]:
    """Return the user's stories, newest first, optionally for one language."""
    sql = f"select {_COLUMNS} from public.stories where user_id = %s"
    params: list[object] = [user_id]
    if language is not None:
        sql += " and target_language = %s"
        params.append(_canonical_code(language))
    sql += " order by created_at desc, id desc"
    return [_from_row(user_id, r) for r in conn.execute(sql, params).fetchall()]


def save_translation(
    conn: psycopg.Connection, user_id: UUID, story_id: UUID, lemma: str, translation: str
) -> SavedStory:
    """Merge one lemma translation into the story. Raises ValueError if not found."""
    row = conn.execute(
        "update public.stories set translations = translations || %s"
        " where id = %s and user_id = %s"
        f" returning {_COLUMNS}",
        (Jsonb({lemma: translation}), story_id, user_id),
    ).fetchone()
    if row is None:
        raise ValueError(f"No story {story_id} for this user")
    return _from_row(user_id, row)
