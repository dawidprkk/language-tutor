import pytest

from tutor_agent.prompts import Level, build_system_prompt
from tutor_core.stories import get_story


def test_prompt_mentions_language_and_level():
    prompt = build_system_prompt("Spanish", Level.A2)
    assert "Spanish" in prompt
    assert "A2" in prompt


@pytest.mark.parametrize("level", list(Level))
def test_every_level_has_a_style(level):
    assert build_system_prompt("German", level)


def test_empty_language_is_rejected():
    with pytest.raises(ValueError):
        build_system_prompt("  ", Level.B1)


def test_a0_prompt_has_its_own_style():
    prompt = build_system_prompt("Polish", Level.A0)
    assert "A0" in prompt
    assert "single words" in prompt


def test_prompt_asks_for_plain_spoken_text():
    assert "no markdown" in build_system_prompt("Polish", Level.A1)


def test_prompt_does_not_echo_correct_sentences():
    assert "already correct, do not repeat it" in build_system_prompt("Polish", Level.A1)


def test_prompt_includes_the_story_the_student_read():
    story = get_story("pl")
    prompt = build_system_prompt("Polish", Level.A1, story)
    assert story.title in prompt and story.body in prompt
