"""Lesson routes."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from tutor_core.lessons import sample_lesson

router = APIRouter(prefix="/lessons", tags=["lessons"])


class TokenOut(BaseModel):
    text: str
    lemma: str
    is_word: bool
    whitespace: str


class LessonOut(BaseModel):
    story_id: str
    language: str
    title: str
    level: str
    tokens: list[TokenOut]


@router.get("/sample")
def get_sample_lesson(language: str) -> LessonOut:
    """The built-in story for a language, split into tokens."""
    try:
        lesson = sample_lesson(language)
    except ValueError:
        raise HTTPException(status_code=404, detail="Unknown language") from None
    return LessonOut(
        story_id=lesson.story_id,
        language=lesson.language,
        title=lesson.title,
        level=lesson.level.value,
        tokens=[
            TokenOut(text=t.text, lemma=t.lemma, is_word=t.is_word, whitespace=t.whitespace)
            for t in lesson.tokens
        ],
    )
