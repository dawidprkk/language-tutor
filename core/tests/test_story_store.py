import os
import uuid
from unittest.mock import MagicMock

import psycopg
import pytest

from tutor_core import story_store
from tutor_core.levels import Level

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")

QUESTIONS = [{"question": "Wer?", "options": ["Anna", "Ben"], "answer_index": 0}]


def test_bad_input_rejected_before_sql():
    conn = MagicMock()
    uid = uuid.uuid4()
    with pytest.raises(ValueError):
        story_store.save_story(conn, uid, "xx", "A1", "t", "b", [], None)
    with pytest.raises(ValueError):
        story_store.save_story(conn, uid, "de", "Z9", "t", "b", [], None)
    with pytest.raises(ValueError):
        story_store.list_saved_stories(conn, uid, "xx")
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
def test_round_trip(conn):
    uid = _make_user(conn)
    saved = story_store.save_story(conn, uid, "pt-br", " a1 ", "Titel", "Text", QUESTIONS, 0.25)
    assert saved.language == "pt-BR"
    assert saved.level == Level.A1
    assert saved.translations == {}
    loaded = story_store.get_saved_story(conn, uid, saved.id)
    assert loaded == saved
    assert loaded.questions == QUESTIONS
    assert loaded.new_word_ratio == 0.25


@needs_db
def test_ordering_and_language_filter(conn):
    uid = _make_user(conn)
    first = story_store.save_story(conn, uid, "de", "A1", "1", "b", [], None)
    second = story_store.save_story(conn, uid, "es", "A2", "2", "b", [], None)
    third = story_store.save_story(conn, uid, "de", "B1", "3", "b", [], None)
    assert [s.id for s in story_store.list_saved_stories(conn, uid)] == [
        third.id,
        second.id,
        first.id,
    ]
    assert [s.id for s in story_store.list_saved_stories(conn, uid, "DE")] == [
        third.id,
        first.id,
    ]


@needs_db
def test_user_isolation(conn):
    a, b = _make_user(conn), _make_user(conn)
    story = story_store.save_story(conn, a, "de", "A1", "t", "b", [], None)
    assert story_store.get_saved_story(conn, b, story.id) is None
    assert story_store.list_saved_stories(conn, b) == []
    with pytest.raises(ValueError):
        story_store.save_translation(conn, b, story.id, "Hund", "dog")
    untouched = story_store.get_saved_story(conn, a, story.id)
    assert untouched is not None and untouched.translations == {}


@needs_db
def test_translation_merge(conn):
    uid = _make_user(conn)
    story = story_store.save_story(conn, uid, "de", "A1", "t", "b", [], None)
    story_store.save_translation(conn, uid, story.id, "Hund", "dog")
    story_store.save_translation(conn, uid, story.id, "Katze", "cat")
    updated = story_store.save_translation(conn, uid, story.id, "Hund", "hound")
    assert updated.translations == {"Hund": "hound", "Katze": "cat"}
    loaded = story_store.get_saved_story(conn, uid, story.id)
    assert loaded is not None and loaded.translations == updated.translations
    with pytest.raises(ValueError):
        story_store.save_translation(conn, uid, uuid.uuid4(), "x", "y")
