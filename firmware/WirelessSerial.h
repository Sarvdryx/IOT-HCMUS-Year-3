#pragma once

#include <Arduino.h>
#include <WiFi.h>
#include <WiFiUdp.h>
#include <string.h>

// This header must be included AFTER the Arduino/WiFi/camera headers in the .ino.
// It transparently mirrors Serial.print()/println()/printf() from the .ino to
// Serial (UART) and to UDP broadcast when STA or fallback AP is active.
// It does not intercept ROM boot messages or logs emitted by other .cpp files.
class WirelessSerialLogger : public Print {
 private:
  static constexpr uint16_t LOG_PORT = 4210;
  static constexpr uint16_t SOURCE_PORT = 4211;
  static constexpr size_t LINE_SIZE = 256;
  static constexpr uint8_t QUEUED_LINES = 24;
  bool uartEnabled_ = true;

  WiFiUDP udp_;
  IPAddress destination_;
  bool udpReady_ = false;
  char line_[LINE_SIZE] = {};
  size_t lineUsed_ = 0;
  char queued_[QUEUED_LINES][LINE_SIZE] = {};
  uint8_t queuedHead_ = 0;
  uint8_t queuedCount_ = 0;

  bool hasConnection() const {
    if (WiFi.status() == WL_CONNECTED) return true;
    wifi_mode_t mode = WiFi.getMode();
    return mode == WIFI_AP || mode == WIFI_AP_STA;
  }

  void queueLine(const char* message) {
    uint8_t index;
    if (queuedCount_ < QUEUED_LINES) {
      index = (queuedHead_ + queuedCount_) % QUEUED_LINES;
      ++queuedCount_;
    } else {
      index = queuedHead_;
      queuedHead_ = (queuedHead_ + 1) % QUEUED_LINES;
    }
    strncpy(queued_[index], message, LINE_SIZE - 1);
    queued_[index][LINE_SIZE - 1] = '\0';
  }

  bool sendPacket(const char* message) {
    if (!udpReady_ || !hasConnection()) return false;
    if (!udp_.beginPacket(destination_, LOG_PORT)) return false;
    udp_.write(reinterpret_cast<const uint8_t*>(message), strlen(message));
    return udp_.endPacket() == 1;
  }

  void finishLine() {
    if (lineUsed_ == 0) return;
    line_[lineUsed_] = '\0';
    if (!sendPacket(line_)) queueLine(line_);
    lineUsed_ = 0;
  }

  void acceptByte(uint8_t byte) {
    if (byte == '\r') return;
    if (byte == '\n') {
      finishLine();
      return;
    }
    if (lineUsed_ >= LINE_SIZE - 1) finishLine();
    line_[lineUsed_++] = static_cast<char>(byte);
  }

 public:
  using Print::write;

  void begin(uint32_t baud) { ::Serial.begin(baud); }
  void setDebugOutput(bool enabled) { ::Serial.setDebugOutput(enabled); }

  void stopUART()
  {
      ::Serial.flush();
      ::Serial.end();
      uartEnabled_ = false;
  }
  size_t write(uint8_t byte) override
  {
      if (uartEnabled_) {
          ::Serial.write(byte);
      }

      acceptByte(byte);
      return 1;
  }

  size_t write(const uint8_t* buffer, size_t length) override
  {
      if (uartEnabled_) {
          ::Serial.write(buffer, length);
      }

      for (size_t i = 0; i < length; ++i) {
          acceptByte(buffer[i]);
      }

      return length;
  }

  bool startBroadcast() {
    udpReady_ = false;
    udp_.stop();

    if (WiFi.status() == WL_CONNECTED) {
      IPAddress ip = WiFi.localIP();
      IPAddress mask = WiFi.subnetMask();
      destination_ = IPAddress(
          static_cast<uint8_t>(ip[0] | static_cast<uint8_t>(~mask[0])),
          static_cast<uint8_t>(ip[1] | static_cast<uint8_t>(~mask[1])),
          static_cast<uint8_t>(ip[2] | static_cast<uint8_t>(~mask[2])),
          static_cast<uint8_t>(ip[3] | static_cast<uint8_t>(~mask[3])));
    } else {
      wifi_mode_t mode = WiFi.getMode();
      if (mode != WIFI_AP && mode != WIFI_AP_STA) return false;
      // Default softAP address is 192.168.4.1/24 in this sketch.
      destination_ = IPAddress(192, 168, 4, 255);
    }

    if (!udp_.begin(SOURCE_PORT)) return false;
    udpReady_ = true;

    // Replay lines emitted before Wi-Fi/AP was ready. UDP is best effort;
    // the PC receiver should already be listening to get this replay.
    while (queuedCount_ > 0) {
      if (!sendPacket(queued_[queuedHead_])) break;
      queuedHead_ = (queuedHead_ + 1) % QUEUED_LINES;
      --queuedCount_;
    }
    return true;
  }
};

extern WirelessSerialLogger RemoteSerial;