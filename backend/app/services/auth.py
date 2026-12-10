# Nghiệp vụ xác thực: đăng ký, đăng nhập, cấp và làm mới token, tạo admin đầu tiên.
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.config import settings
from app.crud import user as user_crud
from app.models.user import User, UserRole
from app.schemas.user import UserCreate

logger = logging.getLogger(__name__)


# Lỗi nghiệp vụ kèm mã HTTP.
class AuthError(Exception):
    # Lưu thông báo và mã HTTP.
    def __init__(self, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


# Cặp access token và refresh token.
@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    expires_in: int
    user: User


_DUMMY_HASH = security.hash_password(uuid.uuid4().hex)


# Tạo tài khoản mới sau khi kiểm tra trùng.
async def register(db: AsyncSession, data: UserCreate) -> User:
    if await user_crud.get_by_email(db, data.email):
        raise AuthError("Email is already registered", 409)
    if await user_crud.get_by_username(db, data.username):
        raise AuthError("Username is already taken", 409)
    try:
        return await user_crud.create(
            db,
            email=data.email,
            username=data.username,
            hashed_password=security.hash_password(data.password),
            full_name=data.full_name,
            role=UserRole.USER,
        )
    except IntegrityError as exc:
        await db.rollback()
        raise AuthError("Email or username already exists", 409) from exc


# Kiểm tra thông tin đăng nhập.
async def authenticate(db: AsyncSession, identifier: str, password: str) -> User:
    user = await user_crud.get_by_login(db, identifier)
    if user is None:
        security.verify_password(password, _DUMMY_HASH)
        raise AuthError("Incorrect username/email or password", 401)
    if not security.verify_password(password, user.hashed_password):
        raise AuthError("Incorrect username/email or password", 401)
    if not user.is_active:
        raise AuthError("Account is disabled", 403)
    return user


# Cấp cặp token cho người dùng.
def issue_tokens(user: User) -> TokenPair:
    return TokenPair(
        access_token=security.create_access_token(str(user.uuid), user.role.value, user.token_version),
        refresh_token=security.create_refresh_token(str(user.uuid), user.token_version),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user,
    )


# Kiểm tra refresh token và cấp cặp token mới.
async def refresh(db: AsyncSession, refresh_token: str | None) -> TokenPair:
    if not refresh_token:
        raise AuthError("Missing refresh token", 401)
    try:
        payload = security.decode_token(refresh_token, security.TokenType.REFRESH)
        user_uuid = uuid.UUID(payload["sub"])
    except (security.TokenError, ValueError) as exc:
        raise AuthError("Invalid refresh token", 401) from exc

    user = await user_crud.get_by_uuid(db, user_uuid)
    if user is None or not user.is_active:
        raise AuthError("Invalid refresh token", 401)
    if payload.get("ver", 0) != user.token_version:
        raise AuthError("Session expired, please sign in again", 401)
    return issue_tokens(user)


# Tạo admin đầu tiên từ biến môi trường nếu chưa có.
async def bootstrap_admin(db: AsyncSession) -> None:
    if not settings.FIRST_ADMIN_EMAIL or not settings.FIRST_ADMIN_PASSWORD:
        return
    if await user_crud.get_by_email(db, settings.FIRST_ADMIN_EMAIL):
        return
    if await user_crud.get_by_username(db, settings.FIRST_ADMIN_USERNAME):
        logger.warning("Skipping admin bootstrap: username %r is already taken", settings.FIRST_ADMIN_USERNAME)
        return
    try:
        await user_crud.create(
            db,
            email=settings.FIRST_ADMIN_EMAIL,
            username=settings.FIRST_ADMIN_USERNAME,
            hashed_password=security.hash_password(settings.FIRST_ADMIN_PASSWORD),
            full_name="System Administrator",
            role=UserRole.ADMIN,
        )
        logger.info("Created initial admin %r", settings.FIRST_ADMIN_EMAIL)
    except IntegrityError:
        await db.rollback()
