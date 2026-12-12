# Gửi tin nhắn SOS qua Telegram, ntfy (push về điện thoại), MQTT và email.
import logging
from datetime import datetime

import httpx

from app.core.config import settings
from app.services.email import send_email
from app.services.mqtt import publisher as mqtt_publisher
from app.services.mqtt import user_key

logger = logging.getLogger(__name__)


# Gửi tin nhắn Telegram tới một chat.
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


# Gửi thông báo đẩy qua ntfy dạng JSON tới mọi điện thoại đã đăng ký topic.
async def send_ntfy(topic: str, title: str, text: str, *, priority: int = 5, tags: list[str] | None = None) -> bool:
    body = {"topic": topic, "title": title, "message": text, "priority": priority, "tags": tags or ["rotating_light"]}
    headers = {"Authorization": f"Bearer {settings.NTFY_TOKEN}"} if settings.NTFY_TOKEN else {}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(settings.NTFY_SERVER, json=body, headers=headers)
        if r.status_code != 200:
            logger.warning("ntfy publish failed: HTTP %s %s", r.status_code, r.text[:200])
            return False
        return True
    except httpx.HTTPError:
        logger.exception("ntfy publish failed")
        return False


# Gửi SOS tới mọi kênh đã cấu hình, trả về các kênh gửi thành công.
async def send_sos(*, user_id: int, user_name: str, device_name: str, when: datetime, email: str | None,
                   telegram_chat_id: str | None, ntfy_topic: str | None, test: bool = False) -> list[str]:
    local = when.astimezone().strftime("%H:%M:%S %d/%m/%Y")
    head = "[THỬ] " if test else ""
    title = f"{head}PostureAI: cảnh báo khẩn cấp"
    text = (f"{head}CẢNH BÁO KHẨN CẤP - PostureAI\n"
            f"{user_name} có dấu hiệu gục xuống bàn hơn 30 giây (thiết bị: {device_name}, lúc {local}).\n"
            "Hãy liên lạc hoặc kiểm tra ngay.")
    sent = []
    if telegram_chat_id and await send_telegram(telegram_chat_id, text):
        sent.append("telegram")
    if ntfy_topic and await send_ntfy(ntfy_topic, title, text):
        sent.append("ntfy")
    if mqtt_publisher.enabled and mqtt_publisher.publish(
        f"{user_key(user_id)}/sos",
        {"test": test, "user": user_name, "device": device_name, "at": when.isoformat(), "message": text},
        qos=1,
    ):
        sent.append("mqtt")
    if email:
        await send_email(email, f"{head}[PostureAI] Cảnh báo khẩn cấp: {user_name}", text)
        sent.append("email")
    if not sent:
        logger.warning("SOS for %s: no emergency channel delivered", user_name)
    return sent
