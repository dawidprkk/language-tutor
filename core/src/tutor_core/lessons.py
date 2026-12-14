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


_SENTENCE_END = frozenset(".!?…")


@dataclass(frozen=True)
class WordInfo:
    story_id: str
    word: str
    lemma: str
    translation: str | None  # None if the story has no translation for the lemma
    context: str  # the full sentence around the token


def _ends_sentence(token: Token) -> bool:
    return not token.is_word and any(c in _SENTENCE_END for c in token.text)


def sample_word(language_code: str, token_index: int) -> WordInfo:
    """Describe one word of the sample lesson. Token indexes match `Lesson.tokens`.

    Raises ValueError for an unknown language, an index out of range or a non-word token.
    """
    lesson = sample_lesson(language_code)
    tokens = lesson.tokens
    if not 0 <= token_index < len(tokens):
        raise ValueError(f"Token index out of range: {token_index}")
    token = tokens[token_index]
    if not token.is_word:
        raise ValueError(f"Token {token_index} is not a word: {token.text!r}")

    start = token_index
    while start > 0 and not _ends_sentence(tokens[start - 1]):
        start -= 1
    end = token_index
    while end < len(tokens) - 1 and not _ends_sentence(tokens[end]):
        end += 1
    # Include a run of sentence-ending punctuation such as "?!".
    while end < len(tokens) - 1 and _ends_sentence(tokens[end + 1]):
        end += 1
    context = "".join(t.text + t.whitespace for t in tokens[start : end + 1]).strip()

    return WordInfo(
        story_id=lesson.story_id,
        word=token.text,
        lemma=token.lemma,
        translation=get_story(language_code).translate(token.lemma),
        context=context,
    )
