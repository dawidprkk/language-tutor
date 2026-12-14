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
from tutor_core import profiles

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
