"""Talks: a live voice conversation with the tutor about the sample story.

The API writes a `TalkBrief` into the LiveKit token, and the voice agent reads it.
"""

import json
from dataclasses import dataclass
from uuid import UUID

import psycopg

from tutor_core.languages import Language, find_language
from tutor_core.levels import Level, parse_level
from tutor_core.profiles import list_enrollments
from tutor_core.stories import Story, get_story

# The name the voice agent registers with, and the API asks for.
TALK_AGENT_NAME = "tutor"
# The agent ends every talk after this time, because each minute costs credits.
TALK_LIMIT_SECONDS = 5 * 60


@dataclass(frozen=True)
class TalkBrief:
    """What the tutor must know before a talk."""

    language: Language
    level: Level

    @property
    def story(self) -> Story:
        return get_story(self.language.code)

    def to_json(self) -> str:
        return json.dumps({"language": self.language.code, "level": self.level.value})


def make_brief(language_code: str, level: str | Level) -> TalkBrief:
    """Raises ValueError for an unknown language or level."""
    language = find_language(language_code)
    if language is None:
        raise ValueError(f"unknown language: {language_code!r}")
    return TalkBrief(language, parse_level(level))


def parse_brief(text: str) -> TalkBrief:
    """Read a brief written by `TalkBrief.to_json`. Raises ValueError if it is broken."""
    try:
        data = json.loads(text)
        return make_brief(data["language"], data["level"])
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"broken talk brief: {text!r}") from exc


def save_talk(conn: psycopg.Connection, user_id: UUID, brief: TalkBrief) -> None:
    """Record a started talk. The caller commits."""
    conn.execute(
        "insert into public.talks (user_id, target_language, level) values (%s, %s, %s)",
        (user_id, brief.language.code, brief.level.value),
    )


def brief_for_user(conn: psycopg.Connection, user_id: UUID, language_code: str) -> TalkBrief:
    """A talk at the student's own level, or the story's level if they have none yet."""
    level = get_story(language_code).level
    brief = make_brief(language_code, level)
    for enrollment in list_enrollments(conn, user_id):
        if enrollment.target_language == brief.language.code:
            return TalkBrief(brief.language, enrollment.level)
    return brief
