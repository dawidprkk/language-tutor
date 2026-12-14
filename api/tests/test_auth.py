import time
from collections.abc import Iterator

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from tutor_api.auth import get_key_resolver
from tutor_api.main import app

USER_ID = "11111111-2222-3333-4444-555555555555"
KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())


def make_token(
    key: ec.EllipticCurvePrivateKey = KEY,
    aud: str = "authenticated",
    exp_offset: int = 3600,
) -> str:
    claims = {"sub": USER_ID, "aud": aud, "exp": int(time.time()) + exp_offset}
    return jwt.encode(claims, key, algorithm="ES256")


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_key_resolver] = lambda: lambda _token: KEY.public_key()
    yield TestClient(app)
    app.dependency_overrides.clear()


def get_me(client: TestClient, token: str | None) -> int:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.get("/me", headers=headers).status_code


def test_valid_token_returns_user_id(client: TestClient) -> None:
    response = client.get("/me", headers={"Authorization": f"Bearer {make_token()}"})
    assert response.status_code == 200
    assert response.json() == {"id": USER_ID}


def test_missing_header_is_401(client: TestClient) -> None:
    assert get_me(client, None) == 401


def test_expired_token_is_401(client: TestClient) -> None:
    assert get_me(client, make_token(exp_offset=-60)) == 401


def test_bad_signature_is_401(client: TestClient) -> None:
    assert get_me(client, make_token(key=OTHER_KEY)) == 401


def test_wrong_audience_is_401(client: TestClient) -> None:
    assert get_me(client, make_token(aud="anon")) == 401


def test_garbage_token_is_401(client: TestClient) -> None:
    assert get_me(client, "not-a-jwt") == 401
