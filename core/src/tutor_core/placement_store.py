"""Create, load and update a placement test that is in progress, in Postgres.

Every function takes an open psycopg connection and only touches the given
user's rows. Callers own the transaction (commit or rollback). No LLM and no
placement rules here: the flow that combines them lives elsewhere.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from tutor_core.levels import Level
from tutor_core.profiles import _canonical_code


class PlacementTestNotFoundError(LookupError):
    """The test does not exist, or belongs to another student."""


@dataclass(frozen=True)
class PlacementItemQuestion:
    kind: Literal["choice", "open"]
    question: str
    options: list[str] = field(default_factory=list)
    answer_index: int | None = None  # expected answer for "choice"
    model_answer: str | None = None  # expected answer for "open"


@dataclass(frozen=True)
class PlacementItem:
    level: Level
    text: str
    question: PlacementItemQuestion
    answer: str | None = None  # the student's answer, once given
    correct: bool | None = None


@dataclass(frozen=True)
class PlacementTest:
    id: UUID
    language: str
    items: list[PlacementItem]
    result_level: Level | None
    finished_at: datetime | None


_COLUMNS = "id, target_language, items, result_level, finished_at"


def _item_to_json(item: PlacementItem) -> dict[str, Any]:
    q = item.question
    return {
        "level": item.level.value,
        "text": item.text,
        "question": {
            "kind": q.kind,
            "question": q.question,
            "options": list(q.options),
            "answer_index": q.answer_index,
            "model_answer": q.model_answer,
        },
        "answer": item.answer,
        "correct": item.correct,
    }


def _item_from_json(raw: dict[str, Any]) -> PlacementItem:
    q = raw["question"]
    return PlacementItem(
        level=Level(raw["level"]),
        text=raw["text"],
        question=PlacementItemQuestion(
            kind=q["kind"],
            question=q["question"],
            options=list(q.get("options") or []),
            answer_index=q.get("answer_index"),
            model_answer=q.get("model_answer"),
        ),
        answer=raw.get("answer"),
        correct=raw.get("correct"),
    )


def _from_row(r: tuple) -> PlacementTest:
    level = None if r[3] is None else Level(r[3])
    return PlacementTest(r[0], r[1], [_item_from_json(i) for i in r[2]], level, r[4])


def create_placement_test(conn: psycopg.Connection, user_id: UUID, language: str) -> PlacementTest:
    """Start an empty placement test for the user. Raises ValueError for an unknown language."""
    canonical = _canonical_code(language)
    row = conn.execute(
        f"insert into public.placement_tests (user_id, target_language) values (%s, %s)"
        f" returning {_COLUMNS}",
        (user_id, canonical),
    ).fetchone()
    assert row is not None
    return _from_row(row)


def get_placement_test(
    conn: psycopg.Connection, user_id: UUID, test_id: UUID, for_update: bool = False
) -> PlacementTest:
    """Return one of the user's tests. Raises PlacementTestNotFoundError if missing or not theirs.

    With `for_update` the row is locked until the transaction ends, so two
    answers at the same time are handled one after the other.
    """
    sql = f"select {_COLUMNS} from public.placement_tests where id = %s and user_id = %s"
    if for_update:
        sql += " for update"
    row = conn.execute(sql, (test_id, user_id)).fetchone()
    if row is None:
        raise PlacementTestNotFoundError(f"No placement test {test_id} for this user")
    return _from_row(row)


def _save_items(
    conn: psycopg.Connection, user_id: UUID, test_id: UUID, items: Sequence[PlacementItem]
) -> PlacementTest:
    row = conn.execute(
        f"update public.placement_tests set items = %s where id = %s and user_id = %s"
        f" returning {_COLUMNS}",
        (Jsonb([_item_to_json(i) for i in items]), test_id, user_id),
    ).fetchone()
    assert row is not None
    return _from_row(row)


def add_placement_items(
    conn: psycopg.Connection, user_id: UUID, test_id: UUID, items: Sequence[PlacementItem]
) -> PlacementTest:
    """Append items to an unfinished test. Raises ValueError if the test is finished."""
    test = get_placement_test(conn, user_id, test_id, for_update=True)
    if test.finished_at is not None:
        raise ValueError("placement test is already finished")
    return _save_items(conn, user_id, test_id, [*test.items, *items])


def record_placement_answer(
    conn: psycopg.Connection,
    user_id: UUID,
    test_id: UUID,
    index: int,
    answer: str,
    correct: bool,
) -> PlacementTest:
    """Record the student's answer to item `index`.

    Raises ValueError if the test is finished, the index is out of range or the
    item already has an answer.
    """
    test = get_placement_test(conn, user_id, test_id, for_update=True)
    if test.finished_at is not None:
        raise ValueError("placement test is already finished")
    if isinstance(index, bool) or not 0 <= index < len(test.items):
        raise ValueError(f"no item {index} in this placement test")
    item = test.items[index]
    if item.correct is not None:
        raise ValueError(f"item {index} is already answered")
    items = list(test.items)
    items[index] = PlacementItem(item.level, item.text, item.question, answer, bool(correct))
    return _save_items(conn, user_id, test_id, items)


def finish_placement_test(
    conn: psycopg.Connection, user_id: UUID, test_id: UUID, result_level: Level
) -> PlacementTest:
    """Mark the test finished with its result level.

    Raises ValueError if it is already finished.
    """
    test = get_placement_test(conn, user_id, test_id, for_update=True)
    if test.finished_at is not None:
        raise ValueError("placement test is already finished")
    row = conn.execute(
        f"update public.placement_tests set result_level = %s, finished_at = now()"
        f" where id = %s and user_id = %s returning {_COLUMNS}",
        (result_level.value, test_id, user_id),
    ).fetchone()
    assert row is not None
    return _from_row(row)


__all__ = [
    "PlacementItem",
    "PlacementItemQuestion",
    "PlacementTest",
    "PlacementTestNotFoundError",
    "add_placement_items",
    "create_placement_test",
    "finish_placement_test",
    "get_placement_test",
    "record_placement_answer",
]
