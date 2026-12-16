"""Judge and save a guess on the sample lesson."""

from dataclasses import dataclass
from uuid import UUID

import psycopg

from tutor_core.guesses import save_guess
from tutor_core.judge import Verdict, judge_guess
from tutor_core.languages import find_language
from tutor_core.lessons import WordInfo, sample_word, story_word
from tutor_core.llm import LLMProvider
from tutor_core.profiles import get_profile
from tutor_core.story_store import get_saved_story


@dataclass(frozen=True)
class GuessResult:
    word: str
    lemma: str
    translation: str
    context: str
    verdict: Verdict
    explanation: str


def submit_sample_guess(
    conn: psycopg.Connection,
    user_id: UUID,
    language: str,
    token_index: int,
    guess: str,
    provider: LLMProvider,
) -> GuessResult:
    """Judge the user's guess for a sample lesson word, save it and return the details.

    Raises ValueError for an empty guess or an invalid language or token.
    The caller owns the transaction: this function does not commit.
    """
    if not guess.strip():
        raise ValueError("Guess must not be empty")
    info = sample_word(language, token_index)
    return _judge_and_save(conn, user_id, language, info, token_index, guess, provider)


def submit_story_guess(
    conn: psycopg.Connection,
    user_id: UUID,
    story_id: UUID,
    token_index: int,
    guess: str,
    provider: LLMProvider,
) -> GuessResult:
    """Like `submit_sample_guess`, for one of the student's saved stories.

    Fetches and caches the word translation if needed. Raises ValueError for an
    empty guess, an unknown story or an invalid token. No commit here.
    """
    if not guess.strip():
        raise ValueError("Guess must not be empty")
    saved = get_saved_story(conn, user_id, story_id)
    if saved is None:
        raise ValueError(f"No story {story_id} for this user")
    info = story_word(conn, user_id, story_id, token_index, provider)
    return _judge_and_save(conn, user_id, saved.language, info, token_index, guess, provider)


def _judge_and_save(
    conn: psycopg.Connection,
    user_id: UUID,
    language: str,
    info: WordInfo,
    token_index: int,
    guess: str,
    provider: LLMProvider,
) -> GuessResult:
    guess = guess.strip()
    native = find_language(get_profile(conn, user_id).native_language or "en")
    native_name = native.name if native else "English"
    judgement = judge_guess(info.word, info.context, guess, info.translation, native_name, provider)
    save_guess(
        conn,
        user_id,
        language,
        info.lemma,
        info.story_id,
        token_index,
        guess,
        judgement.verdict,
        judgement.explanation,
    )
    return GuessResult(
        word=info.word,
        lemma=info.lemma,
        translation=info.translation,
        context=info.context,
        verdict=judgement.verdict,
        explanation=judgement.explanation,
    )
