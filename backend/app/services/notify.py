"""Emergency notifications (SOS): Telegram first, e-mail too. Report Bảng 2.1 chức năng 10."""

import logging
from datetime import datetime

import httpx

from app.core.config import settings
from app.services.email import send_email

logger = logging.getLogger(__name__)


async def send_telegram(chat_id: str, text: str) -> bool:
    if not settings.TELEGRAM_BOT_TOKEN:
        logger.warning("[TELEGRAM NOT SENT - TELEGRAM_BOT_TOKEN not configured] chat=%s\n%s", chat_id, text)
        return False
    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(url, json={"chat_id": chat_id, "text": text})
        if r.status_code != 200:
            logger.warning("Telegram sendMessage failed: HTTP %s %s", r.status_code, r.text[:200])
            return False
        return True
    except httpx.HTTPError:
        logger.exception("Telegram sendMessage failed")
        return False


async def send_sos(*, user_name: str, device_name: str, when: datetime, email: str | None,
                   telegram_chat_id: str | None, test: bool = False) -> list[str]:
    """Send to every configured channel; returns the channels that were attempted."""
    local = when.astimezone().strftime("%H:%M:%S %d/%m/%Y")
    head = "[THỬ] " if test else ""
    text = (f"{head}CẢNH BÁO KHẨN CẤP - PostureAI\n"
            f"{user_name} có dấu hiệu gục xuống bàn hơn 30 giây (thiết bị: {device_name}, lúc {local}).\n"
            "Hãy liên lạc hoặc kiểm tra ngay.")
    sent = []
    if telegram_chat_id:
        await send_telegram(telegram_chat_id, text)
        sent.append("telegram")
    if email:
        await send_email(email, f"{head}[PostureAI] Cảnh báo khẩn cấp: {user_name}", text)
        sent.append("email")
    if not sent:
        logger.warning("SOS for %s: no emergency contact configured", user_name)
    return sent
