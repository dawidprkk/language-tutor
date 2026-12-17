"""Daily limits per student for new stories, guesses and talks.

"Today" is the current UTC calendar day. Counts come from the `stories`,
`guesses` and `talks` tables (`created_at`), so there is no extra table.

The constants are defaults. The environment variables `STORIES_PER_DAY`,
`GUESSES_PER_DAY` and `TALKS_PER_DAY` override them (a whole number, 0 or more).
"""

import os
from uuid import UUID

import psycopg

STORIES_PER_DAY = 5
GUESSES_PER_DAY = 50
TALKS_PER_DAY = 1
PLACEMENT_TESTS_PER_DAY = 2


class DailyLimitError(Exception):
    """The student used up a daily limit."""

    def __init__(self, limit_name: str, allowed: int) -> None:
        super().__init__(f"Daily limit reached: {allowed} {limit_name} per day")
        self.limit_name = limit_name
        self.allowed = allowed


class LimitConfigError(RuntimeError):
    """A limit setting is broken. This is a server mistake, not a student mistake.

    It is not a ValueError on purpose: routes turn ValueError into a 422 that
    shows the message (with the setting name) to the student.
    """


def get_limit(name: str) -> int:
    """Return the limit `name` (e.g. "STORIES_PER_DAY"), honoring the env override.

    An unset or empty variable means the default. Anything that is not a whole
    number of 0 or more raises LimitConfigError.
    """
    default = {
        "STORIES_PER_DAY": STORIES_PER_DAY,
        "GUESSES_PER_DAY": GUESSES_PER_DAY,
        "TALKS_PER_DAY": TALKS_PER_DAY,
        "PLACEMENT_TESTS_PER_DAY": PLACEMENT_TESTS_PER_DAY,
    }[name]
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    if not raw.isascii() or not raw.isdigit():
        raise LimitConfigError(f"{name} must be a whole number, 0 or more; got {raw!r}")
    return int(raw)


_TODAY_START = "date_trunc('day', now() at time zone 'utc') at time zone 'utc'"


def _check(conn: psycopg.Connection, user_id: UUID, name: str, table: str) -> None:
    allowed = get_limit(name)
    # Serialize checks for this student and limit until the transaction ends.
    conn.execute(
        "select pg_advisory_xact_lock(hashtextextended(%s, 0))",
        (f"daily-limit:{name}:{user_id}",),
    )
    row = conn.execute(
        f"select count(*) from public.{table} where user_id = %s and created_at >= {_TODAY_START}",
        (user_id,),
    ).fetchone()
    assert row is not None
    if row[0] >= allowed:
        raise DailyLimitError(name, allowed)


def check_story_limit(conn: psycopg.Connection, user_id: UUID) -> None:
    """Raise DailyLimitError if the student already created today's allowed stories.

    Takes a Postgres transaction lock (`pg_advisory_xact_lock`) for this student
    and limit, then counts. The caller must save the new row in the same
    transaction: the lock is held until commit or rollback, so a concurrent
    request waits, then counts the saved row. Without that, two requests could
    both pass.
    """
    _check(conn, user_id, "STORIES_PER_DAY", "stories")


def check_guess_limit(conn: psycopg.Connection, user_id: UUID) -> None:
    """Raise DailyLimitError if the student already made today's allowed guesses.

    Locks the same way as `check_story_limit`: save the guess in the same
    transaction as the check.
    """
    _check(conn, user_id, "GUESSES_PER_DAY", "guesses")


def check_talk_limit(conn: psycopg.Connection, user_id: UUID) -> None:
    """Raise DailyLimitError if the student already started today's allowed talks.

    Locks the same way as `check_story_limit`: save the talk (`save_talk`) in
    the same transaction as the check.
    """
    _check(conn, user_id, "TALKS_PER_DAY", "talks")


def check_placement_limit(conn: psycopg.Connection, user_id: UUID) -> None:
    """Raise DailyLimitError if the student already started today's allowed placement tests.

    Locks the same way as `check_story_limit`: create the test
    (`create_placement_test`) in the same transaction as the check.
    """
    _check(conn, user_id, "PLACEMENT_TESTS_PER_DAY", "placement_tests")
