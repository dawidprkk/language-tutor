"""Talk route: lets a student join a voice room with the tutor."""

import os
from datetime import timedelta
from typing import Annotated
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from livekit import api as livekit
from pydantic import BaseModel

from tutor_api.auth import User, current_user
from tutor_api.db import get_db
from tutor_core.limits import DailyLimitError, check_talk_limit
from tutor_core.talks import (
    TALK_AGENT_NAME,
    TALK_LIMIT_SECONDS,
    TalkBrief,
    brief_for_user,
    save_talk,
)

router = APIRouter(
    prefix="/lessons",
    tags=["talks"],
    responses={429: {"description": "The daily limit is reached"}},
)

# Only for joining. A talk that has started goes on after the token expires.
JOIN_WITHIN = timedelta(minutes=2)


class TalkIn(BaseModel):
    language: str


class TalkOut(BaseModel):
    url: str
    token: str
    limit_seconds: int


def join_token(key: str, secret: str, user_id: str, brief: TalkBrief) -> str:
    """A token for one new room. LiveKit starts the tutor when the student joins."""
    tutor = livekit.RoomAgentDispatch(agent_name=TALK_AGENT_NAME, metadata=brief.to_json())
    return (
        livekit.AccessToken(key, secret)
        .with_identity(user_id)
        .with_ttl(JOIN_WITHIN)
        .with_grants(
            livekit.VideoGrants(
                room_join=True,
                room=f"talk-{uuid4()}",
                can_publish_sources=["microphone"],
                can_publish_data=False,
            )
        )
        .with_room_config(livekit.RoomConfiguration(agents=[tutor], max_participants=2))
        .to_jwt()
    )


@router.post("/sample/talk")
def post_sample_talk(
    body: TalkIn,
    user: Annotated[User, Depends(current_user)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
) -> TalkOut:
    """Start a voice talk about the sample lesson, at the student's level."""
    url, key, secret = (
        os.environ.get(name, "")
        for name in ("LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET")
    )
    if not (url and key and secret):
        raise HTTPException(status_code=503, detail="Voice talks are not configured")
    try:
        brief = brief_for_user(conn, UUID(user.id), body.language)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        check_talk_limit(conn, UUID(user.id))
    except DailyLimitError:
        raise HTTPException(
            status_code=429, detail="Daily limit reached. Try again tomorrow."
        ) from None
    token = join_token(key, secret, user.id, brief)
    save_talk(conn, UUID(user.id), brief)
    conn.commit()
    return TalkOut(url=url, token=token, limit_seconds=TALK_LIMIT_SECONDS)
