"""Admin-side user management rules."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import user as user_crud
from app.models.user import User, UserRole
from app.schemas.user import UserAdminUpdate
from app.services.auth import AuthError


async def update_user(db: AsyncSession, *, actor: User, target: User, data: UserAdminUpdate) -> User:
    changes = data.model_dump(exclude_unset=True)

    removes_admin = target.role == UserRole.ADMIN and (
        changes.get("role") == UserRole.USER or changes.get("is_active") is False
    )
    if removes_admin:
        if target.id == actor.id:
            raise AuthError("You cannot demote or deactivate your own admin account", 400)
        if await user_crud.count_active_admins(db) <= 1:
            raise AuthError("At least one active admin must remain", 400)

    for field, value in changes.items():
        setattr(target, field, value)
    return await user_crud.save(db, target)
