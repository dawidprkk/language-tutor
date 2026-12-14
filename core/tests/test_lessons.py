import pytest

from tutor_core.languages import LANGUAGES
from tutor_core.lessons import sample_lesson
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
