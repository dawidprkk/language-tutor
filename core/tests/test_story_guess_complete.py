import json
import os
import uuid

import psycopg
import pytest

from tutor_core import profiles, sessions
from tutor_core.guesses import list_guesses
from tutor_core.judge import Verdict
from tutor_core.lessons import complete_story_lesson, story_lesson, story_word
from tutor_core.story_store import get_saved_story, save_story
from tutor_core.submit import submit_story_guess
from tutor_core.word_state import get_word_state

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")

BODY = "Das Haus ist groß. Anna wohnt dort."


class FakeProvider:
    def __init__(self, reply="house"):
        self.reply = reply
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return self.reply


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


def _make_story(conn, uid) -> uuid.UUID:
    return save_story(conn, uid, "de", "A1", "Haus", BODY, [], None).id


def _index(conn, uid, sid, text) -> int:
    return next(i for i, t in enumerate(story_lesson(conn, uid, sid).tokens) if t.text == text)


@needs_db
def test_translation_fetched_once_then_cached(conn):
    uid = _make_user(conn)
    sid = _make_story(conn, uid)
    profiles.set_native_language(conn, uid, "pl")
    idx = _index(conn, uid, sid, "Haus")
    provider = FakeProvider("dom\nextra line")

    info = story_word(conn, uid, sid, idx, provider)
    assert info.translation == "dom"
    assert info.context == "Das Haus ist groß."
    assert info.word == "Haus"
    assert len(provider.prompts) == 1
    assert "Polish" in provider.prompts[0]
    assert "German" in provider.prompts[0]
    saved = get_saved_story(conn, uid, sid)
    assert saved.translations[info.lemma] == "dom"

    again = story_word(conn, uid, sid, idx, provider)
    assert again == info
    assert len(provider.prompts) == 1


@needs_db
def test_translation_defaults_to_english(conn):
    uid = _make_user(conn)
    sid = _make_story(conn, uid)
    provider = FakeProvider()
    story_word(conn, uid, sid, _index(conn, uid, sid, "Haus"), provider)
    assert "in English" in provider.prompts[0]


@needs_db
def test_story_word_errors(conn):
    a, b = _make_user(conn), _make_user(conn)
    sid = _make_story(conn, a)
    tokens = story_lesson(conn, a, sid).tokens
    punct = next(i for i, t in enumerate(tokens) if not t.is_word)
    provider = FakeProvider()
    for user, story, idx in [
        (a, uuid.uuid4(), 0),
        (b, sid, 0),
        (a, sid, -1),
        (a, sid, 10**6),
        (a, sid, punct),
    ]:
        with pytest.raises(ValueError):
            story_word(conn, user, story, idx, provider)
    assert provider.prompts == []


@needs_db
def test_empty_translation_reply_raises_and_saves_nothing(conn):
    uid = _make_user(conn)
    sid = _make_story(conn, uid)
    with pytest.raises(ValueError):
        story_word(conn, uid, sid, _index(conn, uid, sid, "Haus"), FakeProvider("  \n"))
    assert get_saved_story(conn, uid, sid).translations == {}


@needs_db
def test_guess_saved_with_story_id(conn):
    uid = _make_user(conn)
    sid = _make_story(conn, uid)
    idx = _index(conn, uid, sid, "Haus")
    provider = FakeProvider("house")
    result = submit_story_guess(conn, uid, sid, idx, "house", provider)
    assert result.verdict == Verdict.RIGHT
    assert result.translation == "house"
    [g] = list_guesses(conn, uid, "de")
    assert (g.story_id, g.token_index, g.guess) == (str(sid), idx, "house")
    # No exposure is recorded by a guess.
    count = conn.execute(
        "select count(*) from public.exposures where user_id = %s", (uid,)
    ).fetchone()[0]
    assert count == 0


@needs_db
def test_guess_errors(conn):
    a, b = _make_user(conn), _make_user(conn)
    sid = _make_story(conn, a)
    provider = FakeProvider()
    for user, story, idx, guess in [
        (a, sid, 0, "  "),
        (a, uuid.uuid4(), 0, "x"),
        (b, sid, 0, "x"),
        (a, sid, 10**6, "x"),
    ]:
        with pytest.raises(ValueError):
            submit_story_guess(conn, user, story, idx, guess, provider)
    assert list_guesses(conn, a, "de") == []


@needs_db
def test_complete_records_session_exposures_and_struggled(conn):
    uid = _make_user(conn)
    sid = _make_story(conn, uid)
    lesson = story_lesson(conn, uid, sid)
    distinct = {t.lemma for t in lesson.tokens if t.is_word}
    idx = _index(conn, uid, sid, "Haus")
    lemma = lesson.tokens[idx].lemma

    result = complete_story_lesson(conn, uid, sid, [idx])

    assert (result.session_number, result.words_seen) == (1, len(distinct))
    [s] = sessions.list_sessions(conn, uid, "de")
    assert (s.mode, s.story_id, s.ended_at is not None) == ("lesson", str(sid), True)
    count = conn.execute(
        "select count(*) from public.exposures where user_id = %s and type = 'seen'", (uid,)
    ).fetchone()[0]
    assert count == len(distinct)
    assert get_word_state(conn, uid, "de", lemma) is not None


@needs_db
def test_complete_errors_write_nothing(conn):
    a, b = _make_user(conn), _make_user(conn)
    sid = _make_story(conn, a)
    punct = next(i for i, t in enumerate(story_lesson(conn, a, sid).tokens) if not t.is_word)
    for user, story, idxs in [
        (a, uuid.uuid4(), []),
        (b, sid, []),
        (a, sid, [-1]),
        (a, sid, [10**6]),
        (a, sid, [punct]),
    ]:
        with pytest.raises(ValueError):
            complete_story_lesson(conn, user, story, idxs)
    assert sessions.list_sessions(conn, a, "de") == []
    assert json.dumps(sessions.list_sessions(conn, b, "de")) == "[]"
