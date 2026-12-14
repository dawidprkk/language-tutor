"""FastAPI app. Run locally: uv run uvicorn tutor_api.main:app --reload"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from tutor_api.settings import cors_origins
from tutor_core.languages import LANGUAGES

app = FastAPI(title="Language Tutor API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)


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
