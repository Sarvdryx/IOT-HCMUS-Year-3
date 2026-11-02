// =====================================================================
// ESP32-CAM firmware (draft) - Smart Posture Monitor, Nhom 06
// Device tier of the Edge AI architecture: capture JPEG frames, measure
// distance, skip uploads when nobody is in front, keep one WebSocket to
// the edge server, execute LED / buzzer / servo commands, and fall back
// to a local "too close" rule when the server is unreachable.
// Board  : AI-Thinker ESP32-CAM (PSRAM enabled)
// Libs   : arduinoWebSockets (links2004), ArduinoJson 7, ESP32Servo
// NOTE   : GPIO 1/3 (UART0) drive the HC-SR04 -> no Serial logging.
// =====================================================================
#include <WiFi.h>
#include <WebServer.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <ArduinoJson.h>
#include <WebSocketsClient.h>
#include <ESP32Servo.h>
#include <algorithm>
#include "esp_camera.h"

// ---------- Pin map (Table 3.2) ----------
#define PIN_SER    12   // 74HC595 SER
#define PIN_SRCLK  14   // 74HC595 SRCLK
#define PIN_RCLK   15   // 74HC595 RCLK
#define PIN_PAN    13
#define PIN_TILT    2
#define PIN_TRIG    1   // U0T
#define PIN_ECHO    3   // U0R, through the voltage divider

// 74HC595 outputs QA..QD
#define BIT_GREEN   0
#define BIT_YELLOW  1
#define BIT_RED     2
#define BIT_BUZZER  3

// ---------- Edge parameters ----------
const uint32_t FRAME_PERIOD_MS   = 500;    // 2 fps while someone is seated
const uint32_t IDLE_FRAME_MS     = 5000;   // nobody in front: 1 frame / 5 s
const uint32_t TELEMETRY_MS      = 5000;   // heartbeat + Wi-Fi status
const float    NO_PERSON_CM      = 150.0;  // farther than this = seat empty
const float    FALLBACK_CLOSE_CM = 50.0;   // offline rule: too close
const int PAN_MIN = 20, PAN_MAX = 160, TILT_MIN = 40, TILT_MAX = 140;
const char* FW_VERSION = "0.1.0";

// Team hotspot baked in for the demo; changed later from the website
const char* DEFAULT_SSID = "NHOM06-HOTSPOT";
const char* DEFAULT_PASS = "change-me";
const char* DEFAULT_HOST = "192.168.137.1";  // laptop IP inside the hotspot
const uint16_t DEFAULT_PORT = 80;

Preferences prefs;                 // NVS flash: token, Wi-Fi, servo angles
WebSocketsClient ws;
WebServer setupServer(80);         // local setup page for pairing
Servo panServo, tiltServo;

enum Led  { LED_OFF, LED_GREEN, LED_YELLOW, LED_RED };
enum Buzz { BUZZ_OFF, BUZZ_BEEP, BUZZ_CONT };
uint8_t outBits = 0;
Buzz buzzMode = BUZZ_OFF;
String authHeader;                 // must outlive ws.setExtraHeaders()
bool wsConnected = false;
uint32_t seq = 0, lastMeasure = 0, lastFrame = 0, lastTelemetry = 0;
float lastDistance = -1;

// ---------- 74HC595 outputs ----------
void writeOutputs(uint8_t bits) {
  outBits = bits;
  digitalWrite(PIN_RCLK, LOW);
  shiftOut(PIN_SER, PIN_SRCLK, MSBFIRST, bits);   // bit 0 ends up on QA
  digitalWrite(PIN_RCLK, HIGH);
}

void applyLed(Led m) {
  uint8_t b = outBits & ~((1 << BIT_GREEN) | (1 << BIT_YELLOW) | (1 << BIT_RED));
  if (m == LED_GREEN)  b |= 1 << BIT_GREEN;
  if (m == LED_YELLOW) b |= 1 << BIT_YELLOW;
  if (m == LED_RED)    b |= 1 << BIT_RED;
  if (b != outBits) writeOutputs(b);
}

void updateBuzzer(uint32_t now) {             // called every loop
  bool on = buzzMode == BUZZ_CONT ||
            (buzzMode == BUZZ_BEEP && (now % 1000) < 200);  // 200 ms beep / 1 s
  uint8_t b = on ? (outBits | (1 << BIT_BUZZER)) : (outBits & ~(1 << BIT_BUZZER));
  if (b != outBits) writeOutputs(b);
}

// ---------- HC-SR04: d = v * t / 2, median of 5 readings ----------
float readDistanceOnce() {
  digitalWrite(PIN_TRIG, LOW);  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH); delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  unsigned long t = pulseIn(PIN_ECHO, HIGH, 30000UL);   // timeout ~5 m
  return t == 0 ? -1 : t * 0.0343f / 2.0f;             // 343 m/s at ~20 C
}

float readDistanceCm() {
  float v[5]; int n = 0;
  for (int i = 0; i < 5; i++) {
    float d = readDistanceOnce();
    if (d > 0) v[n++] = d;
    delay(10);
  }
  if (n == 0) return -1;
  std::sort(v, v + n);
  return v[n / 2];
}

// ---------- Servos ----------
void moveServos(int pan, int tilt) {
  pan  = constrain(pan,  PAN_MIN,  PAN_MAX);
  tilt = constrain(tilt, TILT_MIN, TILT_MAX);
  panServo.write(pan);
  tiltServo.write(tilt);
  prefs.putInt("pan", pan);                     // restored on next boot
  prefs.putInt("tilt", tilt);
}

// ---------- Camera (AI-Thinker pin map) ----------
bool initCamera() {
  camera_config_t c = {};
  c.ledc_channel = LEDC_CHANNEL_0;  c.ledc_timer = LEDC_TIMER_0;
  c.pin_d0 = 5;   c.pin_d1 = 18;  c.pin_d2 = 19;  c.pin_d3 = 21;
  c.pin_d4 = 36;  c.pin_d5 = 39;  c.pin_d6 = 34;  c.pin_d7 = 35;
  c.pin_xclk = 0; c.pin_pclk = 22; c.pin_vsync = 25; c.pin_href = 23;
  c.pin_sccb_sda = 26; c.pin_sccb_scl = 27;
  c.pin_pwdn = 32; c.pin_reset = -1;
  c.xclk_freq_hz = 20000000;
  c.pixel_format = PIXFORMAT_JPEG;
  c.frame_size   = FRAMESIZE_VGA;               // 640 x 480
  c.jpeg_quality = 12;                          // 0..63, lower = better
  c.fb_count     = 2;
  c.fb_location  = CAMERA_FB_IN_PSRAM;
  c.grab_mode    = CAMERA_GRAB_LATEST;          // always the newest frame
  return esp_camera_init(&c) == ESP_OK;
}

// ---------- Uplink ----------
// Binary frame: [uint32 seq][uint16 distance_mm][JPEG], big-endian.
void sendFrame(float distanceCm) {
  camera_fb_t* fb = esp_camera_fb_get();
  if (!fb) return;
  size_t total = 6 + fb->len;
  uint8_t* buf = (uint8_t*) ps_malloc(total);
  if (buf) {
    uint32_t s = seq++;
    uint16_t mm = distanceCm < 0 ? 0xFFFF : (uint16_t) (distanceCm * 10.0f);
    buf[0] = s >> 24; buf[1] = s >> 16; buf[2] = s >> 8; buf[3] = s;
    buf[4] = mm >> 8; buf[5] = mm & 0xFF;
    memcpy(buf + 6, fb->buf, fb->len);
    ws.sendBIN(buf, total);
    free(buf);
  }
  esp_camera_fb_return(fb);
}

void sendTelemetry(float distanceCm) {
  JsonDocument doc;
  doc["type"] = "telemetry";
  doc["fw"] = FW_VERSION;
  doc["ip"] = WiFi.localIP().toString();
  doc["ssid"] = WiFi.SSID();
  doc["rssi"] = WiFi.RSSI();
  doc["distance_cm"] = distanceCm;
  doc["uptime_s"] = millis() / 1000;
  String out;
  serializeJson(doc, out);
  ws.sendTXT(out);
}

// ---------- Downlink: {"type":"cmd","led":"red","buzzer":"beep","pan":90} ----------
void handleCommand(uint8_t* payload, size_t len) {
  JsonDocument doc;
  if (deserializeJson(doc, payload, len) || doc["type"] != "cmd") return;
  if (doc["led"].is<const char*>()) {
    String led = doc["led"].as<String>();
    applyLed(led == "green" ? LED_GREEN : led == "yellow" ? LED_YELLOW :
             led == "red"   ? LED_RED   : LED_OFF);
  }
  if (doc["buzzer"].is<const char*>()) {
    String bz = doc["buzzer"].as<String>();
    buzzMode = bz == "beep" ? BUZZ_BEEP : bz == "continuous" ? BUZZ_CONT : BUZZ_OFF;
  }
  if (doc["pan"].is<int>() || doc["tilt"].is<int>())
    moveServos(doc["pan"] | panServo.read(), doc["tilt"] | tiltServo.read());
  if (doc["wifi"].is<JsonObject>()) {           // change Wi-Fi from the website
    prefs.putString("ssid", doc["wifi"]["ssid"].as<String>());
    prefs.putString("pass", doc["wifi"]["pass"].as<String>());
    ESP.restart();
  }
}

void onWsEvent(WStype_t type, uint8_t* payload, size_t len) {
  switch (type) {
    case WStype_CONNECTED:    wsConnected = true; sendTelemetry(lastDistance); break;
    case WStype_DISCONNECTED: wsConnected = false; break;
    case WStype_TEXT:         handleCommand(payload, len); break;
    default: break;
  }
}

// ---------- Pairing: 6-character code from the website -> device token ----------
bool pairDevice(const String& code) {
  HTTPClient http;
  String url = "http://" + prefs.getString("host", DEFAULT_HOST) + ":" +
               String(prefs.getInt("port", DEFAULT_PORT)) + "/api/v1/devices/pair";
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  JsonDocument req;
  req["code"] = code;
  req["hardware_id"] = WiFi.macAddress();
  req["firmware"] = FW_VERSION;
  String body;
  serializeJson(req, body);
  int status = http.POST(body);
  String resp = http.getString();
  http.end();
  if (status != 200) return false;
  JsonDocument res;
  if (deserializeJson(res, resp)) return false;
  String token = res["device_token"] | "";
  if (token.isEmpty()) return false;
  prefs.putString("token", token);              // shown once, kept only here
  return true;
}

void startSetupPage() {                          // http://<device-ip>/
  setupServer.on("/", HTTP_GET, [] {
    setupServer.send(200, "text/html",
      "<form method=POST action=/pair>Pairing code: "
      "<input name=code maxlength=6><button>Pair</button></form>");
  });
  setupServer.on("/pair", HTTP_POST, [] {
    bool ok = pairDevice(setupServer.arg("code"));
    setupServer.send(ok ? 200 : 400, "text/plain",
                     ok ? "Paired, rebooting..." : "Invalid or expired code");
    if (ok) { delay(500); ESP.restart(); }
  });
  setupServer.begin();
}

// ---------- Wi-Fi ----------
void connectWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);                          // lower latency for streaming
  WiFi.begin(prefs.getString("ssid", DEFAULT_SSID).c_str(),
             prefs.getString("pass", DEFAULT_PASS).c_str());
  uint32_t t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 20000) {
    applyLed((millis() / 250) % 2 ? LED_GREEN : LED_OFF);   // blink green
    delay(50);
  }
}

// Device-tier rule while the edge server is unreachable: only "too close"
// can be decided locally (HC-SR04). Slow green blink = offline.
void offlineFallback(uint32_t now) {
  static uint32_t lastCheck = 0;
  if (now - lastCheck < 1000) return;
  lastCheck = now;
  buzzMode = BUZZ_OFF;
  float d = readDistanceCm();
  if (d > 0 && d < FALLBACK_CLOSE_CM) applyLed(LED_RED);
  else applyLed((now / 1000) % 2 ? LED_GREEN : LED_OFF);
}

void setup() {
  pinMode(PIN_SER, OUTPUT); pinMode(PIN_SRCLK, OUTPUT); pinMode(PIN_RCLK, OUTPUT);
  pinMode(PIN_TRIG, OUTPUT); pinMode(PIN_ECHO, INPUT);
  writeOutputs(0);
  prefs.begin("posture", false);

  ESP32PWM::allocateTimer(1);                    // LEDC timer 0 = camera XCLK
  ESP32PWM::allocateTimer(2);
  panServo.setPeriodHertz(50);  tiltServo.setPeriodHertz(50);
  panServo.attach(PIN_PAN, 500, 2400);
  tiltServo.attach(PIN_TILT, 500, 2400);
  moveServos(prefs.getInt("pan", 90), prefs.getInt("tilt", 90));

  if (!initCamera()) { applyLed(LED_RED); delay(3000); ESP.restart(); }
  connectWiFi();
  startSetupPage();

  String token = prefs.getString("token", "");
  if (token.isEmpty()) { applyLed(LED_YELLOW); return; }    // waiting for pairing
  authHeader = "Authorization: Bearer " + token;
  ws.setExtraHeaders(authHeader.c_str());
  ws.onEvent(onWsEvent);
  ws.setReconnectInterval(3000);
  ws.enableHeartbeat(15000, 3000, 2);            // ping/pong detects dead links
  ws.begin(prefs.getString("host", DEFAULT_HOST),
           prefs.getInt("port", DEFAULT_PORT), "/api/v1/devices/ws");
  applyLed(LED_GREEN);
}

void loop() {
  uint32_t now = millis();
  setupServer.handleClient();
  if (authHeader.isEmpty()) return;              // not paired yet
  ws.loop();
  updateBuzzer(now);
  if (!wsConnected) { offlineFallback(now); return; }

  if (now - lastMeasure >= FRAME_PERIOD_MS) {
    lastMeasure = now;
    lastDistance = readDistanceCm();
    bool personLikely = lastDistance > 0 && lastDistance < NO_PERSON_CM;
    // Edge filter: no upload while the seat is empty, except one frame
    // every IDLE_FRAME_MS so the AI can confirm nobody is there.
    if (personLikely || now - lastFrame >= IDLE_FRAME_MS) {
      lastFrame = now;
      sendFrame(lastDistance);
    }
  }
  if (now - lastTelemetry >= TELEMETRY_MS) {
    lastTelemetry = now;
    sendTelemetry(lastDistance);
  }
}
