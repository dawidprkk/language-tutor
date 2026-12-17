"""Save a finished placement test and set the student's level from it.

The caller owns the outer transaction; this function wraps its writes in a
nested transaction so either both rows are saved or neither.
"""

from collections.abc import Sequence
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from tutor_core.levels import Level, parse_level
from tutor_core.placement import Answer, is_finished, placement_result
from tutor_core.profiles import _canonical_code, save_enrollment


def _parse_answers(answers: Sequence[dict[str, Any]]) -> list[Answer]:
    parsed: list[Answer] = []
    for index, entry in enumerate(answers):
        if not isinstance(entry, dict) or "level" not in entry or "correct" not in entry:
            raise ValueError(f"answer {index} needs 'level' and 'correct'")
        if not isinstance(entry["level"], str):
            raise ValueError(f"answer {index} has an invalid level")
        if not isinstance(entry["correct"], bool):
            raise ValueError(f"answer {index} has an invalid 'correct'")
        parsed.append(Answer(parse_level(entry["level"]), entry["correct"]))
    return parsed


def save_placement_result(
    conn: psycopg.Connection,
    user_id: UUID,
    language: str,
    answers: Sequence[dict[str, Any]],
) -> Level:
    """Save a finished test and set the enrollment level (source 'test').

    Each answer needs `level` and `correct`; other fields (text, question,
    options, answer) are stored as they are. Raises ValueError for an unknown
    language, a bad answer or an unfinished test, and then saves nothing.
    """
    canonical = _canonical_code(language)
    parsed = _parse_answers(answers)
    if not is_finished(parsed):
        raise ValueError("placement test is not finished")
    level = placement_result(parsed)
    with conn.transaction():
        conn.execute(
            "insert into public.placement_results"
            " (user_id, target_language, answers, result_level) values (%s, %s, %s, %s)",
            (user_id, canonical, Jsonb(list(answers)), level.value),
        )
        save_enrollment(conn, user_id, canonical, level, "test")
    return level
