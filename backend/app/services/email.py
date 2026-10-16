"""Outgoing e-mail. Uses stdlib smtplib in a worker thread (no extra dependency).

When SMTP is not configured (local dev), messages are written to the log instead,
so the password-reset flow can still be tested end-to-end: `docker compose logs backend`.
"""

import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage
from html import escape

from app.core.config import settings

logger = logging.getLogger("app.email")


def _send_sync(msg: EmailMessage) -> None:
    assert settings.SMTP_HOST
    context = ssl.create_default_context()
    if settings.SMTP_SSL:
        with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, context=context, timeout=15) as s:
            if settings.SMTP_USER:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD or "")
            s.send_message(msg)
    else:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
            if settings.SMTP_STARTTLS:
                s.starttls(context=context)
            if settings.SMTP_USER:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD or "")
            s.send_message(msg)


async def send_email(to: str, subject: str, text_body: str, html_body: str | None = None) -> None:
    if not settings.smtp_enabled:
        logger.warning("[EMAIL NOT SENT - SMTP not configured] to=%s subject=%s\n%s", to, subject, text_body)
        return
    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    try:
        await asyncio.to_thread(_send_sync, msg)
    except Exception:  # never surface SMTP errors to the client (would leak account existence)
        logger.exception("Failed to send e-mail to %s", to)


async def send_password_reset_email(to: str, name: str, link: str) -> None:
    minutes = settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
    text_body = (
        f"Xin chào {name},\n\n"
        "Chúng tôi nhận được yêu cầu đặt lại mật khẩu cho tài khoản PostureAI của bạn.\n"
        f"Mở liên kết sau để đặt mật khẩu mới (hết hạn sau {minutes} phút, chỉ dùng được 1 lần):\n\n"
        f"{link}\n\n"
        "Nếu bạn không yêu cầu, hãy bỏ qua email này — mật khẩu hiện tại vẫn giữ nguyên.\n"
    )
    safe_link = escape(link, quote=True)
    html_body = f"""\
<div style="font-family:Inter,Arial,sans-serif;color:#111827;max-width:520px;margin:0 auto;padding:32px;border:1px solid #E5E7EB;border-radius:8px">
  <p style="font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#6B7280;margin:0 0 24px">PostureAI</p>
  <h1 style="font-size:20px;margin:0 0 16px">Đặt lại mật khẩu</h1>
  <p style="line-height:1.6">Xin chào {escape(name)}, chúng tôi nhận được yêu cầu đặt lại mật khẩu cho tài khoản của bạn.</p>
  <p style="margin:28px 0"><a href="{safe_link}" style="background:#111827;color:#fff;text-decoration:none;padding:12px 20px;border-radius:8px;display:inline-block">Đặt mật khẩu mới</a></p>
  <p style="line-height:1.6;color:#6B7280;font-size:14px">Liên kết hết hạn sau {minutes} phút và chỉ dùng được một lần. Nếu bạn không yêu cầu, hãy bỏ qua email này.</p>
</div>"""
    await send_email(to, "Đặt lại mật khẩu PostureAI", text_body, html_body)


async def send_password_changed_email(to: str, name: str) -> None:
    text_body = (
        f"Xin chào {name},\n\n"
        "Mật khẩu tài khoản PostureAI của bạn vừa được thay đổi, và mọi phiên đăng nhập khác đã bị đăng xuất.\n"
        "Nếu không phải bạn, hãy dùng chức năng 'Quên mật khẩu' ngay và liên hệ quản trị viên.\n"
    )
    await send_email(to, "Mật khẩu PostureAI đã được thay đổi", text_body)
