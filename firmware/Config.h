// Cấu hình chung của firmware: Wi-Fi cài đặt, tài khoản API, cổng API, chu kỳ báo danh.
#pragma once

namespace Config
{
    constexpr char AP_SSID[] = "ESP32CAM-Setup";
    constexpr char AP_PASSWORD[] = "88888888";

    constexpr char CONFIG_USER[] = "admin";
    constexpr char CONFIG_PASSWORD[] = "my_admin_123";

    constexpr uint16_t WIFI_API_PORT = 8080;
    constexpr unsigned long WIFI_STATUS_INTERVAL_MS = 5000UL;
}
