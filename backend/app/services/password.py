# Nghiệp vụ mật khẩu: đổi mật khẩu, quên và đặt lại mật khẩu.
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.config import settings
from app.crud import password_reset as reset_crud
from app.crud import user as user_crud
from app.models.password_reset import PasswordResetToken
from app.models.user import User
from app.services.auth import AuthError

logger = logging.getLogger(__name__)


# Thông tin email cần gửi sau khi tạo token.
@dataclass(frozen=True)
class ResetEmail:
    to: str
    name: str
    link: str


# Thời điểm hiện tại theo UTC.
def _now() -> datetime:
    return datetime.now(UTC)


# Gán mật khẩu mới và vô hiệu các phiên cũ.
def _apply_new_password(user: User, new_password: str, now: datetime) -> None:
    user.hashed_password = security.hash_password(new_password)
    user.password_changed_at = now
    user.token_version += 1


# Che bớt email khi hiển thị.
def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    shown = local[:2] if len(local) > 2 else local[:1]
    return f"{shown}{'*' * max(1, len(local) - len(shown))}@{domain}"


# Đổi mật khẩu sau khi kiểm tra mật khẩu cũ.
async def change_password(db: AsyncSession, user: User, current_password: str, new_password: str) -> User:
    if not security.verify_password(current_password, user.hashed_password):
        raise AuthError("Current password is incorrect", 400)
    if security.verify_password(new_password, user.hashed_password):
        raise AuthError("New password must be different from the current password", 400)
    now = _now()
    _apply_new_password(user, new_password, now)
    await reset_crud.invalidate_all(db, user.id, now)
    return await user_crud.save(db, user)


# Tạo token đặt lại nếu hợp lệ, trả về email cần gửi.
async def request_reset(db: AsyncSession, email: str, ip: str | None) -> ResetEmail | None:
    user = await user_crud.get_by_email(db, email)
    if user is None or not user.is_active:
        return None

    now = _now()
    if await reset_crud.count_recent(db, user.id, now - timedelta(hours=1)) >= settings.PASSWORD_RESET_MAX_PER_HOUR:
        logger.info("Password reset throttled for user_id=%s", user.id)
        return None

    await reset_crud.invalidate_all(db, user.id, now)
    raw, token_hash = security.generate_one_time_token()
    reset_crud.add(
        db,
        user_id=user.id,
        token_hash=token_hash,
        ttl=timedelta(minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES),
        now=now,
        ip=ip,
    )
    await reset_crud.purge_expired(db, now - timedelta(days=7))
    await db.commit()
    return ResetEmail(
        to=user.email,
        name=user.full_name or user.username,
        link=f"{settings.PUBLIC_APP_URL}/reset-password?token={raw}",
    )


# Tìm token còn hạn và chưa dùng.
async def _load_valid_token(db: AsyncSession, raw: str, *, for_update: bool) -> tuple[PasswordResetToken, User]:
    token = await reset_crud.get_by_hash(db, security.hash_one_time_token(raw), for_update=for_update)
    if token is None or token.used_at is not None:
        raise AuthError("This reset link is invalid or has already been used", 400)
    if token.expires_at <= _now():
        raise AuthError("This reset link has expired", 400)
    user = await user_crud.get_by_id(db, token.user_id)
    if user is None or not user.is_active:
        raise AuthError("This reset link is invalid or has already been used", 400)
    return token, user


# Kiểm tra token và trả về email đã che.
async def verify_reset_token(db: AsyncSession, raw: str) -> str:
    _, user = await _load_valid_token(db, raw, for_update=False)
    return mask_email(user.email)


# Đặt mật khẩu mới bằng token.
async def reset_password(db: AsyncSession, raw: str, new_password: str) -> User:
    token, user = await _load_valid_token(db, raw, for_update=True)
    now = _now()
    _apply_new_password(user, new_password, now)
    token.used_at = now
    await reset_crud.invalidate_all(db, user.id, now)
    return await user_crud.save(db, user)
