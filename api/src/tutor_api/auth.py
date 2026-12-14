"""Verify Supabase access tokens and expose the logged-in user."""

import os
from collections.abc import Callable
from functools import lru_cache
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

AUDIENCE = "authenticated"
ALGORITHMS = ["RS256", "ES256", "EdDSA"]

# Takes a raw token, returns the public key that should have signed it.
KeyResolver = Callable[[str], Any]

_bearer = HTTPBearer(auto_error=False)


class User(BaseModel):
    id: str


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Invalid or missing access token",
        headers={"WWW-Authenticate": "Bearer"},
    )


@lru_cache(maxsize=1)
def _jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    # PyJWKClient caches the fetched key set.
    return jwt.PyJWKClient(jwks_url, cache_keys=True)


def get_key_resolver() -> KeyResolver:
    """Key source for token checks. Tests override this to avoid the network."""
    base = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    if not base:
        raise HTTPException(status_code=500, detail="SUPABASE_URL is not configured")
    client = _jwks_client(f"{base}/auth/v1/.well-known/jwks.json")
    return lambda token: client.get_signing_key_from_jwt(token).key


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    resolve_key: Annotated[KeyResolver, Depends(get_key_resolver)],
) -> User:
    """Require a valid Supabase access token. Responds 401 otherwise."""
    if credentials is None:
        raise _unauthorized()
    token = credentials.credentials
    try:
        key = resolve_key(token)
        claims = jwt.decode(
            token,
            key,
            algorithms=ALGORITHMS,
            audience=AUDIENCE,
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise _unauthorized() from exc
    return User(id=str(claims["sub"]))
