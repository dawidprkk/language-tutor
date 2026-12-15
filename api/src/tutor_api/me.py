"""Endpoints for the logged-in user's profile and enrollments.

The user id comes only from the verified access token (`current_user`).
"""

from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from tutor_api.auth import User, current_user
from tutor_api.db import get_db
from tutor_core import profiles, words

router = APIRouter(prefix="/me", tags=["me"])

Db = Annotated[psycopg.Connection, Depends(get_db)]
CurrentUser = Annotated[User, Depends(current_user)]


class ProfileOut(BaseModel):
    native_language: str | None


class ProfileIn(BaseModel):
    native_language: str


class EnrollmentOut(BaseModel):
    target_language: str
    level: str
    level_source: str


class EnrollmentIn(BaseModel):
    level: str


def _profile_out(profile: profiles.Profile) -> ProfileOut:
    return ProfileOut(native_language=profile.native_language)


def _enrollment_out(e: profiles.Enrollment) -> EnrollmentOut:
    return EnrollmentOut(
        target_language=e.target_language, level=e.level.value, level_source=e.level_source
    )


@router.get("/profile")
def get_profile(user: CurrentUser, conn: Db) -> ProfileOut:
    return _profile_out(profiles.get_profile(conn, UUID(user.id)))


@router.put("/profile")
def put_profile(body: ProfileIn, user: CurrentUser, conn: Db) -> ProfileOut:
    try:
        profile = profiles.set_native_language(conn, UUID(user.id), body.native_language)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    conn.commit()
    return _profile_out(profile)


@router.get("/enrollments")
def list_enrollments(user: CurrentUser, conn: Db) -> list[EnrollmentOut]:
    return [_enrollment_out(e) for e in profiles.list_enrollments(conn, UUID(user.id))]


@router.put("/enrollments/{target_language}")
def put_enrollment(
    target_language: str, body: EnrollmentIn, user: CurrentUser, conn: Db
) -> EnrollmentOut:
    try:
        enrollment = profiles.save_enrollment(
            conn, UUID(user.id), target_language, body.level, "manual"
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    conn.commit()
    return _enrollment_out(enrollment)


class WordOut(BaseModel):
    lemma: str
    exposure_count: int
    weighted_exposures: float
    status: str
    due_session: int | None
    sessions_until_due: int | None
    wrong_guesses: int
    timeline: list[int]


@router.get("/words")
def get_words(
    language: str, user: CurrentUser, conn: Db, filter: str | None = None
) -> list[WordOut]:
    try:
        found = words.list_words(conn, UUID(user.id), language, filter)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return [
        WordOut(
            lemma=w.lemma,
            exposure_count=w.exposure_count,
            weighted_exposures=w.weighted_exposures,
            status=w.status.value,
            due_session=w.due_session,
            sessions_until_due=w.sessions_until_due,
            wrong_guesses=w.wrong_guesses,
            timeline=w.timeline,
        )
        for w in found
    ]
