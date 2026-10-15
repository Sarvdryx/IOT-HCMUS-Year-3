"""/admin — every route here requires role=admin (enforced once at router level)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.deps import AdminUser, DbSession, require_roles
from app.crud import user as user_crud
from app.models.user import User, UserRole
from app.schemas.user import UserAdminUpdate, UserListResponse, UserRead
from app.services import user_admin
from app.services.auth import AuthError

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)


class AdminStats(BaseModel):
    total_users: int
    active_users: int
    admins: int


@router.get("/stats", response_model=AdminStats)
async def stats(db: DbSession) -> AdminStats:
    row = (
        await db.execute(
            select(
                func.count(),
                func.count().filter(User.is_active.is_(True)),
                func.count().filter(User.role == UserRole.ADMIN),
            ).select_from(User)
        )
    ).one()
    return AdminStats(total_users=row[0], active_users=row[1], admins=row[2])


@router.get("/users", response_model=UserListResponse)
async def list_users(
    db: DbSession,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=100)] = None,
) -> UserListResponse:
    users, total = await user_crud.list_users(db, skip=skip, limit=limit, search=search)
    return UserListResponse(items=[UserRead.model_validate(u) for u in users], total=total)


@router.patch("/users/{user_uuid}", response_model=UserRead)
async def update_user(user_uuid: uuid.UUID, data: UserAdminUpdate, db: DbSession, admin: AdminUser) -> UserRead:
    target = await user_crud.get_by_uuid(db, user_uuid)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    try:
        updated = await user_admin.update_user(db, actor=admin, target=target, data=data)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return UserRead.model_validate(updated)
