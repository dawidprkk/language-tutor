"""List every word a student has met in a language, with counts and filters.

Takes an open psycopg connection and only reads the given user's rows.
"""

from dataclasses import dataclass
from uuid import UUID

import psycopg

from tutor_core.exposures import LEARNED_THRESHOLD
from tutor_core.profiles import _canonical_code
from tutor_core.scheduler import WordStatus

DUE_SOON_SESSIONS = 1
STRUGGLING_WRONG_GUESSES = 2
ALMOST_LEARNED_SHARE = 0.8

FILTERS = ("due_soon", "struggling", "almost_learned")


@dataclass(frozen=True)
class WordInfo:
    lemma: str
    exposure_count: int
    weighted_exposures: float
    status: WordStatus
    due_session: int | None
    sessions_until_due: int | None
    wrong_guesses: int
    timeline: list[int]


_SQL = """
select l.lemma, ws.weighted_exposures, ws.status, ws.due_session,
  (select count(*) from public.exposures e
     where e.user_id = ws.user_id and e.lemma_id = ws.lemma_id),
  (select count(*) from public.guesses g
     where g.user_id = ws.user_id and g.lemma_id = ws.lemma_id and g.verdict = 'wrong'),
  coalesce((select array_agg(distinct s.number order by s.number)
     from public.exposures e join public.sessions s on s.id = e.session_id
     where e.user_id = ws.user_id and e.lemma_id = ws.lemma_id), '{}')
from public.word_state ws join public.lemmas l on l.id = ws.lemma_id
where ws.user_id = %s and l.language = %s
order by l.lemma
"""


def _matches(word: WordInfo, filter: str) -> bool:
    if filter == "due_soon":
        return word.sessions_until_due is not None and word.sessions_until_due <= DUE_SOON_SESSIONS
    if filter == "struggling":
        return word.wrong_guesses >= STRUGGLING_WRONG_GUESSES
    return (
        word.status == WordStatus.LEARNING
        and word.weighted_exposures >= ALMOST_LEARNED_SHARE * LEARNED_THRESHOLD
    )


def list_words(
    conn: psycopg.Connection, user_id: UUID, language: str, filter: str | None = None
) -> list[WordInfo]:
    """Return the user's words in a language, sorted by lemma.

    Raises ValueError for an unknown language or filter.
    """
    canonical = _canonical_code(language)
    if filter is not None and filter not in FILTERS:
        raise ValueError(f"Unknown filter: {filter!r}")
    latest = conn.execute(
        "select max(number) from public.sessions where user_id = %s and target_language = %s",
        (user_id, canonical),
    ).fetchone()[0]
    words = []
    for lemma, weighted, status, due, count, wrong, timeline in conn.execute(
        _SQL, (user_id, canonical)
    ).fetchall():
        until = due - latest if due is not None and latest is not None else None
        words.append(
            WordInfo(
                lemma, count, float(weighted), WordStatus(status), due, until, wrong, list(timeline)
            )
        )
    if filter is not None:
        words = [w for w in words if _matches(w, filter)]
    return words
