import time
import uuid
from collections.abc import Iterator
from unittest.mock import MagicMock

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from tutor_api.auth import get_key_resolver
from tutor_api.db import get_db
from tutor_api.lessons import get_llm_provider
from tutor_api.main import app
from tutor_core.gemini import GeminiError
from tutor_core.judge import Verdict
from tutor_core.lessons import sample_lesson, sample_word
from tutor_core.submit import GuessResult

URL = "/lessons/sample/guesses"
KEY = ec.generate_private_key(ec.SECP256R1())


def auth(user_id: uuid.UUID) -> dict[str, str]:
    claims = {"sub": str(user_id), "aud": "authenticated", "exp": int(time.time()) + 3600}
    token = jwt.encode(claims, KEY, algorithm="ES256")
    return {"Authorization": f"Bearer {token}"}


class FakeProvider:
    def complete(self, prompt: str) -> str:
        return "VERDICT: right\nEXPLANATION: Well done."


@pytest.fixture
def conn() -> MagicMock:
    return MagicMock()


@pytest.fixture
def client(conn: MagicMock) -> Iterator[TestClient]:
    app.dependency_overrides[get_key_resolver] = lambda: lambda _token: KEY.public_key()
    app.dependency_overrides[get_db] = lambda: conn
    app.dependency_overrides[get_llm_provider] = lambda: FakeProvider()
    yield TestClient(app)
    app.dependency_overrides.clear()


def word_index() -> int:
    return next(i for i, t in enumerate(sample_lesson("de").tokens) if t.is_word)


def non_word_index() -> int:
    return next(i for i, t in enumerate(sample_lesson("de").tokens) if not t.is_word)


def test_requires_token(client: TestClient) -> None:
    body = {"language": "de", "token_index": 0, "guess": "x"}
    assert client.post(URL, json=body).status_code == 401


def test_success_commits(
    client: TestClient, conn: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = GuessResult("Hund", "hund", "dog", "Der Hund", Verdict.RIGHT, "Well done.")
    calls: list[tuple] = []

    def fake_submit(*args: object) -> GuessResult:
        calls.append(args)
        return result

    monkeypatch.setattr("tutor_api.lessons.submit_sample_guess", fake_submit)
    uid = uuid.uuid4()
    body = {"language": "de", "token_index": 1, "guess": "dog"}
    r = client.post(URL, json=body, headers=auth(uid))
    assert r.status_code == 200
    assert r.json() == {
        "word": "Hund",
        "lemma": "hund",
        "translation": "dog",
        "context": "Der Hund",
        "verdict": "right",
        "explanation": "Well done.",
    }
    assert calls[0][1] == uid
    conn.commit.assert_called_once()


@pytest.mark.parametrize("guess", ["", "   "])
def test_empty_guess_is_422(client: TestClient, conn: MagicMock, guess: str) -> None:
    body = {"language": "de", "token_index": word_index(), "guess": guess}
    assert client.post(URL, json=body, headers=auth(uuid.uuid4())).status_code == 422
    conn.commit.assert_not_called()


def test_unknown_language_is_422(client: TestClient) -> None:
    body = {"language": "xx", "token_index": 0, "guess": "dog"}
    assert client.post(URL, json=body, headers=auth(uuid.uuid4())).status_code == 422


def test_non_word_token_is_422(client: TestClient) -> None:
    body = {"language": "de", "token_index": non_word_index(), "guess": "dog"}
    assert client.post(URL, json=body, headers=auth(uuid.uuid4())).status_code == 422


def no_llm(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    app.dependency_overrides.pop(get_llm_provider)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    saved: list[tuple] = []
    monkeypatch.setattr("tutor_core.submit.save_guess", lambda *a: saved.append(a))
    monkeypatch.setattr("tutor_core.submit.get_profile", lambda *a: MagicMock(native_language="en"))
    return saved


def test_no_llm_is_503_and_saves_nothing(
    client: TestClient, conn: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved = no_llm(monkeypatch)
    body = {"language": "de", "token_index": word_index(), "guess": "definitely wrong"}
    r = client.post(URL, json=body, headers=auth(uuid.uuid4()))
    assert r.status_code == 503
    assert r.json()["detail"] == "No LLM is configured"
    assert saved == []
    conn.commit.assert_not_called()


def test_exact_match_works_without_llm(
    client: TestClient, conn: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved = no_llm(monkeypatch)
    index = word_index()
    body = {"language": "de", "token_index": index, "guess": sample_word("de", index).translation}
    r = client.post(URL, json=body, headers=auth(uuid.uuid4()))
    assert r.status_code == 200
    assert r.json()["verdict"] == "right"
    assert len(saved) == 1
    conn.commit.assert_called_once()


class BadReplyProvider:
    def complete(self, prompt: str) -> str:
        return "SECRET garbage"


class FailingProvider:
    def complete(self, prompt: str) -> str:
        raise GeminiError("network down")


@pytest.mark.parametrize("provider", [BadReplyProvider(), FailingProvider()])
def test_llm_failure_is_502(client: TestClient, conn: MagicMock, provider: object) -> None:
    app.dependency_overrides[get_llm_provider] = lambda: provider
    body = {"language": "de", "token_index": word_index(), "guess": "dog"}
    r = client.post(URL, json=body, headers=auth(uuid.uuid4()))
    assert r.status_code == 502
    assert "SECRET" not in r.text
    conn.commit.assert_not_called()
