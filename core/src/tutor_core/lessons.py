"""Lessons: a story split into tokens the web app can render as clickable words."""

from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from uuid import UUID

import psycopg

from tutor_core.exposures import ExposureType
from tutor_core.languages import find_language
from tutor_core.lemmas import Token, lemmatize
from tutor_core.levels import Level
from tutor_core.llm import LLMProvider
from tutor_core.names import name_parts
from tutor_core.profiles import _canonical_code, list_enrollments, native_language_name
from tutor_core.scheduler import Outcome
from tutor_core.sessions import end_session, start_session
from tutor_core.stories import get_story
from tutor_core.story_generator import QuizQuestion, generate_story
from tutor_core.story_plan import plan_story_words
from tutor_core.story_store import SavedStory, get_saved_story, save_story, save_translation
from tutor_core.word_state import ExposureItem, record_exposures


@dataclass(frozen=True)
class Lesson:
    story_id: str
    language: str
    title: str
    level: Level
    tokens: list[Token]
    questions: list[QuizQuestion] = field(default_factory=list)
    names: list[str] = field(default_factory=list)


def _story_lesson(saved: SavedStory) -> Lesson:
    return Lesson(
        story_id=str(saved.id),
        language=saved.language,
        title=saved.title,
        level=saved.level,
        tokens=lemmatize(saved.body, saved.language),
        questions=[QuizQuestion(**q) for q in saved.questions],
        names=list(saved.names),
    )


def create_story_lesson(
    conn: psycopg.Connection, user_id: UUID, language: str, provider: LLMProvider
) -> Lesson:
    """Generate a new story for the student, save it and return it as a lesson.

    Raises ValueError if the student is not enrolled in the language, and lets
    StoryGenerationError through. The caller owns the transaction: no commit here.
    """
    canonical = _canonical_code(language)
    enrollment = next(
        (e for e in list_enrollments(conn, user_id) if e.target_language == canonical), None
    )
    if enrollment is None:
        raise ValueError(f"User is not enrolled in {canonical}")
    plan = plan_story_words(conn, user_id, canonical)
    story = generate_story(provider, canonical, enrollment.level, plan)
    saved = save_story(
        conn,
        user_id,
        canonical,
        enrollment.level,
        story.title,
        story.body,
        [asdict(q) for q in story.questions],
        story.new_word_ratio,
        story.names,
    )
    return _story_lesson(saved)


def story_lesson(conn: psycopg.Connection, user_id: UUID, story_id: UUID) -> Lesson:
    """Load one of the user's saved stories as a lesson. Raises ValueError if not found."""
    saved = get_saved_story(conn, user_id, story_id)
    if saved is None:
        raise ValueError(f"No story {story_id} for this user")
    return _story_lesson(saved)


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
        names=list(story.names),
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


def _locate(tokens: list[Token], token_index: int) -> tuple[Token, str]:
    """Return the word token at an index and its full sentence.

    Raises ValueError for an index out of range or a non-word token.
    """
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
    return token, context


def sample_word(language_code: str, token_index: int) -> WordInfo:
    """Describe one word of the sample lesson. Token indexes match `Lesson.tokens`.

    Raises ValueError for an unknown language, an index out of range or a non-word token.
    """
    lesson = sample_lesson(language_code)
    token, context = _locate(lesson.tokens, token_index)
    return WordInfo(
        story_id=lesson.story_id,
        word=token.text,
        lemma=token.lemma,
        translation=get_story(language_code).translate(token.lemma),
        context=context,
    )


TRANSLATE_PROMPT = """You are a language tutor. Translate one {language} word as it is used
in its sentence.
Word: {word}
Sentence: {context}
Reply with only its meaning in this sentence, in {native_language}, as one short line."""


def _cached_translation(translations: dict[str, str], lemma: str) -> str | None:
    wanted = lemma.casefold()
    return next((v for k, v in translations.items() if k.casefold() == wanted), None)


def story_word(
    conn: psycopg.Connection,
    user_id: UUID,
    story_id: UUID,
    token_index: int,
    provider: LLMProvider,
) -> WordInfo:
    """Describe one word of a saved story, translating it with the LLM on first use.

    The translation is cached in the story's `translations`, in the student's native
    language (English if unset). Raises ValueError if the story is not found or the
    token is invalid. The caller owns the transaction: no commit here.
    """
    saved = get_saved_story(conn, user_id, story_id)
    if saved is None:
        raise ValueError(f"No story {story_id} for this user")
    lesson = _story_lesson(saved)
    token, context = _locate(lesson.tokens, token_index)
    translation = _cached_translation(saved.translations, token.lemma)
    if translation is None:
        language = find_language(saved.language)
        reply = provider.complete(
            TRANSLATE_PROMPT.format(
                language=language.name if language else saved.language,
                word=token.text,
                context=context,
                native_language=native_language_name(conn, user_id),
            )
        )
        lines = [line.strip() for line in reply.splitlines() if line.strip()]
        if not lines:
            raise ValueError("The provider returned an empty translation")
        translation = lines[0]
        save_translation(conn, user_id, story_id, token.lemma, translation)
    return WordInfo(
        story_id=lesson.story_id,
        word=token.text,
        lemma=token.lemma,
        translation=translation,
        context=context,
    )


@dataclass(frozen=True)
class LessonCompletion:
    session_number: int
    words_seen: int


def _complete(
    conn: psycopg.Connection,
    user_id: UUID,
    lesson: Lesson,
    unknown_token_indexes: Iterable[int],
) -> LessonCompletion:
    tokens = lesson.tokens
    names = name_parts(lesson.names)

    def is_name(token: Token) -> bool:
        return token.text in names or token.lemma in names

    unknown: set[str] = set()
    for index in unknown_token_indexes:
        if not 0 <= index < len(tokens):
            raise ValueError(f"Token index out of range: {index}")
        if not tokens[index].is_word:
            raise ValueError(f"Token {index} is not a word: {tokens[index].text!r}")
        if not is_name(tokens[index]):
            unknown.add(tokens[index].lemma)

    lemmas = list(dict.fromkeys(t.lemma for t in tokens if t.is_word and not is_name(t)))
    items = [
        ExposureItem(
            lemma,
            ExposureType.SEEN,
            outcome=Outcome.STRUGGLED if lemma in unknown else Outcome.NORMAL,
        )
        for lemma in lemmas
    ]
    session = start_session(conn, user_id, lesson.language, "lesson", lesson.story_id)
    record_exposures(conn, user_id, session.id, lesson.language, items)
    end_session(conn, user_id, session.id)
    return LessonCompletion(session_number=session.number, words_seen=len(items))


def complete_sample_lesson(
    conn: psycopg.Connection,
    user_id: UUID,
    language: str,
    unknown_token_indexes: Iterable[int],
) -> LessonCompletion:
    """Record a finished sample lesson: a lesson session and a `seen` exposure per word lemma.

    Lemmas at the marked token indexes get the outcome `struggled`, the others `normal`.
    Raises ValueError for an invalid language or a token index that is out of range
    or not a word. The caller owns the transaction: this function does not commit.
    """
    return _complete(conn, user_id, sample_lesson(language), unknown_token_indexes)


def complete_story_lesson(
    conn: psycopg.Connection,
    user_id: UUID,
    story_id: UUID,
    unknown_token_indexes: Iterable[int],
) -> LessonCompletion:
    """Like `complete_sample_lesson`, for one of the student's saved stories.

    Raises ValueError if the story is not found. No commit here.
    """
    return _complete(conn, user_id, story_lesson(conn, user_id, story_id), unknown_token_indexes)
