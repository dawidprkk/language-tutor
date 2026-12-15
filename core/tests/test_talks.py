from uuid import uuid4

import pytest

from tutor_core import talks
from tutor_core.levels import Level
from tutor_core.profiles import Enrollment
from tutor_core.stories import get_story
from tutor_core.talks import brief_for_user, make_brief, parse_brief


def test_brief_survives_the_trip_through_the_token():
    brief = make_brief("PT-br", "b1")
    assert parse_brief(brief.to_json()) == brief
    assert brief.language.code == "pt-BR"
    assert brief.story == get_story("pt-BR")


@pytest.mark.parametrize(
    "text", ["", "[]", "{}", "null", '{"language": "xx", "level": "A1"}', '{"language": "pl"}']
)
def test_broken_brief_is_a_value_error(text):
    with pytest.raises(ValueError):
        parse_brief(text)


def test_uses_the_students_level_for_this_language(monkeypatch):
    user = uuid4()
    rows = [Enrollment(user, "de", Level.C1, "manual"), Enrollment(user, "pl", Level.B2, "manual")]
    monkeypatch.setattr(talks, "list_enrollments", lambda *_: rows)
    assert brief_for_user(None, user, "pl").level == Level.B2


def test_without_enrollment_uses_the_story_level(monkeypatch):
    monkeypatch.setattr(talks, "list_enrollments", lambda *_: [])
    assert brief_for_user(None, uuid4(), "pl").level == get_story("pl").level
