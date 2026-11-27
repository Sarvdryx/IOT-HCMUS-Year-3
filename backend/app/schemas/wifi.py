"""ESP32-CAM provisioning contract (credentials never appear in responses)."""

from ipaddress import IPv4Address, ip_network
from typing import Literal

from pydantic import BaseModel, Field, SecretStr, field_validator

LAN_NETWORKS = tuple(ip_network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


class WifiChange(BaseModel):
    ip: IPv4Address
    ssid: str = Field(min_length=1, max_length=32)
    password: SecretStr = Field(max_length=64)
    admin_password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("ip")
    @classmethod
    def local_device(cls, value: IPv4Address) -> IPv4Address:
        if not any(value in net for net in LAN_NETWORKS):
            raise ValueError("Chỉ chấp nhận IP thiết bị trong mạng LAN (10.x, 172.16–31.x, 192.168.x).")
        return value

    @field_validator("ssid")
    @classmethod
    def ssid_bytes(cls, value: str) -> str:
        if not value.strip() or len(value.encode("utf-8")) > 32:
            raise ValueError("Tên Wi-Fi cần từ 1 đến 32 byte UTF-8.")
        return value

    @field_validator("password")
    @classmethod
    def wifi_password(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if raw and not (8 <= len(raw.encode("utf-8")) <= 63 or (len(raw) == 64 and all(c in "0123456789abcdefABCDEF" for c in raw))):
            raise ValueError("Mật khẩu Wi-Fi cần 8–63 byte hoặc 64 ký tự hex; để trống cho mạng mở.")
        return value


class WifiResult(BaseModel):
    status: str
    message: str


class WifiLog(BaseModel):
    id: int
    timestamp: str
    source_ip: str
    message: str


class WifiLogs(BaseModel):
    listening: bool
    port: int
    error: str | None
    cursor: int
    entries: list[WifiLog]


class DiscoveredCamera(BaseModel):
    id: str
    ip: str
    mode: Literal["STA", "AP"]
    last_seen: str


class CameraDiscovery(BaseModel):
    listening: bool
    port: int
    error: str | None
    cameras: list[DiscoveredCamera]
