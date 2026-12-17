import json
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
from tutor_core.levels import Level
from tutor_core.limits import DailyLimitError, get_limit
from tutor_core.profiles import Enrollment

URL = "/lessons/sample/talk"
KEY = ec.generate_private_key(ec.SECP256R1())
SECRET = "test-secret-that-is-long-enough-for-hs256"
USER = uuid.uuid4()
CONN = MagicMock()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("LIVEKIT_URL", "wss://example.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "test-key")
    monkeypatch.setenv("LIVEKIT_API_SECRET", SECRET)
    rows = [Enrollment(USER, "pl", Level.B1, "manual")]
    monkeypatch.setattr("tutor_core.talks.list_enrollments", lambda *_: rows)
    app.dependency_overrides[get_key_resolver] = lambda: lambda _token: KEY.public_key()
    app.dependency_overrides[get_db] = lambda: CONN
    CONN.reset_mock()
    monkeypatch.setattr("tutor_api.talks.check_talk_limit", lambda *_: None)
    yield TestClient(app)
    app.dependency_overrides.clear()


def start(client: TestClient, language: str = "pl"):
    claims = {"sub": str(USER), "aud": "authenticated", "exp": int(time.time()) + 3600}
    headers = {"Authorization": f"Bearer {jwt.encode(claims, KEY, algorithm='ES256')}"}
    return client.post(URL, json={"language": language}, headers=headers)


def claims_of(response) -> dict:
    return jwt.decode(response.json()["token"], SECRET, algorithms=["HS256"])


def test_requires_login(client: TestClient) -> None:
    assert client.post(URL, json={"language": "pl"}).status_code == 401


def test_token_starts_the_tutor_at_the_students_level(client: TestClient) -> None:
    r = start(client)
    assert r.status_code == 200
    assert r.json()["url"] == "wss://example.livekit.cloud"
    assert r.json()["limit_seconds"] == 300
    (tutor,) = claims_of(r)["roomConfig"]["agents"]
    assert tutor["agentName"] == "tutor"
    assert json.loads(tutor["metadata"]) == {"language": "pl", "level": "B1"}


def test_token_is_short_and_allows_only_the_microphone(client: TestClient) -> None:
    claims = claims_of(start(client))
    assert claims["sub"] == str(USER)
    assert claims["exp"] - time.time() <= 121
    grants = claims["video"]
    assert grants["roomJoin"] is True
    assert grants["canPublishSources"] == ["microphone"]
    assert grants["canPublishData"] is False
    assert not grants.get("roomAdmin") and not grants.get("roomCreate")


def test_every_talk_gets_its_own_room(client: TestClient) -> None:
    rooms = {claims_of(start(client))["video"]["room"] for _ in range(2)}
    assert len(rooms) == 2


def test_unknown_language_is_422(client: TestClient) -> None:
    assert start(client, "xx").status_code == 422


def test_without_livekit_keys_is_503(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LIVEKIT_API_SECRET")
    assert start(client).status_code == 503


def test_talk_is_saved_and_committed(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    saved: list[tuple] = []
    monkeypatch.setattr("tutor_api.talks.save_talk", lambda *a: saved.append(a))
    assert start(client).status_code == 200
    ((conn, user_id, brief),) = saved
    assert conn is CONN
    assert user_id == USER
    assert (brief.language.code, brief.level) == ("pl", Level.B1)
    CONN.commit.assert_called_once()


def test_over_limit_is_429_and_saves_nothing(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def reached(*_: object) -> None:
        raise DailyLimitError("TALKS_PER_DAY", 1)

    saved: list[tuple] = []
    monkeypatch.setattr("tutor_api.talks.check_talk_limit", reached)
    monkeypatch.setattr("tutor_api.talks.save_talk", lambda *a: saved.append(a))
    r = start(client)
    assert r.status_code == 429
    assert "limit" in r.json()["detail"].lower()
    assert saved == []
    CONN.commit.assert_not_called()


def test_without_livekit_keys_saves_nothing(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved: list[tuple] = []
    monkeypatch.setattr("tutor_api.talks.save_talk", lambda *a: saved.append(a))
    monkeypatch.delenv("LIVEKIT_URL")
    assert start(client).status_code == 503
    assert saved == []
    CONN.commit.assert_not_called()


def test_bad_limit_setting_is_500_without_the_setting_name(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: object) -> None:
        get_limit("TALKS_PER_DAY")

    monkeypatch.setenv("TALKS_PER_DAY", "lots")
    monkeypatch.setattr("tutor_api.talks.check_talk_limit", broken)
    claims = {"sub": str(USER), "aud": "authenticated", "exp": int(time.time()) + 3600}
    token = jwt.encode(claims, KEY, algorithm="ES256")
    r = TestClient(app, raise_server_exceptions=False).post(
        URL, json={"language": "pl"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 500
    assert "TALKS_PER_DAY" not in r.text
