"""Async engine + session factory.

The database is hosted separately (its own VPS or a managed provider), so connection
options — SSL, PgBouncer compatibility, pool size — all come from settings.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings


def build_engine(*, pooled: bool = True) -> AsyncEngine:
    kwargs: dict[str, object] = {"pool_pre_ping": True, "connect_args": settings.db_connect_args()}
    if pooled:
        kwargs.update(
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            pool_recycle=1800,  # managed DBs/proxies drop idle connections
        )
    else:
        kwargs["poolclass"] = NullPool
    return create_async_engine(settings.SQLALCHEMY_DATABASE_URI, **kwargs)  # type: ignore[arg-type]


engine = build_engine()

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
