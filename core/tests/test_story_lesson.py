import json
import os
import uuid

import psycopg
import pytest

from tutor_core import profiles, sessions
from tutor_core.exposures import ExposureType
from tutor_core.lessons import create_story_lesson, story_lesson
from tutor_core.levels import Level
from tutor_core.story_generator import StoryGenerationError
from tutor_core.story_store import get_saved_story
from tutor_core.word_state import ExposureItem, record_exposures

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


class FakeProvider:
    def __init__(self, reply):
        self.reply = reply
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return self.reply


def _reply():
    return json.dumps(
        {
            "title": "Mein Haus",
            "body": "Das Haus ist groß. " * 8 + "Anna wohnt dort.",
            "names": ["Anna"],
            "questions": [
                {"question": f"Frage {i}", "options": ["a", "b", "c"], "answer_index": i}
                for i in range(3)
            ],
        }
    )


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
def test_creates_saves_and_returns_lesson(conn):
    uid = _make_user(conn)
    profiles.save_enrollment(conn, uid, "de", "A1", "manual")
    lesson = create_story_lesson(conn, uid, "de", FakeProvider(_reply()))
    assert lesson.title == "Mein Haus"
    assert lesson.language == "de"
    assert lesson.level == Level.A1
    assert len(lesson.questions) == 3
    assert any(t.is_word and t.lemma for t in lesson.tokens)
    assert "".join(t.text + t.whitespace for t in lesson.tokens).startswith("Das Haus")
    saved = get_saved_story(conn, uid, uuid.UUID(lesson.story_id))
    assert saved is not None and saved.title == "Mein Haus"
    assert story_lesson(conn, uid, uuid.UUID(lesson.story_id)) == lesson


@needs_db
def test_due_words_reach_the_prompt(conn):
    uid = _make_user(conn)
    profiles.save_enrollment(conn, uid, "de", "A1", "manual")
    s = sessions.start_session(conn, uid, "de", "lesson")
    record_exposures(conn, uid, s.id, "de", [ExposureItem("apfel", ExposureType.SEEN)])
    sessions.end_session(conn, uid, s.id)
    conn.execute("update public.word_state set due_session = 1 where user_id = %s", (uid,))
    provider = FakeProvider(_reply())
    create_story_lesson(conn, uid, "de", provider)
    assert "apfel" in provider.prompts[0]


@needs_db
def test_not_enrolled_raises(conn):
    uid = _make_user(conn)
    provider = FakeProvider(_reply())
    with pytest.raises(ValueError):
        create_story_lesson(conn, uid, "de", provider)
    assert provider.prompts == []


@needs_db
def test_generation_error_passes_through(conn):
    uid = _make_user(conn)
    profiles.save_enrollment(conn, uid, "de", "A1", "manual")
    with pytest.raises(StoryGenerationError):
        create_story_lesson(conn, uid, "de", FakeProvider("not json"))


@needs_db
def test_other_users_story_cannot_be_loaded(conn):
    a, b = _make_user(conn), _make_user(conn)
    profiles.save_enrollment(conn, a, "de", "A1", "manual")
    lesson = create_story_lesson(conn, a, "de", FakeProvider(_reply()))
    with pytest.raises(ValueError):
        story_lesson(conn, b, uuid.UUID(lesson.story_id))
    with pytest.raises(ValueError):
        story_lesson(conn, a, uuid.uuid4())
