"""Password hashing and JWT helpers.

Token design
------------
* Access token  — short-lived (minutes), sent as `Authorization: Bearer <token>`.
* Refresh token — long-lived (days), stored in an HttpOnly cookie, only accepted by /auth/refresh.
Each token carries a `type` claim so a refresh token can never be used as an access token
(and vice-versa), a `ver` claim matched against users.token_version (bumped on password
change/reset to revoke every existing session), plus a unique `jti`.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class TokenType(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"


class TokenError(Exception):
    """Raised when a JWT is invalid, expired, or of the wrong type."""


# ---------- Passwords ----------
def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# ---------- JWT ----------
def _create_token(subject: str, token_type: TokenType, expires_delta: timedelta, extra: dict[str, Any] | None = None) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type.value,
        "iat": now,
        "exp": now + expires_delta,
        "jti": uuid.uuid4().hex,
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user_uuid: str, role: str, version: int) -> str:
    return _create_token(
        user_uuid,
        TokenType.ACCESS,
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        extra={"role": role, "ver": version},
    )


def create_refresh_token(user_uuid: str, version: int) -> str:
    return _create_token(
        user_uuid,
        TokenType.REFRESH,
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        extra={"ver": version},
    )


# ---------- One-time tokens (password reset) ----------
def generate_one_time_token() -> tuple[str, str]:
    """Return (raw_token_for_the_link, sha256_hash_to_store)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_one_time_token(raw)


def hash_one_time_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def decode_token(token: str, expected_type: TokenType) -> dict[str, Any]:
    try:
        payload: dict[str, Any] = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError as exc:
        raise TokenError("Invalid or expired token") from exc
    if payload.get("type") != expected_type.value or not payload.get("sub"):
        raise TokenError("Wrong token type")
    return payload
