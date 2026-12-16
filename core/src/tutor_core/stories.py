"""Built-in beginner micro-stories, one per language.

A placeholder until LLM generation exists. All stories live in data/stories.json.
"""

import json
from dataclasses import dataclass, field
from functools import cache
from importlib import resources

from tutor_core.languages import find_language
from tutor_core.levels import Level, parse_level


@dataclass(frozen=True)
class Story:
    id: str
    language: str
    title: str
    level: Level
    body: str
    translations: dict[str, str]  # lemma -> English
    names: list[str] = field(default_factory=list)  # character names, not vocabulary

    def translate(self, lemma: str) -> str | None:
        """English translation for a lemma (case-insensitive), or None if unknown."""
        wanted = lemma.casefold()
        for key, english in self.translations.items():
            if key.casefold() == wanted:
                return english
        return None


@cache
def _load() -> dict[str, Story]:
    text = resources.files("tutor_core").joinpath("data/stories.json").read_text("utf-8")
    stories = [
        Story(
            id=item["id"],
            language=item["language"],
            title=item["title"],
            level=parse_level(item["level"]),
            body=item["body"],
            translations=item["translations"],
            names=item["names"],
        )
        for item in json.loads(text)
    ]
    return {story.language: story for story in stories}


def get_story(language_code: str) -> Story:
    """Return the built-in story for a language code (case-insensitive).

    Raises ValueError for unknown codes.
    """
    language = find_language(language_code)
    if language is None:
        raise ValueError(f"unknown language: {language_code!r}")
    return _load()[language.code]
