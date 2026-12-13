# Gửi email qua SMTP và dựng các mẫu email của hệ thống: đặt lại mật khẩu, đổi mật khẩu, cảnh báo khẩn cấp.
import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage
from html import escape

from app.core.config import settings

logger = logging.getLogger("app.email")

BRAND = "PostureAI"
INK = "#111827"
MUTED = "#6B7280"
LINE = "#E5E7EB"
ALERT = "#DC2626"
FOOTER_TEXT = "Email này được gửi tự động từ hệ thống PostureAI. Vui lòng không trả lời email này."


# Gửi một email, chạy đồng bộ.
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


# Gửi email trong luồng riêng để không chặn server, trả về True nếu máy chủ SMTP nhận thư.
async def send_email(to: str, subject: str, text_body: str, html_body: str | None = None) -> bool:
    if not settings.smtp_enabled:
        logger.warning("[EMAIL NOT SENT - SMTP not configured] to=%s subject=%s\n%s", to, subject, text_body)
        return False
    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    try:
        await asyncio.to_thread(_send_sync, msg)
        return True
    except Exception:
        logger.exception("Failed to send e-mail to %s", to)
        return False


# Khung HTML chung của mọi email: nhãn thương hiệu, tiêu đề, nội dung và chân trang.
def _layout(heading: str, body: str, *, eyebrow: str = BRAND, accent: str = INK) -> str:
    return f"""\
<!DOCTYPE html>
<html lang="vi">
<body style="margin:0;padding:32px 16px;background:#F8F9FA;font-family:Inter,Arial,sans-serif;color:{INK}">
  <div style="max-width:560px;margin:0 auto;background:#FFFFFF;border:1px solid {LINE};border-radius:8px">
    <div style="padding:32px 32px 0">
      <p style="margin:0 0 24px;font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:{accent}">{escape(eyebrow)}</p>
      <h1 style="margin:0 0 16px;font-size:20px;line-height:1.3;font-weight:600;color:{INK}">{escape(heading)}</h1>
    </div>
    <div style="padding:0 32px 32px;font-size:15px;line-height:1.6">
{body}
    </div>
    <div style="padding:20px 32px;border-top:1px solid {LINE};font-size:12px;line-height:1.5;color:{MUTED}">{escape(FOOTER_TEXT)}</div>
  </div>
</body>
</html>"""


# Một đoạn văn trong email.
def _p(text: str, *, muted: bool = False) -> str:
    color = MUTED if muted else INK
    size = "14px" if muted else "15px"
    return f'      <p style="margin:0 0 16px;font-size:{size};color:{color}">{text}</p>'


# Nút bấm dẫn tới một liên kết.
def _button(label: str, href: str) -> str:
    return (f'      <p style="margin:28px 0"><a href="{escape(href, quote=True)}" style="display:inline-block;'
            f'padding:12px 20px;background:{INK};color:#FFFFFF;text-decoration:none;border-radius:8px;'
            f'font-size:14px;font-weight:600">{escape(label)}</a></p>')


# Bảng thông tin hai cột, mỗi dòng là nhãn và giá trị.
def _details(rows: list[tuple[str, str]]) -> str:
    cells = "".join(
        f'<tr><td style="padding:10px 16px;border-top:1px solid {LINE};color:{MUTED};font-size:14px;width:40%">'
        f'{escape(k)}</td><td style="padding:10px 16px;border-top:1px solid {LINE};font-size:14px;font-weight:600">'
        f"{escape(v)}</td></tr>"
        for k, v in rows
    )
    return (f'      <table role="presentation" style="width:100%;margin:8px 0 24px;border-collapse:collapse;'
            f'border:1px solid {LINE};border-top:0;border-radius:8px">{cells}</table>')


# Phiên bản chữ thuần của bảng thông tin.
def _details_text(rows: list[tuple[str, str]]) -> str:
    return "\n".join(f"- {k}: {v}" for k, v in rows)


# Gửi email chứa liên kết đặt lại mật khẩu.
async def send_password_reset_email(to: str, name: str, link: str) -> bool:
    minutes = settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
    text_body = (
        f"Xin chào {name},\n\n"
        f"Chúng tôi nhận được yêu cầu đặt lại mật khẩu cho tài khoản {BRAND} của bạn.\n"
        "Mở liên kết dưới đây để đặt mật khẩu mới:\n\n"
        f"{link}\n\n"
        f"Liên kết có hiệu lực trong {minutes} phút và chỉ dùng được một lần.\n"
        "Nếu bạn không gửi yêu cầu này, hãy bỏ qua email. Mật khẩu hiện tại của bạn vẫn được giữ nguyên.\n\n"
        f"Trân trọng,\nĐội ngũ {BRAND}\n"
    )
    body = "\n".join([
        _p(f"Xin chào {escape(name)},"),
        _p(f"Chúng tôi nhận được yêu cầu đặt lại mật khẩu cho tài khoản {BRAND} của bạn. "
           "Bấm nút dưới đây để đặt mật khẩu mới."),
        _button("Đặt mật khẩu mới", link),
        _p(f"Liên kết có hiệu lực trong {minutes} phút và chỉ dùng được một lần. Nếu bạn không gửi yêu cầu này, "
           "hãy bỏ qua email. Mật khẩu hiện tại của bạn vẫn được giữ nguyên.", muted=True),
        _p(f'Nếu nút không hoạt động, sao chép liên kết sau vào trình duyệt:<br>'
           f'<a href="{escape(link, quote=True)}" style="color:{INK};word-break:break-all">{escape(link)}</a>',
           muted=True),
    ])
    return await send_email(to, f"Đặt lại mật khẩu tài khoản {BRAND}", text_body,
                            _layout("Đặt lại mật khẩu", body))


# Báo cho người dùng mật khẩu vừa được đổi.
async def send_password_changed_email(to: str, name: str) -> bool:
    text_body = (
        f"Xin chào {name},\n\n"
        f"Mật khẩu tài khoản {BRAND} của bạn vừa được thay đổi. Các phiên đăng nhập trên thiết bị khác đã được "
        "đăng xuất.\n\n"
        "Nếu bạn không thực hiện thay đổi này, hãy dùng chức năng Quên mật khẩu để lấy lại tài khoản ngay và "
        "liên hệ quản trị viên.\n\n"
        f"Trân trọng,\nĐội ngũ {BRAND}\n"
    )
    body = "\n".join([
        _p(f"Xin chào {escape(name)},"),
        _p(f"Mật khẩu tài khoản {BRAND} của bạn vừa được thay đổi. Các phiên đăng nhập trên thiết bị khác đã được "
           "đăng xuất."),
        _p("Nếu bạn không thực hiện thay đổi này, hãy dùng chức năng Quên mật khẩu để lấy lại tài khoản ngay và "
           "liên hệ quản trị viên.", muted=True),
    ])
    return await send_email(to, f"Mật khẩu tài khoản {BRAND} đã được thay đổi", text_body,
                            _layout("Mật khẩu đã được thay đổi", body))


# Gửi email cảnh báo khẩn cấp khi người dùng nghi gục xuống bàn.
async def send_sos_email(to: str, user_name: str, device_name: str, when: str, hold_s: int) -> bool:
    rows = [("Người dùng", user_name), ("Thiết bị", device_name), ("Thời điểm", when),
            ("Thời gian gục liên tục", f"Hơn {hold_s} giây")]
    text_body = (
        "CẢNH BÁO KHẨN CẤP\n\n"
        f"Hệ thống {BRAND} phát hiện {user_name} có dấu hiệu gục xuống bàn liên tục hơn "
        f"{hold_s} giây.\n\n"
        f"{_details_text(rows)}\n\n"
        "Vui lòng liên lạc hoặc đến kiểm tra ngay.\n\n"
        f"Bạn nhận được email này vì được đặt làm người nhận cảnh báo khẩn cấp của {user_name} trên {BRAND}.\n"
    )
    body = "\n".join([
        _p(f"Hệ thống {BRAND} phát hiện <strong>{escape(user_name)}</strong> có dấu hiệu gục xuống bàn liên tục "
           f"hơn {hold_s} giây."),
        _details(rows),
        _p(f'<strong style="color:{ALERT}">Vui lòng liên lạc hoặc đến kiểm tra ngay.</strong>'),
        _p(f"Bạn nhận được email này vì được đặt làm người nhận cảnh báo khẩn cấp của {escape(user_name)} "
           f"trên {BRAND}.", muted=True),
    ])
    return await send_email(to, f"[Khẩn cấp] {user_name} có dấu hiệu gục xuống bàn", text_body,
                            _layout("Cảnh báo khẩn cấp", body, eyebrow=f"{BRAND} · Khẩn cấp", accent=ALERT))


# Gửi email xác nhận kênh cảnh báo khẩn cấp đã được thiết lập đúng.
async def send_sos_check_email(to: str, user_name: str, when: str) -> bool:
    text_body = (
        f"Xin chào,\n\n"
        f"{user_name} vừa kiểm tra kênh nhận cảnh báo khẩn cấp trên {BRAND} lúc {when}.\n"
        "Email này xác nhận địa chỉ của bạn nhận được cảnh báo. Không có sự cố nào xảy ra và bạn không cần "
        "làm gì thêm.\n\n"
        f"Khi hệ thống phát hiện {user_name} gục xuống bàn quá lâu, cảnh báo khẩn cấp sẽ được gửi tới địa chỉ này.\n\n"
        f"Trân trọng,\nĐội ngũ {BRAND}\n"
    )
    body = "\n".join([
        _p(f"{escape(user_name)} vừa kiểm tra kênh nhận cảnh báo khẩn cấp trên {BRAND} lúc {escape(when)}."),
        _p("Email này xác nhận địa chỉ của bạn nhận được cảnh báo. <strong>Không có sự cố nào xảy ra</strong> và "
           "bạn không cần làm gì thêm."),
        _p(f"Khi hệ thống phát hiện {escape(user_name)} gục xuống bàn quá lâu, cảnh báo khẩn cấp sẽ được gửi tới "
           "địa chỉ này.", muted=True),
    ])
    return await send_email(to, f"Xác nhận kênh cảnh báo khẩn cấp {BRAND}", text_body,
                            _layout("Kênh cảnh báo khẩn cấp đã sẵn sàng", body))
