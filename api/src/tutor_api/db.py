"""Database connection dependency. Tests override `get_db`."""

from collections.abc import Iterator

import psycopg

from tutor_core.profiles import connect


def get_db() -> Iterator[psycopg.Connection]:
    """One connection per request, closed afterwards. Endpoints commit themselves."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
