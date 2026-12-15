import os
import time
import uuid
from collections.abc import Iterator
from unittest.mock import MagicMock

import jwt
import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from tutor_api.auth import get_key_resolver
from tutor_api.db import get_db
from tutor_api.main import app

KEY = ec.generate_private_key(ec.SECP256R1())
needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")


def auth(user_id: uuid.UUID) -> dict[str, str]:
    claims = {"sub": str(user_id), "aud": "authenticated", "exp": int(time.time()) + 3600}
    token = jwt.encode(claims, KEY, algorithm="ES256")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_key_resolver] = lambda: lambda _token: KEY.public_key()
    app.dependency_overrides[get_db] = lambda: MagicMock()
    yield TestClient(app)
    app.dependency_overrides.clear()


ENDPOINTS = [
    ("get", "/me/profile", None),
    ("put", "/me/profile", {"native_language": "en"}),
    ("get", "/me/enrollments", None),
    ("put", "/me/enrollments/de", {"level": "A1"}),
]


@pytest.mark.parametrize(("method", "path", "body"), ENDPOINTS)
def test_requires_token(client: TestClient, method: str, path: str, body: dict | None) -> None:
    assert client.request(method, path, json=body).status_code == 401
    bad = {"Authorization": "Bearer nope"}
    assert client.request(method, path, json=body, headers=bad).status_code == 401


def test_bad_language_code_is_422(client: TestClient) -> None:
    h = auth(uuid.uuid4())
    assert client.put("/me/profile", json={"native_language": "xx"}, headers=h).status_code == 422
    r = client.put("/me/enrollments/xx", json={"level": "A1"}, headers=h)
    assert r.status_code == 422


def test_bad_level_is_422(client: TestClient) -> None:
    h = auth(uuid.uuid4())
    assert client.put("/me/enrollments/de", json={"level": "Z9"}, headers=h).status_code == 422
    assert client.put("/me/enrollments/de", json={}, headers=h).status_code == 422


@pytest.fixture
def db_client() -> Iterator[tuple[TestClient, psycopg.Connection]]:
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    app.dependency_overrides[get_key_resolver] = lambda: lambda _token: KEY.public_key()
    app.dependency_overrides[get_db] = lambda: conn
    try:
        yield TestClient(app), conn
    finally:
        app.dependency_overrides.clear()
        conn.rollback()
        conn.close()


def make_user(conn: psycopg.Connection) -> uuid.UUID:
    u = uuid.uuid4()
    conn.execute("insert into auth.users (id, email) values (%s, %s)", (u, f"{u}@example.com"))
    return u


@needs_db
def test_round_trip_and_isolation(db_client: tuple[TestClient, psycopg.Connection]) -> None:
    client, conn = db_client
    a, b = make_user(conn), make_user(conn)

    assert client.get("/me/profile", headers=auth(a)).json() == {"native_language": None}
    r = client.put("/me/profile", json={"native_language": "en"}, headers=auth(a))
    assert r.status_code == 200
    r = client.put("/me/enrollments/de", json={"level": "b1"}, headers=auth(a))
    assert r.json() == {"target_language": "de", "level": "B1", "level_source": "manual"}

    assert client.get("/me/profile", headers=auth(a)).json() == {"native_language": "en"}
    assert len(client.get("/me/enrollments", headers=auth(a)).json()) == 1

    assert client.get("/me/profile", headers=auth(b)).json() == {"native_language": None}
    assert client.get("/me/enrollments", headers=auth(b)).json() == []


def test_words_requires_token(client: TestClient) -> None:
    assert client.get("/me/words?language=de").status_code == 401


def test_words_bad_input_is_422(client: TestClient) -> None:
    h = auth(uuid.uuid4())
    assert client.get("/me/words?language=de&filter=nope", headers=h).status_code == 422
    assert client.get("/me/words?language=xx", headers=h).status_code == 422
    assert client.get("/me/words", headers=h).status_code == 422


@needs_db
def test_words_endpoint(db_client: tuple[TestClient, psycopg.Connection]) -> None:
    from tutor_core import sessions, word_state
    from tutor_core.exposures import ExposureType

    client, conn = db_client
    a, b = make_user(conn), make_user(conn)
    s = sessions.start_session(conn, a, "de", "lesson")
    item = word_state.ExposureItem("Haus", ExposureType.SEEN)
    word_state.record_exposures(conn, a, s.id, "de", [item])
    r = client.get("/me/words?language=de", headers=auth(a))
    assert r.status_code == 200
    [word] = r.json()
    assert word["lemma"] == "Haus"
    assert word["timeline"] == [s.number]
    assert word["status"] == "learning"
    assert client.get("/me/words?language=de&filter=struggling", headers=auth(a)).json() == []
    assert client.get("/me/words?language=de", headers=auth(b)).json() == []
