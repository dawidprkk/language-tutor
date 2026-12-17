import json
import os
import re
import time
import uuid
from collections.abc import Iterator

import jwt
import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from tutor_api.auth import get_key_resolver
from tutor_api.db import get_db
from tutor_api.lessons import get_llm_provider
from tutor_api.main import app
from tutor_core.levels import Level
from tutor_core.placement_generator import WORD_RANGES
from tutor_core.placement_store import get_placement_test

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")
pytestmark = needs_db

KEY = ec.generate_private_key(ec.SECP256R1())
SECRETS = {"hola amigo", "answer_index", "model_answer"}


class FakeProvider:
    """Writes a valid placement text for the level named in the prompt."""

    def complete(self, prompt: str) -> str:
        level = Level(re.search(r"CEFR level (\w+)", prompt).group(1))  # type: ignore[union-attr]
        words = " ".join(["palabra"] * WORD_RANGES[level][0])
        return json.dumps(
            {
                "text": words,
                "questions": [
                    {
                        "kind": "choice",
                        "question": "Q1?",
                        "options": ["a", "b", "c", "d"],
                        "answer_index": 0,
                    },
                    {"kind": "open", "question": "Q2?", "model_answer": "hola amigo"},
                    {
                        "kind": "choice",
                        "question": "Q3?",
                        "options": ["e", "f", "g", "h"],
                        "answer_index": 1,
                    },
                ],
            }
        )


class BrokenProvider:
    def complete(self, prompt: str) -> str:
        return "not json"


def headers(uid: uuid.UUID) -> dict[str, str]:
    claims = {"sub": str(uid), "aud": "authenticated", "exp": int(time.time()) + 3600}
    return {"Authorization": "Bearer " + jwt.encode(claims, KEY, algorithm="ES256")}


@pytest.fixture
def conn() -> Iterator[psycopg.Connection]:
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        yield c


@pytest.fixture
def client(conn: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.delenv("PLACEMENT_TESTS_PER_DAY", raising=False)
    app.dependency_overrides[get_key_resolver] = lambda: lambda _t: KEY.public_key()
    app.dependency_overrides[get_db] = lambda: conn
    app.dependency_overrides[get_llm_provider] = lambda: FakeProvider()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def created_users(conn: psycopg.Connection) -> Iterator[list[uuid.UUID]]:
    """Routes commit, so delete the users (and their rows, by cascade) afterwards."""
    users: list[uuid.UUID] = []
    yield users
    conn.rollback()
    for u in users:
        conn.execute("delete from auth.users where id = %s", (u,))
    conn.commit()


def make_user(conn: psycopg.Connection, users: list[uuid.UUID]) -> uuid.UUID:
    u = uuid.uuid4()
    conn.execute("insert into auth.users (id, email) values (%s, %s)", (u, f"{u}@example.com"))
    conn.commit()
    users.append(u)
    return u


@pytest.fixture
def uid(conn: psycopg.Connection, created_users: list[uuid.UUID]) -> uuid.UUID:
    return make_user(conn, created_users)


def start(client: TestClient, user: uuid.UUID) -> dict:
    r = client.post("/placement", json={"language": "es"}, headers=headers(user))
    assert r.status_code == 200, r.text
    return r.json()


def answer(client: TestClient, user: uuid.UUID, test_id: str, index: int, value):
    return client.post(
        f"/placement/{test_id}/answers",
        json={"question_index": index, "answer": value},
        headers=headers(user),
    )


def no_secrets(body: object) -> None:
    text = json.dumps(body)
    assert not any(s in text for s in SECRETS)


def test_requires_login(client: TestClient) -> None:
    assert client.post("/placement", json={"language": "es"}).status_code == 401
    assert client.get(f"/placement/{uuid.uuid4()}").status_code == 401


def test_start_returns_first_question(client: TestClient, uid: uuid.UUID) -> None:
    body = start(client, uid)
    assert body["question"]["index"] == 0
    assert body["question"]["level"] == "A0"
    assert body["result_level"] is None
    no_secrets(body)


def test_unknown_language_is_422(client: TestClient, uid: uuid.UUID) -> None:
    r = client.post("/placement", json={"language": "xx"}, headers=headers(uid))
    assert r.status_code == 422


def test_llm_failure_is_502(client: TestClient, uid: uuid.UUID) -> None:
    app.dependency_overrides[get_llm_provider] = lambda: BrokenProvider()
    r = client.post("/placement", json={"language": "es"}, headers=headers(uid))
    assert r.status_code == 502


def test_answer_until_finished_then_reload(
    client: TestClient, uid: uuid.UUID, conn: psycopg.Connection
) -> None:
    body = start(client, uid)
    test_id = body["test_id"]
    index = body["question"]["index"]
    item = get_placement_test(conn, uid, uuid.UUID(test_id)).items[index]
    first = answer(client, uid, test_id, index, item.question.answer_index)
    assert first.status_code == 200
    assert first.json()["correct"] is True
    no_secrets(first.json())
    index = first.json()["question"]["index"]

    reload = client.get(f"/placement/{test_id}", headers=headers(uid))
    assert reload.status_code == 200
    assert reload.json()["question"]["index"] == index
    no_secrets(reload.json())

    last = first.json()
    for _ in range(30):
        if last["question"] is None:
            break
        r = answer(client, uid, test_id, last["question"]["index"], None)
        assert r.status_code == 200, r.text
        no_secrets(r.json())
        last = r.json()
    assert last["question"] is None
    assert last["correct"] is False
    assert last["result_level"] in {level.value for level in Level}

    done = client.get(f"/placement/{test_id}", headers=headers(uid))
    assert done.json()["question"] is None
    assert done.json()["result_level"] == last["result_level"]
    no_secrets(done.json())


def test_answer_after_finished_is_422(client: TestClient, uid: uuid.UUID) -> None:
    body = start(client, uid)
    test_id = body["test_id"]
    last = {"question": body["question"]}
    while last["question"] is not None:
        last = answer(client, uid, test_id, last["question"]["index"], None).json()
    r = answer(client, uid, test_id, 0, None)
    assert r.status_code == 422


def test_wrong_question_index_is_422(client: TestClient, uid: uuid.UUID) -> None:
    test_id = start(client, uid)["test_id"]
    assert answer(client, uid, test_id, 2, None).status_code == 422


def test_other_students_test_is_404(
    client: TestClient, uid: uuid.UUID, conn: psycopg.Connection, created_users: list[uuid.UUID]
) -> None:
    other = make_user(conn, created_users)
    test_id = start(client, uid)["test_id"]
    assert client.get(f"/placement/{test_id}", headers=headers(other)).status_code == 404
    assert answer(client, other, test_id, 0, None).status_code == 404
    missing = uuid.uuid4()
    assert client.get(f"/placement/{missing}", headers=headers(uid)).status_code == 404


def test_daily_limit_is_429(
    client: TestClient, uid: uuid.UUID, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PLACEMENT_TESTS_PER_DAY", "1")
    start(client, uid)
    r = client.post("/placement", json={"language": "es"}, headers=headers(uid))
    assert r.status_code == 429
