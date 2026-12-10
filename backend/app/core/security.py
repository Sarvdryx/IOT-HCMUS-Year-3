# Băm mật khẩu, tạo và giải mã JWT, tạo token dùng một lần.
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


# Loại JWT: access hoặc refresh.
class TokenType(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"


# Lỗi khi JWT sai, hết hạn hoặc sai loại.
class TokenError(Exception):
    ...


# Băm mật khẩu bằng bcrypt.
def hash_password(password: str) -> str:
    return pwd_context.hash(password)


# So khớp mật khẩu với bản băm.
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# Tạo JWT có hạn dùng và loại cho trước.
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


# Tạo access token ngắn hạn.
def create_access_token(user_uuid: str, role: str, version: int) -> str:
    return _create_token(
        user_uuid,
        TokenType.ACCESS,
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        extra={"role": role, "ver": version},
    )


# Tạo refresh token dài hạn.
def create_refresh_token(user_uuid: str, version: int) -> str:
    return _create_token(
        user_uuid,
        TokenType.REFRESH,
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        extra={"ver": version},
    )


# Tạo token ngẫu nhiên cho link và bản băm để lưu.
def generate_one_time_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hash_one_time_token(raw)


# Băm token dùng một lần bằng SHA-256.
def hash_one_time_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# Giải mã JWT và kiểm tra đúng loại.
def decode_token(token: str, expected_type: TokenType) -> dict[str, Any]:
    try:
        payload: dict[str, Any] = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError as exc:
        raise TokenError("Invalid or expired token") from exc
    if payload.get("type") != expected_type.value or not payload.get("sub"):
        raise TokenError("Wrong token type")
    return payload
