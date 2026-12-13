# Điểm vào FastAPI: tạo app, CORS, router, khởi động và tắt các dịch vụ nền.
import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import settings
from app.db.session import AsyncSessionLocal, engine
from app.services import monitoring
from app.services.mqtt import publisher as mqtt_publisher
from app.services.wifi import monitor


logger = logging.getLogger("app")


# Vòng lặp nền đóng cảnh báo của thiết bị ngừng gửi dữ liệu.
async def _sweep_alerts() -> None:
    while True:
        await asyncio.sleep(5)
        try:
            await monitoring.close_stale_alerts()
        except Exception:
            logger.exception("Closing stale alerts failed")


# Khởi động dịch vụ nghe UDP, đóng cảnh báo treo từ lần chạy trước, dọn dẹp khi tắt.
@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if not settings.smtp_enabled:
        logger.warning("SMTP is not configured: password-reset e-mails will only be written to this log.")
    try:
        closed = await monitoring.close_orphan_alerts()
        if closed:
            logger.info("Closed %d alerts left open by the previous run", closed)
    except Exception:
        logger.exception("Closing orphan alerts failed")
    await monitor.start(settings.WIFI_LOG_PORT)
    mqtt_publisher.start()
    sweeper = asyncio.create_task(_sweep_alerts())
    try:
        yield
    finally:
        sweeper.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await sweeper
        mqtt_publisher.stop()
        monitor.close()
        await engine.dispose()


is_prod = settings.ENVIRONMENT == "production"

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="0.2.0",
    lifespan=lifespan,
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url=None if is_prod else f"{settings.API_V1_PREFIX}/docs",
    redoc_url=None,
)

if settings.BACKEND_CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


# Kiểm tra backend còn sống.
@app.get(f"{settings.API_V1_PREFIX}/health", tags=["health"])
async def health() -> dict[str, str]:
    async with AsyncSessionLocal() as db:
        await db.execute(text("SELECT 1"))
    return {"status": "ok"}
