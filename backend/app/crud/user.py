# Truy vấn bảng users.
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserRole


# Tìm người dùng theo uuid.
async def get_by_uuid(db: AsyncSession, user_uuid: uuid.UUID) -> User | None:
    return await db.scalar(select(User).where(User.uuid == user_uuid))


# Tìm người dùng theo id.
async def get_by_id(db: AsyncSession, user_id: int) -> User | None:
    return await db.get(User, user_id)


# Tìm người dùng theo email.
async def get_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(User.email == email.lower()))


# Tìm người dùng theo username.
async def get_by_username(db: AsyncSession, username: str) -> User | None:
    return await db.scalar(select(User).where(User.username == username.lower()))


# Tìm người dùng theo email hoặc username.
async def get_by_login(db: AsyncSession, identifier: str) -> User | None:
    ident = identifier.strip().lower()
    return await db.scalar(select(User).where(or_(User.email == ident, User.username == ident)))


# Tạo người dùng mới.
async def create(
    db: AsyncSession,
    *,
    email: str,
    username: str,
    hashed_password: str,
    full_name: str | None = None,
    role: UserRole = UserRole.USER,
) -> User:
    user = User(
        email=email.lower(),
        username=username.lower(),
        hashed_password=hashed_password,
        full_name=full_name,
        role=role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


# Danh sách người dùng có phân trang.
async def list_users(
    db: AsyncSession, *, skip: int = 0, limit: int = 50, search: str | None = None
) -> tuple[list[User], int]:
    stmt = select(User)
    count_stmt = select(func.count()).select_from(User)
    if search:
        pattern = f"%{search.lower()}%"
        cond = or_(User.email.ilike(pattern), User.username.ilike(pattern), User.full_name.ilike(pattern))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    total = await db.scalar(count_stmt) or 0
    rows = await db.scalars(stmt.order_by(User.id).offset(skip).limit(limit))
    return list(rows), total


# Đếm số admin đang hoạt động.
async def count_active_admins(db: AsyncSession) -> int:
    return (
        await db.scalar(
            select(func.count()).select_from(User).where(User.role == UserRole.ADMIN, User.is_active.is_(True))
        )
        or 0
    )


# Lưu thay đổi của người dùng.
async def save(db: AsyncSession, user: User) -> User:
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user
