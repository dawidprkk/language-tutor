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
from tutor_core.judge import JudgeError, Verdict
from tutor_core.lemmas import Token
from tutor_core.lessons import Lesson, LessonCompletion
from tutor_core.levels import Level
from tutor_core.story_generator import QuizQuestion, StoryGenerationError
from tutor_core.submit import GuessResult

KEY = ec.generate_private_key(ec.SECP256R1())
SID = uuid.uuid4()
LESSON = Lesson(
    story_id=str(SID),
    language="de",
    title="Titel",
    level=Level.A1,
    tokens=[Token("Hund", "hund", "NOUN", True, "")],
    questions=[QuizQuestion("Wer?", ["a", "b"], 1)],
)
GUESS = {"token_index": 0, "guess": "dog"}


def auth() -> dict[str, str]:
    claims = {"sub": str(uuid.uuid4()), "aud": "authenticated", "exp": int(time.time()) + 3600}
    return {"Authorization": "Bearer " + jwt.encode(claims, KEY, algorithm="ES256")}


@pytest.fixture
def conn() -> MagicMock:
    return MagicMock()


@pytest.fixture
def client(conn: MagicMock) -> Iterator[TestClient]:
    app.dependency_overrides[get_key_resolver] = lambda: lambda _t: KEY.public_key()
    app.dependency_overrides[get_db] = lambda: conn
    app.dependency_overrides[get_llm_provider] = lambda: MagicMock()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def found(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("tutor_api.lessons.get_saved_story", lambda *a: object())


def raiser(error: Exception):
    def boom(*a: object):
        raise error

    return boom


def test_sample_has_empty_questions() -> None:
    r = TestClient(app).get("/lessons/sample", params={"language": "de"})
    assert r.json()["questions"] == []


def test_requires_login(client: TestClient) -> None:
    assert client.post("/lessons", json={"language": "de"}).status_code == 401
    assert client.get(f"/lessons/{SID}").status_code == 401


def test_create_commits(client: TestClient, conn: MagicMock, monkeypatch) -> None:
    monkeypatch.setattr("tutor_api.lessons.create_story_lesson", lambda *a: LESSON)
    r = client.post("/lessons", json={"language": "de"}, headers=auth())
    assert r.status_code == 200
    assert r.json()["story_id"] == str(SID)
    assert r.json()["questions"] == [{"question": "Wer?", "options": ["a", "b"], "answer_index": 1}]
    conn.commit.assert_called_once()


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (ValueError("not enrolled"), 422),
        (StoryGenerationError("bad"), 502),
        (GeminiError("down"), 502),
    ],
)
def test_create_errors(client: TestClient, conn: MagicMock, monkeypatch, error, status) -> None:
    monkeypatch.setattr("tutor_api.lessons.create_story_lesson", raiser(error))
    r = client.post("/lessons", json={"language": "de"}, headers=auth())
    assert r.status_code == status
    conn.commit.assert_not_called()


def test_create_no_llm_is_503(client: TestClient, conn: MagicMock, monkeypatch) -> None:
    app.dependency_overrides.pop(get_llm_provider)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(
        "tutor_core.lessons.list_enrollments", lambda *a: [MagicMock(target_language="de")]
    )
    monkeypatch.setattr("tutor_core.lessons.plan_story_words", lambda *a: MagicMock())
    r = client.post("/lessons", json={"language": "de"}, headers=auth())
    assert r.status_code == 503
    conn.commit.assert_not_called()


def test_get_story(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("tutor_api.lessons.story_lesson", lambda *a: LESSON)
    assert client.get(f"/lessons/{SID}", headers=auth()).json()["title"] == "Titel"


def test_get_missing_is_404(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("tutor_api.lessons.story_lesson", raiser(ValueError("no")))
    assert client.get(f"/lessons/{SID}", headers=auth()).status_code == 404


def test_bad_uuid_is_422(client: TestClient) -> None:
    assert client.get("/lessons/nope", headers=auth()).status_code == 422


def test_sample_routes_still_work(client: TestClient) -> None:
    body = {"language": "xx", "unknown_token_indexes": []}
    r = client.post("/lessons/sample/complete", json=body, headers=auth())
    assert r.status_code == 422


def test_guess_success(client: TestClient, conn: MagicMock, monkeypatch, found) -> None:
    result = GuessResult("Hund", "hund", "dog", "Der Hund", Verdict.RIGHT, "Well done.")
    monkeypatch.setattr("tutor_api.lessons.submit_story_guess", lambda *a: result)
    r = client.post(f"/lessons/{SID}/guesses", json=GUESS, headers=auth())
    assert r.status_code == 200
    assert r.json()["verdict"] == "right"
    conn.commit.assert_called_once()


def test_guess_unknown_story_is_404(client: TestClient, conn: MagicMock, monkeypatch) -> None:
    monkeypatch.setattr("tutor_api.lessons.get_saved_story", lambda *a: None)
    assert client.post(f"/lessons/{SID}/guesses", json=GUESS, headers=auth()).status_code == 404
    conn.commit.assert_not_called()


@pytest.mark.parametrize(
    ("error", "status"),
    [(ValueError("bad"), 422), (JudgeError("x"), 502), (GeminiError("x"), 502)],
)
def test_guess_errors(client: TestClient, conn: MagicMock, monkeypatch, found, error, status):
    monkeypatch.setattr("tutor_api.lessons.submit_story_guess", raiser(error))
    r = client.post(f"/lessons/{SID}/guesses", json=GUESS, headers=auth())
    assert r.status_code == status
    conn.commit.assert_not_called()


def test_complete_success(client: TestClient, conn: MagicMock, monkeypatch, found) -> None:
    monkeypatch.setattr(
        "tutor_api.lessons.complete_story_lesson", lambda *a: LessonCompletion(3, 5)
    )
    body = {"unknown_token_indexes": [0]}
    r = client.post(f"/lessons/{SID}/complete", json=body, headers=auth())
    assert r.json() == {"session_number": 3, "words_seen": 5}
    conn.commit.assert_called_once()


def test_complete_unknown_story_is_404(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("tutor_api.lessons.get_saved_story", lambda *a: None)
    body = {"unknown_token_indexes": []}
    r = client.post(f"/lessons/{SID}/complete", json=body, headers=auth())
    assert r.status_code == 404


def test_complete_bad_index_is_422(client: TestClient, conn: MagicMock, monkeypatch, found):
    monkeypatch.setattr("tutor_api.lessons.complete_story_lesson", raiser(ValueError("range")))
    body = {"unknown_token_indexes": [99]}
    r = client.post(f"/lessons/{SID}/complete", json=body, headers=auth())
    assert r.status_code == 422
    conn.commit.assert_not_called()
