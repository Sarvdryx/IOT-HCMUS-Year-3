"""Run: python -m unittest discover -s tests -v (no database or ESP32 required)."""

import asyncio
import base64
import os
import socket
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs

os.environ.setdefault("JWT_SECRET_KEY", "test-key-for-wifi-tests-only-1234567890")
os.environ.setdefault("ENVIRONMENT", "development")

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import ValidationError

from app.api.deps import get_current_user
from app.api.v1.endpoints.wifi import router
from app.models.user import UserRole
from app.schemas.wifi import WifiChange
from app.services.wifi import CAMERA_TTL_SECONDS, MAX_CAMERAS, WifiMonitor, change_wifi


def payload(**kwargs):
    return dict(ip="192.168.4.1", ssid=" Home & café ", password="test&1234", admin_password="device-secret") | kwargs


class WifiTests(unittest.IsolatedAsyncioTestCase):
    async def test_form_and_basic_auth(self):
        def device(request):
            self.assertEqual(str(request.url), "http://192.168.4.1:8080/wifi")
            self.assertEqual(request.headers["authorization"], "Basic " + base64.b64encode(b"admin:device-secret").decode())
            self.assertEqual(parse_qs(request.content.decode()), {"ssid": [" Home & café "], "password": ["test&1234"]})
            return httpx.Response(200, text="do not echo test&1234")

        async with httpx.AsyncClient(transport=httpx.MockTransport(device)) as client:
            result = await change_wifi(WifiChange(**payload()), client)
        self.assertEqual(result.status, "accepted")
        self.assertNotIn("test&1234", result.model_dump_json())

    async def test_failures_and_disconnect(self):
        for outcome, expected in [(401, 400), (403, 400), (500, 502), (302, 502), (httpx.ConnectError, 502), (httpx.ReadTimeout, "unconfirmed")]:
            with self.subTest(outcome=outcome):
                def device(request):
                    if isinstance(outcome, int):
                        return httpx.Response(outcome)
                    raise outcome("simulated", request=request)
                async with httpx.AsyncClient(transport=httpx.MockTransport(device)) as client:
                    if isinstance(expected, int):
                        with self.assertRaises(HTTPException) as ctx:
                            await change_wifi(WifiChange(**payload()), client)
                        self.assertEqual(ctx.exception.status_code, expected)
                    else:
                        self.assertEqual((await change_wifi(WifiChange(**payload()), client)).status, expected)

    def test_validation(self):
        for changes in [dict(ip="127.0.0.1"), dict(ip="169.254.169.254"), dict(ip="8.8.8.8"), dict(ip="example.com"), dict(ssid="é" * 17), dict(ssid="  "), dict(password="short")]:
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                WifiChange(**payload(**changes))
        WifiChange(**payload(password=""))
        WifiChange(**payload(password="a" * 64))

    async def test_udp_and_bounded_buffer(self):
        monitor = WifiMonitor()
        await monitor.start(0)
        try:
            self.assertIsNotNone(monitor.transport)
            port = monitor.transport.get_extra_info("sockname")[1]
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                sender.sendto(b"Connected IP 192.168.1.88", ("127.0.0.1", port))
            for _ in range(20):
                if monitor.entries:
                    break
                await asyncio.sleep(0.01)
            self.assertIn("192.168.1.88", monitor.entries[0].message)
            monitor.remember("device-secret")
            monitor.datagram_received(b"device-secret password=abc", ("192.168.4.1", 1000))
            self.assertNotIn("device-secret", monitor.entries[-1].message)
            self.assertNotIn("abc", monitor.entries[-1].message)
            for _ in range(510):
                monitor.datagram_received(b"log\xff", ("192.168.1.88", 1000))
            self.assertEqual(len(monitor.entries), 500)
            self.assertEqual(monitor.snapshot(monitor.cursor).entries, [])
            self.assertEqual(len(monitor.snapshot(monitor.cursor + 100).entries), 500)
        finally:
            monitor.close()

    async def test_udp_port_conflict_visible(self):
        monitor = WifiMonitor()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as blocker:
            blocker.bind(("0.0.0.0", 0))
            await monitor.start(blocker.getsockname()[1])
            self.assertFalse(monitor.snapshot(0).listening)
            self.assertIsNotNone(monitor.error)

    def test_camera_discovery_follows_identity_across_ip_and_mode_changes(self):
        monitor = WifiMonitor()
        monitor.datagram_received(
            b"[wifi-status] mode=STA ip=192.168.1.88 device_id=AABBCCDDEEFF ssid=Home api_port=8080 uptime=5 seconds",
            ("192.168.1.88", 4211),
        )
        first = monitor.camera_snapshot().cameras[0]
        self.assertEqual(first.id, "esp32-aabbccddeeff")
        self.assertEqual(first.mode, "STA")
        monitor.datagram_received(
            b"[wifi-status] mode=AP ip=192.168.4.1 device_id=AABBCCDDEEFF ssid=ESP32CAM-Setup api_port=8080 uptime=0 seconds",
            ("192.168.4.1", 4211),
        )
        snapshot = monitor.camera_snapshot()
        self.assertEqual(len(snapshot.cameras), 1)
        self.assertEqual(snapshot.cameras[0].ip, "192.168.4.1")
        self.assertEqual(snapshot.cameras[0].id, first.id)
        self.assertEqual(snapshot.cameras[0].mode, "AP")
        self.assertNotIn("ssid", snapshot.model_dump_json())

    def test_legacy_camera_heartbeat_expiry_refresh_and_log_rollover(self):
        monitor = WifiMonitor()
        message = b"[wifi-status] mode=STA ip=192.168.1.88 ssid=Home rssi=-55 api_port=8080 uptime=120 seconds"
        with patch("app.services.wifi.monotonic", return_value=0):
            monitor.datagram_received(message, ("192.168.1.88", 4211))
        with patch("app.services.wifi.monotonic", return_value=CAMERA_TTL_SECONDS - 1):
            self.assertEqual(monitor.camera_snapshot().cameras[0].id, "ip-192.168.1.88")
            # Ordinary logs neither evict the camera nor refresh its heartbeat.
            for _ in range(510):
                monitor.datagram_received(b"heartbeat without wifi status", ("192.168.1.88", 4211))
            self.assertEqual(len(monitor.camera_snapshot().cameras), 1)
        with patch("app.services.wifi.monotonic", return_value=CAMERA_TTL_SECONDS):
            self.assertEqual(monitor.camera_snapshot().cameras, [])
            monitor.datagram_received(message, ("192.168.1.88", 4211))
        with patch("app.services.wifi.monotonic", return_value=CAMERA_TTL_SECONDS * 2 - 1):
            monitor.datagram_received(message, ("192.168.1.88", 4211))
        with patch("app.services.wifi.monotonic", return_value=CAMERA_TTL_SECONDS * 2):
            self.assertEqual(len(monitor.camera_snapshot().cameras), 1)

    def test_discovery_ignores_unrelated_malformed_and_mismatched_messages(self):
        monitor = WifiMonitor()
        for message, source in [
            ("Connected IP 192.168.1.88", "192.168.1.88"),
            ("prefix [wifi-status] mode=STA ip=192.168.1.88 ssid=Home", "192.168.1.88"),
            ("[wifi-status] mode=STA ip=192.168.1.88 ssid=Home", "192.168.1.89"),
            ("[wifi-status] mode=STA ip=8.8.8.8 ssid=Home", "8.8.8.8"),
            ("[wifi-status] mode=STA ip=127.0.0.1 ssid=Home", "127.0.0.1"),
            ("[wifi-status] mode=STA ip=999.1.1.1 ssid=Home", "192.168.1.88"),
            ("[wifi-status] mode=STA ip=192.168.1.88 device_id=bad ssid=Home", "192.168.1.88"),
            ("[wifi-status] mode=DISCONNECTED uptime=10 seconds", "192.168.1.88"),
        ]:
            with self.subTest(message=message):
                monitor.datagram_received(message.encode(), (source, 4211))
                self.assertEqual(monitor.camera_snapshot().cameras, [])

    def test_discovery_registry_is_bounded_and_cleared_on_shutdown(self):
        monitor = WifiMonitor()
        for index in range(MAX_CAMERAS + 10):
            ip = f"192.168.1.{index + 1}"
            monitor.datagram_received(f"[wifi-status] mode=STA ip={ip} ssid=Home".encode(), (ip, 4211))
        self.assertEqual(len(monitor.camera_snapshot().cameras), MAX_CAMERAS)
        monitor.close()
        self.assertEqual(monitor.camera_snapshot().cameras, [])

    async def test_discovery_requires_admin_and_returns_only_structured_status(self):
        app = FastAPI()
        app.include_router(router)
        monitor = WifiMonitor()
        monitor.datagram_received(
            b"[wifi-status] mode=STA ip=192.168.1.88 ssid=PrivateNetwork password=secret",
            ("192.168.1.88", 4211),
        )
        with patch("app.api.v1.endpoints.wifi.monitor", monitor):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                self.assertEqual((await client.get("/admin/esp32/cameras")).status_code, 401)
                app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role=UserRole.USER)
                self.assertEqual((await client.get("/admin/esp32/cameras")).status_code, 403)
                app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role=UserRole.ADMIN)
                response = await client.get("/admin/esp32/cameras")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["cameras"][0]["ip"], "192.168.1.88")
        self.assertNotIn("PrivateNetwork", response.text)
        self.assertNotIn("secret", response.text)

    async def test_auth_and_validation_do_not_echo_secrets(self):
        app = FastAPI()
        app.include_router(router)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            self.assertEqual((await client.get("/admin/esp32/wifi/logs")).status_code, 401)
            app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role=UserRole.USER)
            self.assertEqual((await client.post("/admin/esp32/wifi", json=payload())).status_code, 403)
            app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role=UserRole.ADMIN)
            response = await client.post("/admin/esp32/wifi", json=payload(password="short"))
            self.assertEqual(response.status_code, 422)
            self.assertNotIn("short", response.text)
            self.assertNotIn("device-secret", response.text)
            self.assertEqual((await client.get("/admin/esp32/wifi/logs")).status_code, 200)


if __name__ == "__main__":
    unittest.main()
