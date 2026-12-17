"""Placement test routes."""

from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from tutor_api.auth import User, current_user
from tutor_api.db import get_db
from tutor_api.lessons import LIMIT_RESPONSE, get_llm_provider
from tutor_core.gemini import GeminiError
from tutor_core.limits import DailyLimitError
from tutor_core.llm import LLMProvider
from tutor_core.placement_flow import (
    PlacementQuestionView,
    answer_placement_question,
    placement_test_state,
    start_placement_test,
)
from tutor_core.placement_generator import PlacementGenerationError
from tutor_core.placement_judge import PlacementJudgeError
from tutor_core.placement_store import PlacementTestNotFoundError

router = APIRouter(prefix="/placement", tags=["placement"])

NOT_FOUND = {"description": "Unknown test, or it belongs to another student"}
LLM_FAILED = {"description": "The LLM request failed"}

START_RESPONSES: dict[int | str, dict[str, str]] = {**LIMIT_RESPONSE, 502: LLM_FAILED}
ANSWER_RESPONSES: dict[int | str, dict[str, str]] = {404: NOT_FOUND, 502: LLM_FAILED}


class PlacementQuestionOut(BaseModel):
    index: int
    level: str
    text: str
    kind: str
    question: str
    options: list[str]


class PlacementStartIn(BaseModel):
    language: str


class PlacementAnswerIn(BaseModel):
    question_index: int
    answer: int | str | None = None  # None means "I don't know"


class PlacementStateOut(BaseModel):
    test_id: str
    question: PlacementQuestionOut | None = None
    result_level: str | None = None


class PlacementAnswerOut(BaseModel):
    correct: bool
    question: PlacementQuestionOut | None = None
    result_level: str | None = None


def _question_out(q: PlacementQuestionView | None) -> PlacementQuestionOut | None:
    if q is None:
        return None
    return PlacementQuestionOut(
        index=q.index,
        level=q.level.value,
        text=q.text,
        kind=q.kind,
        question=q.question,
        options=q.options,
    )


def _llm_failed() -> HTTPException:
    return HTTPException(status_code=502, detail="The LLM request failed")


@router.post("", responses=START_RESPONSES)
def post_placement(
    body: PlacementStartIn,
    user: Annotated[User, Depends(current_user)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
) -> PlacementStateOut:
    """Start a placement test and return its first question."""
    try:
        start = start_placement_test(conn, UUID(user.id), body.language, provider)
    except DailyLimitError:
        conn.rollback()
        raise HTTPException(
            status_code=429, detail="Daily limit reached. Try again tomorrow."
        ) from None
    except (PlacementGenerationError, GeminiError):
        conn.rollback()
        raise _llm_failed() from None
    except ValueError as exc:
        conn.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    conn.commit()
    return PlacementStateOut(test_id=str(start.test_id), question=_question_out(start.question))


@router.post("/{test_id}/answers", responses=ANSWER_RESPONSES)
def post_placement_answer(
    test_id: UUID,
    body: PlacementAnswerIn,
    user: Annotated[User, Depends(current_user)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
) -> PlacementAnswerOut:
    """Answer the current question. Returns the next question or the result level."""
    try:
        progress = answer_placement_question(
            conn, UUID(user.id), test_id, body.question_index, body.answer, provider
        )
    except PlacementTestNotFoundError:
        conn.rollback()
        raise HTTPException(status_code=404, detail="Placement test not found") from None
    except (PlacementJudgeError, PlacementGenerationError, GeminiError):
        conn.rollback()
        raise _llm_failed() from None
    except ValueError as exc:
        conn.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    conn.commit()
    return PlacementAnswerOut(
        correct=progress.correct,
        question=_question_out(progress.question),
        result_level=None if progress.result_level is None else progress.result_level.value,
    )


@router.get("/{test_id}", responses={404: NOT_FOUND})
def get_placement(
    test_id: UUID,
    user: Annotated[User, Depends(current_user)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
) -> PlacementStateOut:
    """The current question or the result of a test, for a page reload."""
    try:
        state = placement_test_state(conn, UUID(user.id), test_id)
    except PlacementTestNotFoundError:
        raise HTTPException(status_code=404, detail="Placement test not found") from None
    return PlacementStateOut(
        test_id=str(state.test_id),
        question=_question_out(state.question),
        result_level=None if state.result_level is None else state.result_level.value,
    )
