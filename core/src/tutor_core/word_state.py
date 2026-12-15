"""Record exposures in a session and keep each word's schedule state in Postgres.

The scheduling math lives in ``scheduler.py``; this module only loads, calls and
saves. Every function takes an open psycopg connection and only touches the
given user's rows. Callers own the transaction (commit or rollback).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

import psycopg

from tutor_core.exposures import ExposureType, exposure_weight
from tutor_core.guesses import get_or_create_lemma
from tutor_core.profiles import _canonical_code
from tutor_core.scheduler import Outcome, WordState, WordStatus, review

# Worst first: when a lemma appears twice, the worst outcome wins.
_OUTCOME_RANK = {Outcome.STRUGGLED: 0, Outcome.NORMAL: 1, Outcome.STRONG: 2}


@dataclass(frozen=True)
class ExposureItem:
    lemma: str
    type: ExposureType
    correct: bool | None = None
    outcome: Outcome = Outcome.NORMAL


def _load_state(conn: psycopg.Connection, user_id: UUID, lemma_id: int) -> WordState | None:
    row = conn.execute(
        "select weighted_exposures, stability, due_session, status"
        " from public.word_state where user_id = %s and lemma_id = %s",
        (user_id, lemma_id),
    ).fetchone()
    if row is None:
        return None
    return WordState(float(row[0]), row[1], row[2], WordStatus(row[3]))


def get_word_state(
    conn: psycopg.Connection, user_id: UUID, language: str, lemma: str
) -> WordState | None:
    """Return the user's stored state for a lemma, or None if there is none."""
    canonical = _canonical_code(language)
    row = conn.execute(
        "select ws.weighted_exposures, ws.stability, ws.due_session, ws.status"
        " from public.word_state ws join public.lemmas l on l.id = ws.lemma_id"
        " where ws.user_id = %s and l.language = %s and l.lemma = %s",
        (user_id, canonical, lemma),
    ).fetchone()
    if row is None:
        return None
    return WordState(float(row[0]), row[1], row[2], WordStatus(row[3]))


def record_exposures(
    conn: psycopg.Connection,
    user_id: UUID,
    session_id: int,
    language: str,
    items: Iterable[ExposureItem],
) -> None:
    """Save each exposure and review each distinct lemma once for this session.

    A lemma that appears several times is reviewed once, with the strongest
    weight and the worst outcome. Every exposure row is still saved.
    Raises ValueError if the session is not the user's session for the language.
    """
    canonical = _canonical_code(language)
    items = list(items)
    # Validate before any SQL write.
    parsed = [(i.lemma, ExposureType(i.type), i.correct, Outcome(i.outcome), i) for i in items]
    row = conn.execute(
        "select number from public.sessions"
        " where id = %s and user_id = %s and target_language = %s",
        (session_id, user_id, canonical),
    ).fetchone()
    if row is None:
        raise ValueError(f"No session {session_id} for this user and language")
    session_number = row[0]

    # lemma -> (lemma_id, strongest weight, worst outcome), in first-seen order.
    merged: dict[str, tuple[int, float, Outcome]] = {}
    for lemma, type_, correct, outcome, _ in parsed:
        weight = exposure_weight(type_, correct)
        lemma_id = (
            merged[lemma][0] if lemma in merged else get_or_create_lemma(conn, canonical, lemma)
        )
        conn.execute(
            "insert into public.exposures (user_id, lemma_id, session_id, type, correct)"
            " values (%s, %s, %s, %s, %s)",
            (user_id, lemma_id, session_id, type_.value, correct),
        )
        if lemma in merged:
            _, old_weight, old_outcome = merged[lemma]
            weight = max(weight, old_weight)
            if _OUTCOME_RANK[old_outcome] < _OUTCOME_RANK[outcome]:
                outcome = old_outcome
        merged[lemma] = (lemma_id, weight, outcome)

    for lemma_id, weight, outcome in merged.values():
        state = _load_state(conn, user_id, lemma_id) or WordState.new()
        new = review(state, session_number, outcome, weight)
        conn.execute(
            "insert into public.word_state"
            " (user_id, lemma_id, weighted_exposures, stability, due_session, status)"
            " values (%s, %s, %s, %s, %s, %s)"
            " on conflict (user_id, lemma_id) do update set"
            " weighted_exposures = excluded.weighted_exposures,"
            " stability = excluded.stability, due_session = excluded.due_session,"
            " status = excluded.status, updated_at = now()",
            (
                user_id,
                lemma_id,
                new.weighted_exposures,
                new.stability,
                new.due_session,
                new.status.value,
            ),
        )
