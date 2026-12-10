# Các dependency dùng chung cho endpoint: lấy người dùng hiện tại, kiểm tra quyền, lấy IP.
import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.config import settings
from app.crud import user as user_crud
from app.db.session import get_db
from app.models.user import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login")

DbSession = Annotated[AsyncSession, Depends(get_db)]

_credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


# Giải mã access token và trả về người dùng đang đăng nhập.
async def get_current_user(db: DbSession, token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    try:
        payload = security.decode_token(token, security.TokenType.ACCESS)
        user_uuid = uuid.UUID(payload["sub"])
    except (security.TokenError, ValueError):
        raise _credentials_exception from None

    user = await user_crud.get_by_uuid(db, user_uuid)
    if user is None or payload.get("ver", 0) != user.token_version:
        raise _credentials_exception
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


# Tạo dependency chỉ cho phép các vai trò được liệt kê.
def require_roles(*roles: UserRole) -> Callable[[User], Awaitable[User]]:
    allowed = set(roles)

    # Từ chối nếu vai trò người dùng không nằm trong danh sách.
    async def _checker(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return _checker


AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]


# Lấy IP thật của client phía sau Nginx.
def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
