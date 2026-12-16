"""Pick the words the next story should include for a student.

Takes an open psycopg connection and only reads the given user's rows.
"""

from dataclasses import dataclass
from uuid import UUID

import psycopg

from tutor_core.profiles import _canonical_code

MAX_DUE_WORDS = 8
MAX_RARE_WORDS = 4


@dataclass(frozen=True)
class StoryWordPlan:
    session_number: int
    due_lemmas: list[str]
    rare_lemmas: list[str]
    known_lemmas: frozenset[str]


_SQL = """
select l.lemma, ws.status, ws.due_session, ws.weighted_exposures
from public.word_state ws join public.lemmas l on l.id = ws.lemma_id
where ws.user_id = %s and l.language = %s
"""


def plan_story_words(conn: psycopg.Connection, user_id: UUID, language: str) -> StoryWordPlan:
    """Return the due and rare words for the next story, and every word met.

    Raises ValueError for an unknown language.
    """
    canonical = _canonical_code(language)
    latest = conn.execute(
        "select max(number) from public.sessions where user_id = %s and target_language = %s",
        (user_id, canonical),
    ).fetchone()[0]
    session_number = (latest or 0) + 1
    rows = conn.execute(_SQL, (user_id, canonical)).fetchall()

    due = sorted(
        (r for r in rows if r[2] is not None and r[2] <= session_number),
        key=lambda r: (r[2], r[0]),
    )
    rare = sorted(
        (r for r in rows if r[1] == "learning" and (r[2] is None or r[2] > session_number)),
        key=lambda r: (float(r[3]), r[0]),
    )
    return StoryWordPlan(
        session_number=session_number,
        due_lemmas=[r[0] for r in due[:MAX_DUE_WORDS]],
        rare_lemmas=[r[0] for r in rare[:MAX_RARE_WORDS]],
        known_lemmas=frozenset(r[0] for r in rows),
    )
