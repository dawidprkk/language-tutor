import json
import os
import uuid

import psycopg
import pytest

from tutor_core.coverage import MIN_KNOWN_LEMMAS
from tutor_core.languages import LANGUAGES
from tutor_core.lessons import complete_sample_lesson, complete_story_lesson, story_lesson
from tutor_core.levels import Level
from tutor_core.names import name_parts
from tutor_core.stories import get_story
from tutor_core.story_generator import generate_story
from tutor_core.story_plan import StoryWordPlan
from tutor_core.story_store import get_saved_story, save_story

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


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


def _exposure_lemmas(conn, uid) -> set[str]:
    rows = conn.execute(
        "select l.lemma from public.exposures e join public.lemmas l on l.id = e.lemma_id"
        " where e.user_id = %s",
        (uid,),
    ).fetchall()
    return {r[0].lower() for r in rows}


def test_name_parts_splits_multi_word_names():
    assert name_parts(["Dona Maria", "Carla"]) == {"Dona", "Maria", "Carla"}
    assert name_parts([]) == set()


@pytest.mark.parametrize("lang", LANGUAGES, ids=lambda lang: lang.code)
def test_every_sample_story_has_names(lang):
    assert get_story(lang.code).names


@needs_db
@pytest.mark.parametrize("lang", LANGUAGES, ids=lambda lang: lang.code)
def test_sample_lesson_records_no_name(conn, lang):
    uid = _make_user(conn)
    names = get_story(lang.code).names
    result = complete_sample_lesson(conn, uid, lang.code, [])
    recorded = _exposure_lemmas(conn, uid)
    assert result.words_seen == len(recorded) > 0
    assert not recorded & {n.lower() for n in name_parts(names)}


@needs_db
def test_saved_story_names_are_not_recorded_and_roundtrip(conn):
    uid = _make_user(conn)
    body = "Dona Maria sieht das Haus. Maria wohnt dort. Das Haus ist groß."
    sid = save_story(conn, uid, "de", "A1", "Haus", body, [], None, ["Dona Maria"]).id
    assert get_saved_story(conn, uid, sid).names == ["Dona Maria"]
    assert story_lesson(conn, uid, sid).names == ["Dona Maria"]

    result = complete_story_lesson(conn, uid, sid, [])

    recorded = _exposure_lemmas(conn, uid)
    assert "haus" in recorded
    assert not recorded & {"dona", "maria"}
    assert result.words_seen == len(recorded)


@needs_db
def test_word_differing_from_name_only_by_case_is_recorded(conn):
    uid = _make_user(conn)
    sid = save_story(conn, uid, "es", "A1", "Flor", "Rosa ve una rosa.", [], None, ["Rosa"]).id
    complete_story_lesson(conn, uid, sid, [])
    texts = {t.text for t in story_lesson(conn, uid, sid).tokens if t.is_word}
    assert texts >= {"Rosa", "rosa"}
    assert "rosa" in _exposure_lemmas(conn, uid)
    assert "ve" in _exposure_lemmas(conn, uid) or "ver" in _exposure_lemmas(conn, uid)


@needs_db
def test_name_marked_unknown_is_skipped(conn):
    uid = _make_user(conn)
    sid = save_story(conn, uid, "de", "A1", "Haus", "Anna sieht das Haus.", [], None, ["Anna"]).id
    tokens = story_lesson(conn, uid, sid).tokens
    anna = next(i for i, t in enumerate(tokens) if t.text == "Anna")
    haus = next(i for i, t in enumerate(tokens) if t.text == "Haus")

    result = complete_story_lesson(conn, uid, sid, [anna, haus])

    recorded = _exposure_lemmas(conn, uid)
    assert "anna" not in recorded
    assert "haus" in recorded
    assert result.words_seen == len(recorded)


def test_names_in_generated_story_are_returned():
    class P:
        def complete(self, prompt):
            return json.dumps(
                {
                    "title": "t",
                    "body": ("casa " * 25 + "Dona Maria").strip(),
                    "names": ["Dona Maria"],
                    "questions": [
                        {"question": "q", "options": ["a", "b", "c"], "answer_index": 0}
                        for _ in range(3)
                    ],
                }
            )

    known = frozenset({f"filler{i}" for i in range(MIN_KNOWN_LEMMAS)} | {"casa"})
    plan = StoryWordPlan(session_number=2, due_lemmas=[], rare_lemmas=[], known_lemmas=known)
    story = generate_story(P(), "es", Level.A1, plan)
    assert story.names == ["Dona Maria"]
    # "Dona" and "Maria" are not new words, so the check passes with a tight budget.
    assert story.coverage_ok
    assert story.new_word_ratio == 0
