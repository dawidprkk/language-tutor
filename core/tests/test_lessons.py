import pytest

from tutor_core.languages import LANGUAGES
from tutor_core.lessons import sample_lesson, sample_word
from tutor_core.stories import get_story


@pytest.mark.parametrize("lang", LANGUAGES, ids=lambda lang: lang.code)
def test_tokens_rebuild_body_exactly(lang):
    lesson = sample_lesson(lang.code)
    rebuilt = "".join(t.text + t.whitespace for t in lesson.tokens)
    assert rebuilt == get_story(lang.code).body
    assert any(t.is_word for t in lesson.tokens)


def test_unknown_language_raises():
    with pytest.raises(ValueError):
        sample_lesson("xx")


@pytest.mark.parametrize("lang", LANGUAGES, ids=lambda lang: lang.code)
def test_sample_word_context_contains_word(lang):
    tokens = sample_lesson(lang.code).tokens
    indexes = [i for i, t in enumerate(tokens) if t.is_word]
    for i in (indexes[0], indexes[len(indexes) // 2], indexes[-1]):
        info = sample_word(lang.code, i)
        assert info.word == tokens[i].text
        assert info.lemma == tokens[i].lemma
        assert info.story_id == get_story(lang.code).id
        assert info.word in info.context
        assert info.context in get_story(lang.code).body
        assert info.translation == get_story(lang.code).translate(info.lemma)


def test_sample_word_unknown_language_raises():
    with pytest.raises(ValueError):
        sample_word("xx", 0)


@pytest.mark.parametrize("index", [-1, 10_000])
def test_sample_word_index_out_of_range_raises(index):
    with pytest.raises(ValueError):
        sample_word("en", index)


def test_sample_word_non_word_raises():
    tokens = sample_lesson("en").tokens
    index = next(i for i, t in enumerate(tokens) if not t.is_word)
    with pytest.raises(ValueError):
        sample_word("en", index)
