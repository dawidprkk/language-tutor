"""Gemini implementation of `LLMProvider`, using the generateContent REST API."""

import os
from collections.abc import Mapping

import httpx

from tutor_core.llm import LLMConfig

DEFAULT_MODEL = "gemini-2.5-flash-lite"
BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiError(RuntimeError):
    """The Gemini API failed or returned no text."""


class GeminiProvider:
    def __init__(
        self,
        api_key: str,
        config: LLMConfig,
        client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key
        self._config = config
        self._client = client or httpx.Client(timeout=30.0)

    def complete(self, prompt: str) -> str:
        url = f"{BASE_URL}/models/{self._config.model}:generateContent"
        try:
            response = self._client.post(
                url,
                headers={"x-goog-api-key": self._api_key},
                json={"contents": [{"parts": [{"text": prompt}]}]},
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            raise GeminiError(f"Gemini request failed with HTTP {code}") from None
        except httpx.HTTPError as exc:
            raise GeminiError(f"Gemini request failed: {type(exc).__name__}") from None
        try:
            parts = response.json()["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise GeminiError("Gemini reply had no text") from None
        if not text.strip():
            raise GeminiError("Gemini reply had no text")
        return text


def provider_from_env(
    env: Mapping[str, str] | None = None, client: httpx.Client | None = None
) -> GeminiProvider:
    env = os.environ if env is None else env
    api_key = env.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiError("GEMINI_API_KEY is not set")
    model = env.get("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
    return GeminiProvider(api_key, LLMConfig(model=model), client)
