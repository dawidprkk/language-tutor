import os
import uuid
from unittest.mock import MagicMock

import psycopg
import pytest

from tutor_core import placement_store as ps
from tutor_core.levels import Level

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


def _item(level: Level = Level.A1, kind: str = "choice") -> ps.PlacementItem:
    if kind == "choice":
        q = ps.PlacementItemQuestion(
            "choice", "Wer?", ["Anna", "Ben", "Cem", "Dan"], answer_index=1
        )
    else:
        q = ps.PlacementItemQuestion("open", "Wie heißt du?", model_answer="Ich heiße Anna.")
    return ps.PlacementItem(level, "Anna wohnt in Berlin.", q)


def test_unknown_language_rejected_before_sql():
    conn = MagicMock()
    with pytest.raises(ValueError):
        ps.create_placement_test(conn, uuid.uuid4(), "xx")
    conn.execute.assert_not_called()


@pytest.fixture
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        try:
            yield c
        finally:
            c.rollback()


def _make_user(conn) -> uuid.UUID:
    u = uuid.uuid4()
    conn.execute("insert into auth.users (id, email) values (%s, %s)", (u, f"{u}@example.com"))
    return u


@needs_db
def test_create_and_get(conn):
    uid = _make_user(conn)
    test = ps.create_placement_test(conn, uid, "pt-br")
    assert test.language == "pt-BR"
    assert test.items == []
    assert test.result_level is None
    assert test.finished_at is None
    assert ps.get_placement_test(conn, uid, test.id) == test
    assert ps.get_placement_test(conn, uid, test.id, for_update=True) == test


@needs_db
def test_unknown_language_raises(conn):
    with pytest.raises(ValueError):
        ps.create_placement_test(conn, _make_user(conn), "xx")


@needs_db
def test_other_user_or_unknown_id_not_found(conn):
    owner, other = _make_user(conn), _make_user(conn)
    test = ps.create_placement_test(conn, owner, "de")
    with pytest.raises(ps.PlacementTestNotFoundError):
        ps.get_placement_test(conn, other, test.id)
    with pytest.raises(ps.PlacementTestNotFoundError):
        ps.get_placement_test(conn, owner, uuid.uuid4())
    with pytest.raises(ps.PlacementTestNotFoundError):
        ps.add_placement_items(conn, other, test.id, [_item()])
    with pytest.raises(ps.PlacementTestNotFoundError):
        ps.record_placement_answer(conn, other, test.id, 0, "x", True)


@needs_db
def test_add_items_and_record_answer(conn):
    uid = _make_user(conn)
    test = ps.create_placement_test(conn, uid, "de")
    ps.add_placement_items(conn, uid, test.id, [_item()])
    added = ps.add_placement_items(conn, uid, test.id, [_item(Level.A2, "open")])
    assert [i.level for i in added.items] == [Level.A1, Level.A2]
    assert added.items[0].question.options == ["Anna", "Ben", "Cem", "Dan"]
    assert added.items[0].question.answer_index == 1
    assert added.items[1].question.model_answer == "Ich heiße Anna."
    assert added.items[0].answer is None
    assert added.items[0].correct is None

    done = ps.record_placement_answer(conn, uid, test.id, 1, "Ich heiße Ben.", False)
    assert done.items[1].answer == "Ich heiße Ben."
    assert done.items[1].correct is False
    assert done.items[0].correct is None
    assert ps.get_placement_test(conn, uid, test.id) == done


@needs_db
def test_answer_twice_or_bad_index_raises(conn):
    uid = _make_user(conn)
    test = ps.create_placement_test(conn, uid, "de")
    ps.add_placement_items(conn, uid, test.id, [_item()])
    ps.record_placement_answer(conn, uid, test.id, 0, "Ben", True)
    with pytest.raises(ValueError):
        ps.record_placement_answer(conn, uid, test.id, 0, "Anna", False)
    with pytest.raises(ValueError):
        ps.record_placement_answer(conn, uid, test.id, 1, "Anna", False)
    with pytest.raises(ValueError):
        ps.record_placement_answer(conn, uid, test.id, -1, "Anna", False)


@needs_db
def test_finished_test_cannot_be_written(conn):
    uid = _make_user(conn)
    test = ps.create_placement_test(conn, uid, "de")
    ps.add_placement_items(conn, uid, test.id, [_item()])
    conn.execute(
        "update public.placement_tests set finished_at = now(), result_level = 'A1' where id = %s",
        (test.id,),
    )
    loaded = ps.get_placement_test(conn, uid, test.id)
    assert loaded.finished_at is not None
    assert loaded.result_level == Level.A1
    with pytest.raises(ValueError):
        ps.add_placement_items(conn, uid, test.id, [_item()])
    with pytest.raises(ValueError):
        ps.record_placement_answer(conn, uid, test.id, 0, "Ben", True)
