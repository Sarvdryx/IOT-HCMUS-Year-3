# Đẩy trạng thái tư thế, cảnh báo và SOS lên MQTT broker để điện thoại theo dõi.
import hashlib
import hmac
import json
import logging
import socket
from typing import Any
from uuid import uuid4

import paho.mqtt.client as mqtt

from app.core.config import settings

logger = logging.getLogger("app.mqtt")

ONLINE_TOPIC = "backend/online"
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}
DOCKER_HOSTS = {"mosquitto", "host.docker.internal"}


# Topic đầy đủ từ phần đuôi.
def topic(sub: str) -> str:
    return f"{settings.MQTT_TOPIC_PREFIX}/{sub}"


# Tạo khóa topic riêng, khó đoán của người dùng từ JWT_SECRET_KEY.
def user_key(user_id: int) -> str:
    return hmac.new(settings.JWT_SECRET_KEY.encode(), f"mqtt:{user_id}".encode(), hashlib.sha256).hexdigest()[:16]


# Topic gốc của người dùng, ví dụ postureai/3f9c0a1b2d4e5f60.
def user_topic(user_id: int) -> str:
    return topic(user_key(user_id))


# IP LAN của máy đang chạy backend (đường ra mặc định), None nếu không có mạng.
def _lan_ip() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))  # UDP connect không gửi gói nào, chỉ chọn card mạng
            ip = s.getsockname()[0]
    except OSError:
        try:
            ip = socket.gethostbyname(socket.gethostname())  # mạng không có gateway (hotspot offline)
        except OSError:
            return None
    return None if ip.startswith("127.") else ip


# Địa chỉ host:port mà điện thoại dùng để kết nối broker; chuỗi rỗng nếu không tự xác định được.
def public_broker() -> str:
    if not settings.mqtt_enabled:
        return ""
    port = settings.MQTT_PORT
    if settings.MQTT_PUBLIC_HOST:
        return f"{settings.MQTT_PUBLIC_HOST}:{port}"
    host = (settings.MQTT_HOST or "").lower()
    if host in LOOPBACK_HOSTS:
        ip = _lan_ip()
        return f"{ip}:{port}" if ip else ""
    if host in DOCKER_HOSTS:
        return ""  # tên nội bộ của Docker, điện thoại không phân giải được: cần MQTT_PUBLIC_HOST
    return f"{settings.MQTT_HOST}:{port}"


# Kết nối MQTT dùng chung, tự kết nối lại khi mất mạng.
class MqttPublisher:
    # Khởi tạo khi chưa kết nối.
    def __init__(self) -> None:
        self._client: mqtt.Client | None = None
        self.connected = False

    # Đã bật MQTT chưa.
    @property
    def enabled(self) -> bool:
        return self._client is not None

    # Kết nối tới broker nếu đã cấu hình.
    def start(self) -> None:
        if not settings.mqtt_enabled or self._client is not None:
            return
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"postureai-backend-{uuid4().hex[:8]}")
        if settings.MQTT_USER:
            c.username_pw_set(settings.MQTT_USER, settings.MQTT_PASSWORD or "")
        if settings.MQTT_TLS:
            c.tls_set()
        c.max_queued_messages_set(200)
        c.reconnect_delay_set(1, 30)
        c.will_set(topic(ONLINE_TOPIC), "0", qos=1, retain=True)
        c.on_connect = self._on_connect
        c.on_disconnect = self._on_disconnect
        c.connect_async(settings.MQTT_HOST, settings.MQTT_PORT, keepalive=30)
        c.loop_start()
        self._client = c
        logger.info("MQTT connecting to %s:%s (tls=%s)", settings.MQTT_HOST, settings.MQTT_PORT, settings.MQTT_TLS)

    # Kết nối xong: báo backend đang online.
    def _on_connect(self, client: mqtt.Client, _userdata: Any, _flags: Any, reason_code: Any, _props: Any) -> None:
        if reason_code.is_failure:
            logger.warning("MQTT connection refused: %s", reason_code)
            return
        self.connected = True
        logger.info("MQTT connected to %s:%s", settings.MQTT_HOST, settings.MQTT_PORT)
        client.publish(topic(ONLINE_TOPIC), "1", qos=1, retain=True)

    # Mất kết nối: paho tự thử lại.
    def _on_disconnect(self, _client: mqtt.Client, _userdata: Any, _flags: Any, reason_code: Any, _props: Any) -> None:
        self.connected = False
        if reason_code != 0:
            logger.warning("MQTT disconnected (%s), reconnecting", reason_code)

    # Gửi một tin, không chờ. Tin QoS 0 bị bỏ khi đang mất kết nối.
    def publish(self, sub: str, payload: str | dict[str, Any], *, qos: int = 0, retain: bool = False) -> bool:
        if self._client is None:
            return False
        data = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
        info = self._client.publish(topic(sub), data, qos=qos, retain=retain)
        return info.rc == mqtt.MQTT_ERR_SUCCESS

    # Báo offline và đóng kết nối.
    def stop(self) -> None:
        if self._client is None:
            return
        if self.connected:
            try:
                self._client.publish(topic(ONLINE_TOPIC), "0", qos=1, retain=True).wait_for_publish(2)
            except (RuntimeError, ValueError):
                pass
        self._client.disconnect()
        self._client.loop_stop()
        self._client = None
        self.connected = False


publisher = MqttPublisher()
