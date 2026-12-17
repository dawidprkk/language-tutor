"""Lesson routes."""

from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from tutor_api.auth import User, current_user
from tutor_api.db import get_db
from tutor_core.gemini import GeminiError, provider_from_env
from tutor_core.judge import JudgeError
from tutor_core.lessons import (
    Lesson,
    complete_sample_lesson,
    complete_story_lesson,
    create_story_lesson,
    sample_lesson,
    story_lesson,
)
from tutor_core.limits import DailyLimitError, check_guess_limit, check_story_limit
from tutor_core.llm import LLMProvider
from tutor_core.story_generator import StoryGenerationError
from tutor_core.story_store import get_saved_story
from tutor_core.submit import submit_sample_guess, submit_story_guess

router = APIRouter(prefix="/lessons", tags=["lessons"])

LIMIT_RESPONSE: dict[int | str, dict[str, str]] = {
    429: {"description": "The daily limit is reached"},
}


def _limit_reached() -> HTTPException:
    return HTTPException(status_code=429, detail="Daily limit reached. Try again tomorrow.")


class TokenOut(BaseModel):
    text: str
    lemma: str
    is_word: bool
    whitespace: str


class QuestionOut(BaseModel):
    question: str
    options: list[str]
    answer_index: int


class LessonOut(BaseModel):
    story_id: str
    language: str
    title: str
    level: str
    tokens: list[TokenOut]
    questions: list[QuestionOut] = []


def _lesson_out(lesson: Lesson) -> LessonOut:
    return LessonOut(
        story_id=lesson.story_id,
        language=lesson.language,
        title=lesson.title,
        level=lesson.level.value,
        tokens=[
            TokenOut(text=t.text, lemma=t.lemma, is_word=t.is_word, whitespace=t.whitespace)
            for t in lesson.tokens
        ],
        questions=[
            QuestionOut(question=q.question, options=q.options, answer_index=q.answer_index)
            for q in lesson.questions
        ],
    )


@router.get("/sample")
def get_sample_lesson(language: str) -> LessonOut:
    """The built-in story for a language, split into tokens."""
    try:
        lesson = sample_lesson(language)
    except ValueError:
        raise HTTPException(status_code=404, detail="Unknown language") from None
    return _lesson_out(lesson)


class LazyProvider:
    """Builds the real provider on first use, so exact matches need no LLM."""

    def complete(self, prompt: str) -> str:
        try:
            provider = provider_from_env()
        except GeminiError:
            raise HTTPException(status_code=503, detail="No LLM is configured") from None
        return provider.complete(prompt)


def get_llm_provider() -> LLMProvider:
    """The LLM provider. It reads the environment only when a call is made."""
    return LazyProvider()


class GuessIn(BaseModel):
    language: str
    token_index: int
    guess: str


class GuessOut(BaseModel):
    word: str
    lemma: str
    translation: str
    context: str
    verdict: str
    explanation: str


@router.post("/sample/guesses", responses=LIMIT_RESPONSE)
def post_sample_guess(
    body: GuessIn,
    user: Annotated[User, Depends(current_user)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
) -> GuessOut:
    """Judge and save a guess for a word of the sample lesson."""
    try:
        check_guess_limit(conn, UUID(user.id))
        result = submit_sample_guess(
            conn, UUID(user.id), body.language, body.token_index, body.guess, provider
        )
    except DailyLimitError:
        raise _limit_reached() from None
    except (JudgeError, GeminiError):
        raise HTTPException(status_code=502, detail="The LLM request failed") from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    conn.commit()
    return GuessOut(
        word=result.word,
        lemma=result.lemma,
        translation=result.translation,
        context=result.context,
        verdict=result.verdict.value,
        explanation=result.explanation,
    )


class CompleteIn(BaseModel):
    language: str
    unknown_token_indexes: list[int]


class CompleteOut(BaseModel):
    session_number: int
    words_seen: int


@router.post("/sample/complete")
def post_sample_complete(
    body: CompleteIn,
    user: Annotated[User, Depends(current_user)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
) -> CompleteOut:
    """Record a finished sample lesson and the words the student did not know."""
    try:
        result = complete_sample_lesson(
            conn, UUID(user.id), body.language, body.unknown_token_indexes
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    conn.commit()
    return CompleteOut(session_number=result.session_number, words_seen=result.words_seen)


class CreateLessonIn(BaseModel):
    language: str


class StoryGuessIn(BaseModel):
    token_index: int
    guess: str


class StoryCompleteIn(BaseModel):
    unknown_token_indexes: list[int]


def _require_story(conn: psycopg.Connection, user: User, story_id: UUID) -> None:
    if get_saved_story(conn, UUID(user.id), story_id) is None:
        raise HTTPException(status_code=404, detail="Story not found")


@router.post("", responses=LIMIT_RESPONSE)
def post_lesson(
    body: CreateLessonIn,
    user: Annotated[User, Depends(current_user)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
) -> LessonOut:
    """Generate a new story lesson for the student."""
    try:
        check_story_limit(conn, UUID(user.id))
        lesson = create_story_lesson(conn, UUID(user.id), body.language, provider)
    except DailyLimitError:
        raise _limit_reached() from None
    except (StoryGenerationError, JudgeError, GeminiError):
        raise HTTPException(status_code=502, detail="The LLM request failed") from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    conn.commit()
    return _lesson_out(lesson)


@router.get("/{story_id}")
def get_lesson(
    story_id: UUID,
    user: Annotated[User, Depends(current_user)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
) -> LessonOut:
    """One of the student's saved stories."""
    try:
        lesson = story_lesson(conn, UUID(user.id), story_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Story not found") from None
    return _lesson_out(lesson)


@router.post("/{story_id}/guesses", responses=LIMIT_RESPONSE)
def post_story_guess(
    story_id: UUID,
    body: StoryGuessIn,
    user: Annotated[User, Depends(current_user)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
) -> GuessOut:
    """Judge and save a guess for a word of a saved story."""
    _require_story(conn, user, story_id)
    try:
        check_guess_limit(conn, UUID(user.id))
        result = submit_story_guess(
            conn, UUID(user.id), story_id, body.token_index, body.guess, provider
        )
    except DailyLimitError:
        raise _limit_reached() from None
    except (JudgeError, GeminiError):
        raise HTTPException(status_code=502, detail="The LLM request failed") from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    conn.commit()
    return GuessOut(
        word=result.word,
        lemma=result.lemma,
        translation=result.translation,
        context=result.context,
        verdict=result.verdict.value,
        explanation=result.explanation,
    )


@router.post("/{story_id}/complete")
def post_story_complete(
    story_id: UUID,
    body: StoryCompleteIn,
    user: Annotated[User, Depends(current_user)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
) -> CompleteOut:
    """Record a finished story lesson and the words the student did not know."""
    _require_story(conn, user, story_id)
    try:
        result = complete_story_lesson(conn, UUID(user.id), story_id, body.unknown_token_indexes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    conn.commit()
    return CompleteOut(session_number=result.session_number, words_seen=result.words_seen)
