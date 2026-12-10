# Lệnh tạo admin đầu tiên khi container khởi động.
import asyncio

from app.db.session import AsyncSessionLocal, engine
from app.services.auth import bootstrap_admin


# Tạo admin đầu tiên nếu có cấu hình.
async def main() -> None:
    async with AsyncSessionLocal() as db:
        await bootstrap_admin(db)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
