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
from tutor_core.judge import Verdict
from tutor_core.lemmas import Token
from tutor_core.lessons import Lesson
from tutor_core.levels import Level
from tutor_core.limits import DailyLimitError
from tutor_core.submit import GuessResult

KEY = ec.generate_private_key(ec.SECP256R1())
SID = uuid.uuid4()
LESSON = Lesson(
    story_id=str(SID),
    language="de",
    title="Titel",
    level=Level.A1,
    tokens=[Token("Hund", "hund", "NOUN", True, "")],
    questions=[],
)
RESULT = GuessResult("Hund", "hund", "dog", "Der Hund", Verdict.RIGHT, "Well done.")

# (url, body, check name, core function called after the check)
ROUTES = [
    ("/lessons", {"language": "de"}, "check_story_limit", "create_story_lesson"),
    (
        "/lessons/sample/guesses",
        {"language": "de", "token_index": 1, "guess": "dog"},
        "check_guess_limit",
        "submit_sample_guess",
    ),
    (
        f"/lessons/{SID}/guesses",
        {"token_index": 0, "guess": "dog"},
        "check_guess_limit",
        "submit_story_guess",
    ),
]


def auth() -> dict[str, str]:
    claims = {"sub": str(uuid.uuid4()), "aud": "authenticated", "exp": int(time.time()) + 3600}
    return {"Authorization": "Bearer " + jwt.encode(claims, KEY, algorithm="ES256")}


@pytest.fixture
def conn() -> MagicMock:
    return MagicMock()


@pytest.fixture
def llm() -> MagicMock:
    return MagicMock()


@pytest.fixture
def client(
    conn: MagicMock, llm: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    app.dependency_overrides[get_key_resolver] = lambda: lambda _t: KEY.public_key()
    app.dependency_overrides[get_db] = lambda: conn
    app.dependency_overrides[get_llm_provider] = lambda: llm
    monkeypatch.setattr("tutor_api.lessons.get_saved_story", lambda *a: object())
    yield TestClient(app)
    app.dependency_overrides.clear()


def reached(*_: object) -> None:
    raise DailyLimitError("things", 5)


@pytest.mark.parametrize(("url", "body", "check", "action"), ROUTES)
def test_over_limit_is_429(
    client: TestClient,
    conn: MagicMock,
    llm: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
    url: str,
    body: dict,
    check: str,
    action: str,
) -> None:
    monkeypatch.setattr(f"tutor_api.lessons.{check}", reached)
    called: list[object] = []
    monkeypatch.setattr(f"tutor_api.lessons.{action}", lambda *a: called.append(a))
    r = client.post(url, json=body, headers=auth())
    assert r.status_code == 429
    assert "limit" in r.json()["detail"].lower()
    assert called == []
    llm.complete.assert_not_called()
    conn.commit.assert_not_called()


@pytest.mark.parametrize(("url", "body", "check", "action"), ROUTES)
def test_under_limit_works(
    client: TestClient,
    conn: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
    url: str,
    body: dict,
    check: str,
    action: str,
) -> None:
    checked: list[object] = []
    monkeypatch.setattr(f"tutor_api.lessons.{check}", lambda *a: checked.append(a))
    monkeypatch.setattr(
        f"tutor_api.lessons.{action}",
        lambda *a: LESSON if action == "create_story_lesson" else RESULT,
    )
    r = client.post(url, json=body, headers=auth())
    assert r.status_code == 200
    assert len(checked) == 1
    assert checked[0][0] is conn
    conn.commit.assert_called_once()


def test_429_is_documented() -> None:
    paths = app.openapi()["paths"]
    for path in ("/lessons", "/lessons/sample/guesses", "/lessons/{story_id}/guesses"):
        assert "429" in paths[path]["post"]["responses"]
