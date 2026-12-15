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
from tutor_api.main import app
from tutor_core.lessons import LessonCompletion
from tutor_core.stories import get_story

client = TestClient(app)


def test_sample_lesson():
    response = client.get("/lessons/sample", params={"language": "de"})
    assert response.status_code == 200
    data = response.json()
    story = get_story("de")
    assert data["story_id"] == story.id
    assert data["language"] == "de"
    assert data["title"] == story.title
    assert data["level"] == story.level.value
    assert "".join(t["text"] + t["whitespace"] for t in data["tokens"]) == story.body
    assert set(data["tokens"][0]) == {"text", "lemma", "is_word", "whitespace"}


def test_unknown_language_is_404():
    assert client.get("/lessons/sample", params={"language": "xx"}).status_code == 404


def test_missing_language_is_422():
    assert client.get("/lessons/sample").status_code == 422


KEY = ec.generate_private_key(ec.SECP256R1())
COMPLETE_URL = "/lessons/sample/complete"


def _auth(user_id: uuid.UUID) -> dict[str, str]:
    claims = {"sub": str(user_id), "aud": "authenticated", "exp": int(time.time()) + 3600}
    token = jwt.encode(claims, KEY, algorithm="ES256")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def conn() -> MagicMock:
    return MagicMock()


@pytest.fixture
def authed_client(conn: MagicMock) -> Iterator[TestClient]:
    app.dependency_overrides[get_key_resolver] = lambda: lambda _token: KEY.public_key()
    app.dependency_overrides[get_db] = lambda: conn
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_complete_requires_token(authed_client: TestClient):
    body = {"language": "de", "unknown_token_indexes": []}
    assert authed_client.post(COMPLETE_URL, json=body).status_code == 401


def test_complete_commits_and_returns_counts(
    authed_client: TestClient, conn: MagicMock, monkeypatch: pytest.MonkeyPatch
):
    calls: list[tuple] = []

    def fake_complete(*args: object) -> LessonCompletion:
        calls.append(args)
        return LessonCompletion(session_number=3, words_seen=12)

    monkeypatch.setattr("tutor_api.lessons.complete_sample_lesson", fake_complete)
    uid = uuid.uuid4()
    body = {"language": "de", "unknown_token_indexes": [0, 2]}
    r = authed_client.post(COMPLETE_URL, json=body, headers=_auth(uid))
    assert r.status_code == 200
    assert r.json() == {"session_number": 3, "words_seen": 12}
    assert calls == [(conn, uid, "de", [0, 2])]
    conn.commit.assert_called_once()


def test_complete_unknown_language_is_422(authed_client: TestClient, conn: MagicMock):
    body = {"language": "xx", "unknown_token_indexes": []}
    r = authed_client.post(COMPLETE_URL, json=body, headers=_auth(uuid.uuid4()))
    assert r.status_code == 422
    conn.commit.assert_not_called()


def test_complete_bad_index_is_422(authed_client: TestClient, conn: MagicMock):
    body = {"language": "de", "unknown_token_indexes": [100000]}
    r = authed_client.post(COMPLETE_URL, json=body, headers=_auth(uuid.uuid4()))
    assert r.status_code == 422
    conn.commit.assert_not_called()
