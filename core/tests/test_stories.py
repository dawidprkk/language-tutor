import json
from importlib import resources

import pytest

from tutor_core.languages import LANGUAGES
from tutor_core.lemmas import lemmatize
from tutor_core.levels import Level, is_beginner, parse_level
from tutor_core.stories import get_story


def _raw() -> list[dict]:
    text = resources.files("tutor_core").joinpath("data/stories.json").read_text("utf-8")
    return json.loads(text)


def test_each_language_has_exactly_one_story():
    codes = [item["language"] for item in _raw()]
    assert sorted(codes) == sorted(lang.code for lang in LANGUAGES)


@pytest.mark.parametrize("lang", LANGUAGES, ids=lambda lang: lang.code)
def test_story_shape(lang):
    story = get_story(lang.code)
    assert story.language == lang.code
    assert 20 <= len(story.body.split()) <= 100
    assert isinstance(story.level, Level)
    assert is_beginner(story.level)
    assert story.title
    assert story.translations
    assert all(en for en in story.translations.values())


def test_raw_levels_parse():
    for item in _raw():
        assert parse_level(item["level"]) in (Level.A0, Level.A1, Level.A2)


def test_lookup_is_case_insensitive():
    assert get_story("PT-br").language == "pt-BR"


@pytest.mark.parametrize("lang", LANGUAGES, ids=lambda lang: lang.code)
def test_translations_cover_every_word_lemma(lang):
    story = get_story(lang.code)
    missing = {
        (t.text, t.lemma)
        for t in lemmatize(story.body, lang.code)
        if t.is_word and story.translate(t.lemma) is None
    }
    assert not missing


@pytest.mark.parametrize("lang", LANGUAGES, ids=lambda lang: lang.code)
def test_story_lemmas_have_no_spaces(lang):
    story = get_story(lang.code)
    assert not [t.lemma for t in lemmatize(story.body, lang.code) if t.is_word and " " in t.lemma]


def test_translate_is_case_insensitive():
    story = get_story("de")
    assert story.translate("hund") == "dog"
    assert story.translate("HUND") == "dog"
    assert story.translate("Hund") == "dog"


def test_translate_unknown_returns_none():
    assert get_story("en").translate("zebra") is None


def test_unknown_language_raises():
    with pytest.raises(ValueError):
        get_story("xx")
