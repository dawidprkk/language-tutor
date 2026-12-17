"""FastAPI app. Run locally: uv run uvicorn tutor_api.main:app --reload"""

from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from tutor_api.auth import User, current_user
from tutor_api.lessons import router as lessons_router
from tutor_api.me import router as me_router
from tutor_api.placement import router as placement_router
from tutor_api.settings import cors_origins
from tutor_api.talks import router as talks_router
from tutor_core.languages import LANGUAGES

app = FastAPI(title="Language Tutor API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(me_router)
app.include_router(lessons_router)
app.include_router(talks_router)
app.include_router(placement_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check for hosting platforms."""
    return {"status": "ok"}


class LanguageOut(BaseModel):
    code: str
    name: str
    native_name: str


@app.get("/languages")
def list_languages() -> list[LanguageOut]:
    """Supported languages, in display order."""
    return [
        LanguageOut(code=lang.code, name=lang.name, native_name=lang.native_name)
        for lang in LANGUAGES
    ]


@app.get("/me")
def me(user: Annotated[User, Depends(current_user)]) -> User:
    """The logged-in user. Needs `Authorization: Bearer <Supabase access token>`."""
    return user
