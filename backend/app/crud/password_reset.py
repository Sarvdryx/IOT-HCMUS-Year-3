"""Data access for password-reset tokens."""

from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.password_reset import PasswordResetToken


async def count_recent(db: AsyncSession, user_id: int, since: datetime) -> int:
    return (
        await db.scalar(
            select(func.count())
            .select_from(PasswordResetToken)
            .where(PasswordResetToken.user_id == user_id, PasswordResetToken.created_at >= since)
        )
        or 0
    )


async def invalidate_all(db: AsyncSession, user_id: int, now: datetime) -> None:
    """Mark every still-unused token of the user as used (only the newest link should work)."""
    await db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user_id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )


def add(db: AsyncSession, *, user_id: int, token_hash: str, ttl: timedelta, now: datetime, ip: str | None) -> None:
    db.add(PasswordResetToken(user_id=user_id, token_hash=token_hash, expires_at=now + ttl, requested_ip=ip))


async def get_by_hash(db: AsyncSession, token_hash: str, *, for_update: bool = False) -> PasswordResetToken | None:
    stmt = select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    if for_update:
        stmt = stmt.with_for_update()  # serialise concurrent submits of the same link
    return await db.scalar(stmt)


async def purge_expired(db: AsyncSession, older_than: datetime) -> None:
    """Housekeeping: drop tokens that expired a while ago."""
    await db.execute(delete(PasswordResetToken).where(PasswordResetToken.expires_at < older_than))
