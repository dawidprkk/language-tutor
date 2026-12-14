"""Save and list a student's guesses of word meanings in Postgres.

Every function takes an open psycopg connection. Guess functions only touch
the given user's rows. Callers own the transaction (commit or rollback).
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import psycopg

from tutor_core.judge import Verdict
from tutor_core.profiles import _canonical_code


@dataclass(frozen=True)
class Guess:
    id: int
    user_id: UUID
    language: str
    lemma: str
    story_id: str
    token_index: int
    guess: str
    verdict: Verdict
    explanation: str | None
    created_at: datetime


def get_or_create_lemma(
    conn: psycopg.Connection,
    language: str,
    lemma: str,
    part_of_speech: str | None = None,
) -> int:
    """Return the id of the lemma row, creating it if needed."""
    canonical = _canonical_code(language)
    row = conn.execute(
        "insert into public.lemmas (language, lemma, part_of_speech) values (%s, %s, %s)"
        " on conflict (language, lemma) do update set"
        " part_of_speech = coalesce(public.lemmas.part_of_speech, excluded.part_of_speech)"
        " returning id",
        (canonical, lemma, part_of_speech),
    ).fetchone()
    assert row is not None
    return row[0]


def save_guess(
    conn: psycopg.Connection,
    user_id: UUID,
    language: str,
    lemma: str,
    story_id: str,
    token_index: int,
    guess: str,
    verdict: str | Verdict,
    explanation: str | None = None,
    part_of_speech: str | None = None,
) -> Guess:
    """Save one guess for the user, creating the lemma row if needed."""
    canonical = _canonical_code(language)
    parsed = Verdict(verdict)
    lemma_id = get_or_create_lemma(conn, canonical, lemma, part_of_speech)
    row = conn.execute(
        "insert into public.guesses"
        " (user_id, lemma_id, story_id, token_index, guess, verdict, explanation)"
        " values (%s, %s, %s, %s, %s, %s, %s) returning id, created_at",
        (user_id, lemma_id, story_id, token_index, guess, parsed.value, explanation),
    ).fetchone()
    assert row is not None
    return Guess(
        row[0], user_id, canonical, lemma, story_id, token_index, guess, parsed, explanation, row[1]
    )


def list_guesses(
    conn: psycopg.Connection, user_id: UUID, language: str | None = None
) -> list[Guess]:
    """Return the user's guesses, newest first, optionally for one language."""
    sql = (
        "select g.id, l.language, l.lemma, g.story_id, g.token_index, g.guess,"
        " g.verdict, g.explanation, g.created_at"
        " from public.guesses g join public.lemmas l on l.id = g.lemma_id"
        " where g.user_id = %s"
    )
    params: list[object] = [user_id]
    if language is not None:
        sql += " and l.language = %s"
        params.append(_canonical_code(language))
    sql += " order by g.created_at desc, g.id desc"
    rows = conn.execute(sql, params).fetchall()
    return [
        Guess(r[0], user_id, r[1], r[2], r[3], r[4], r[5], Verdict(r[6]), r[7], r[8]) for r in rows
    ]
