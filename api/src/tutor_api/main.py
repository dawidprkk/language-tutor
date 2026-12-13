"""FastAPI app. Run locally: uv run uvicorn tutor_api.main:app --reload"""

from fastapi import FastAPI

app = FastAPI(title="Language Tutor API", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check for hosting platforms."""
    return {"status": "ok"}
