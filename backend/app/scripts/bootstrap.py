"""Run once at container start (after migrations): seeds the first admin from env vars."""

import asyncio

from app.db.session import AsyncSessionLocal, engine
from app.services.auth import bootstrap_admin


async def main() -> None:
    async with AsyncSessionLocal() as db:
        await bootstrap_admin(db)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
