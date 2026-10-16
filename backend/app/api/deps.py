"""Reusable FastAPI dependencies: DB session, current user, role guards (RBAC).

Usage:
    @router.get("/me")
    async def me(user: CurrentUser): ...

    @router.get("/admin-only", dependencies=[Depends(require_roles(UserRole.ADMIN))])
    async def admin_only(): ...

    # or, when you need the admin object itself:
    async def handler(admin: AdminUser): ...
"""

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


async def get_current_user(db: DbSession, token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    try:
        payload = security.decode_token(token, security.TokenType.ACCESS)
        user_uuid = uuid.UUID(payload["sub"])
    except (security.TokenError, ValueError):
        raise _credentials_exception from None

    # Role is re-read from the DB on every request, so a demotion/ban takes effect
    # immediately instead of waiting for the access token to expire.
    user = await user_crud.get_by_uuid(db, user_uuid)
    if user is None or payload.get("ver", 0) != user.token_version:
        # unknown user, or token issued before the last password change/reset
        raise _credentials_exception
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole) -> Callable[[User], Awaitable[User]]:
    """Dependency factory: allow only users whose role is in `roles`."""
    allowed = set(roles)

    async def _checker(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return _checker


AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]


def client_ip(request: Request) -> str:
    """Real client IP (uvicorn runs with --proxy-headers behind Nginx)."""
    return request.client.host if request.client else "unknown"
