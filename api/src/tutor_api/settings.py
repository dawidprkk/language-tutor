"""API settings read from environment variables."""

import os

DEFAULT_CORS_ORIGINS = ["http://localhost:3000"]


def cors_origins() -> list[str]:
    """Allowed browser origins from API_CORS_ORIGINS (comma-separated).

    Unset or blank falls back to the local web dev server. "*" is ignored.
    """
    raw = os.environ.get("API_CORS_ORIGINS", "")
    origins = [o.strip() for o in raw.split(",") if o.strip() and o.strip() != "*"]
    return origins or list(DEFAULT_CORS_ORIGINS)
