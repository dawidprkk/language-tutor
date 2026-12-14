"""Lessons: a story split into tokens the web app can render as clickable words."""

from dataclasses import dataclass

from tutor_core.lemmas import Token, lemmatize
from tutor_core.levels import Level
from tutor_core.stories import get_story


@dataclass(frozen=True)
class Lesson:
    story_id: str
    language: str
    title: str
    level: Level
    tokens: list[Token]


def sample_lesson(language_code: str) -> Lesson:
    """Built-in story for a language as tokens. Unknown codes raise ValueError.

    Joining `text + whitespace` of every token gives back the story body exactly.
    """
    story = get_story(language_code)
    return Lesson(
        story_id=story.id,
        language=story.language,
        title=story.title,
        level=story.level,
        tokens=lemmatize(story.body, story.language),
    )
