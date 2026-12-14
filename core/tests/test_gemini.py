import httpx
import pytest

from tutor_core.gemini import (
    DEFAULT_MODEL,
    GeminiError,
    GeminiProvider,
    provider_from_env,
)
from tutor_core.llm import LLMConfig


def make(handler, model="m1"):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GeminiProvider("secret", LLMConfig(model=model), client)


def test_request_and_reply():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["key"] = request.headers["x-goog-api-key"]
        seen["body"] = request.content.decode().replace(" ", "")
        parts = [{"text": "Hel"}, {"text": "lo"}]
        return httpx.Response(200, json={"candidates": [{"content": {"parts": parts}}]})

    assert make(handler).complete("hi") == "Hello"
    assert seen["url"].endswith("/models/m1:generateContent")
    assert "secret" not in seen["url"]
    assert seen["key"] == "secret"
    assert '"text":"hi"' in seen["body"]


def test_http_error():
    with pytest.raises(GeminiError, match="HTTP 500"):
        make(lambda r: httpx.Response(500)).complete("hi")


BLANK = {"candidates": [{"content": {"parts": [{"text": " "}]}}]}


@pytest.mark.parametrize("body", [{}, {"candidates": []}, BLANK])
def test_no_text(body):
    with pytest.raises(GeminiError, match="no text"):
        make(lambda r: httpx.Response(200, json=body)).complete("hi")


def test_non_json_reply():
    with pytest.raises(GeminiError, match="no text"):
        make(lambda r: httpx.Response(200, text="nope")).complete("hi")


def test_env_missing_key():
    with pytest.raises(GeminiError, match="GEMINI_API_KEY"):
        provider_from_env({})


def test_env_default_and_custom_model():
    assert DEFAULT_MODEL == "gemini-3.5-flash-lite"
    assert provider_from_env({"GEMINI_API_KEY": "k"})._config.model == DEFAULT_MODEL
    custom = {"GEMINI_API_KEY": "k", "GEMINI_MODEL": " x "}
    assert provider_from_env(custom)._config.model == "x"
