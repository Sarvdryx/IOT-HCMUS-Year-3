#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include <Preferences.h>

#include "WifiControl.h"
#include "Config.h"
#include "ServoControl.h"
#include "OutputControl.h"
#include "UltrasonicControl.h"
#include "WirelessSerial.h"

namespace
{
  WebServer wifiServer(Config::WIFI_API_PORT);
  Preferences preferences;

  bool rebootRequested = false;
  unsigned long rebootAt = 0;
  unsigned long lastHeartbeat = 0;

  void announceWiFiStatus() 
  {
    // Rebind and recalculate the broadcast destination in case DHCP or the
    // active network changed. Also retries a failed UDP initialization.
    if (!RemoteSerial.startBroadcast()) {
      Serial.println("WARNING: UDP logger initialization failed; retrying next announcement");
    }

    if (WiFi.status() == WL_CONNECTED) {
      RemoteSerial.printf("[wifi-status] mode=STA ip=%s ssid=%s rssi=%d api_port=8080 uptime=%lu seconds\n",
                    WiFi.localIP().toString().c_str(), WiFi.SSID().c_str(),
                    WiFi.RSSI(), millis() / 1000UL);
    } else if (WiFi.getMode() == WIFI_AP || WiFi.getMode() == WIFI_AP_STA) {
      RemoteSerial.printf("[wifi-status] mode=AP ip=%s ssid=%s api_port=8080 uptime=%lu seconds\n",
                    WiFi.softAPIP().toString().c_str(), Config::AP_SSID, millis() / 1000UL);
    } else {
      RemoteSerial.printf("[wifi-status] mode=DISCONNECTED uptime=%lu seconds\n", millis() / 1000UL);
    }
  }

  bool connectSavedWiFi() 
  {
    const String ssid = preferences.getString("ssid", "");
    const String password = preferences.getString("pass", "");

    if (ssid.isEmpty()) {
      RemoteSerial.println("No saved WiFi credentials");
      return false;
    }

    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);
    WiFi.begin(ssid.c_str(), password.c_str());
    RemoteSerial.print("Connecting to WiFi: ");
    RemoteSerial.println(ssid);

    unsigned long startedAt = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - startedAt < 15000UL) {
      delay(500);
      RemoteSerial.print(".");
    }
    RemoteSerial.println();

    if (WiFi.status() != WL_CONNECTED) {
      RemoteSerial.println("WiFi connection failed");
      return false;
    }

    RemoteSerial.println("WiFi connected!");
    RemoteSerial.println(WiFi.localIP());
    return true;
  }

  void startSetupAP() 
  {
    WiFi.disconnect(true);
    WiFi.mode(WIFI_AP);
    if (WiFi.softAP(Config::AP_SSID, Config::AP_PASSWORD)) {
      RemoteSerial.println("Fallback AP: ESP32CAM-Setup");
      RemoteSerial.print("AP IP: ");
      RemoteSerial.println(WiFi.softAPIP());
    } else {
      RemoteSerial.println("ERROR: Failed to create fallback AP");
    }
  }

  bool requireAdmin() {
    if (!wifiServer.authenticate(Config::CONFIG_USER, Config::CONFIG_PASSWORD)) {
      wifiServer.requestAuthentication();
      return false;
    }
    return true;
  }

  void sendServoAngles() {
    auto angles = ServoControl::targetAngles();
    char body[48];
    snprintf(body, sizeof(body), "{\"pan_deg\":%d,\"tilt_deg\":%d}", angles.pan, angles.tilt);
    wifiServer.send(200, "application/json", body);
  }

  // {"distance_cm": 63.2} or {"distance_cm": null} when the HC-SR04 has no valid echo
  void sendOutputState() {
    float d = UltrasonicControl::getDistance();
    char body[40];
    if (d < 0) snprintf(body, sizeof(body), "{\"distance_cm\":null}");
    else snprintf(body, sizeof(body), "{\"distance_cm\":%.1f}", d);
    wifiServer.send(200, "application/json", body);
  }

  void startWiFiAPI() {
    // Edge AI worker: LED + buzzer for the current posture, reply carries the HC-SR04 distance
    wifiServer.on("/output", HTTP_GET, []() {
      if (!requireAdmin()) return;
      sendOutputState();
    });

    wifiServer.on("/output", HTTP_POST, []() {
      if (!requireAdmin()) return;
      if (!OutputControl::apply(wifiServer.arg("led"), wifiServer.arg("buzzer"))) {
        wifiServer.send(400, "text/plain", "led: green|yellow|red|off, buzzer: off|beep|continuous");
        return;
      }
      sendOutputState();
    });

    wifiServer.on("/servo", HTTP_GET, []() {
      if (!requireAdmin()) return;
      if (!ServoControl::isReady()) {
        wifiServer.send(503, "text/plain", "Servo unavailable");
        return;
      }
      sendServoAngles();
    });

    wifiServer.on("/servo", HTTP_POST, []() {
      if (!requireAdmin()) return;
      if (!ServoControl::isReady()) {
        wifiServer.send(503, "text/plain", "Servo unavailable");
        return;
      }

      // Absolute angles (slider on the website): pan=<deg>&tilt=<deg>, either one may be omitted
      if (wifiServer.hasArg("pan") || wifiServer.hasArg("tilt")) {
        auto current = ServoControl::targetAngles();
        int pan = current.pan;
        int tilt = current.tilt;
        if (wifiServer.hasArg("pan")) {
          const String value = wifiServer.arg("pan");
          if (value.length() == 0 || value.length() > 3 || (value.toInt() == 0 && value != "0")) {
            wifiServer.send(400, "text/plain", "Invalid pan");
            return;
          }
          pan = value.toInt();
        }
        if (wifiServer.hasArg("tilt")) {
          const String value = wifiServer.arg("tilt");
          if (value.length() == 0 || value.length() > 3 || (value.toInt() == 0 && value != "0")) {
            wifiServer.send(400, "text/plain", "Invalid tilt");
            return;
          }
          tilt = value.toInt();
        }
        ServoControl::setAngles(pan, tilt);   // clamped to the allowed range
        sendServoAngles();
        return;
      }

      using ServoControl::Direction;
      const String direction = wifiServer.arg("direction");
      if (direction == "left") ServoControl::move(Direction::Left);
      else if (direction == "right") ServoControl::move(Direction::Right);
      else if (direction == "up") ServoControl::move(Direction::Up);
      else if (direction == "down") ServoControl::move(Direction::Down);
      else {
        wifiServer.send(400, "text/plain", "Invalid direction");
        return;
      }
      sendServoAngles();
    });

    wifiServer.on("/wifi", HTTP_POST, []() {
      if (!requireAdmin()) return;
      if (!wifiServer.hasArg("ssid") || !wifiServer.hasArg("password")) {
        wifiServer.send(400, "text/plain", "Missing WiFi fields");
        return;
      }

      String newSSID = wifiServer.arg("ssid");
      String newPassword = wifiServer.arg("password");
      if (newSSID.isEmpty() || newSSID.length() > 32 ||
          (newPassword.length() != 0 &&
          (newPassword.length() < 8 || newPassword.length() > 63))) {
        wifiServer.send(400, "text/plain", "Invalid WiFi credentials");
        return;
      }

      size_t saved1 = preferences.putString("ssid", newSSID);
      size_t saved2 = preferences.putString("pass", newPassword);
      if (saved1 == 0 || (newPassword.length() != 0 && saved2 == 0)) {
        wifiServer.send(500, "text/plain", "Failed to save WiFi settings");
        RemoteSerial.println("ERROR: Preferences save failed");
        return;
      }

      RemoteSerial.print("New WiFi settings saved for SSID: ");
      RemoteSerial.println(newSSID); // Never log passwords.
      wifiServer.send(200, "text/plain", "WiFi saved. ESP32-CAM restarting.");
      rebootRequested = true;
      rebootAt = millis();
    });

    wifiServer.on("/status", HTTP_GET, []() {
      if (!requireAdmin()) return;
      String body;
      if (WiFi.status() == WL_CONNECTED) {
        body += "WiFi connected\nSSID: " + WiFi.SSID();
        body += "\nIP: " + WiFi.localIP().toString();
        body += "\nCamera: http://" + WiFi.localIP().toString();
      } else if (WiFi.getMode() == WIFI_AP || WiFi.getMode() == WIFI_AP_STA) {
        body += "Fallback AP: " + String(Config::AP_SSID);
        body += "\nAP IP: " + WiFi.softAPIP().toString();
      } else {
        body += "WiFi not connected";
      }
      body += "\nWiFi configuration API port: 8080\n";
      wifiServer.send(200, "text/plain", body);
    });

    wifiServer.begin();
    RemoteSerial.println("WiFi API started on port 8080");
  }
}

namespace WiFiControl
{
  
  bool begin()
  {

    // 1. Khởi tạo bộ nhớ lưu cấu hình WiFi
    if (!preferences.begin("wifi-config", false)) {
        RemoteSerial.println("ERROR: Preferences initialization failed");
        return false;
    }

    // 2. Kết nối WiFi đã lưu
    bool connected = connectSavedWiFi();

    // 3. Nếu thất bại, bật AP dự phòng
    if (!connected) {
        startSetupAP();
    }

    // 4. Khởi tạo UDP Logger
    if (!RemoteSerial.startBroadcast()) {
        Serial.println("WARNING: UDP logger initialization failed");
    }

    // 5. Khởi tạo WiFi API
    startWiFiAPI();

    // 6. Thông báo trạng thái ban đầu
    announceWiFiStatus();

    // 7. Khởi tạo bộ đếm heartbeat
    lastHeartbeat = millis();

    return connected;
  }

  void update()
  {
    // 1. Xử lý HTTP request
    wifiServer.handleClient();

    // 2. Kiểm tra yêu cầu khởi động lại ESP32
    if (rebootRequested &&
        millis() - rebootAt >= 1000UL) {
        ESP.restart();
    }

    // 3. Gửi trạng thái WiFi định kỳ
    if (millis() - lastHeartbeat >=
        Config::WIFI_STATUS_INTERVAL_MS) {

        lastHeartbeat = millis();
        announceWiFiStatus();
    }
  }
}
