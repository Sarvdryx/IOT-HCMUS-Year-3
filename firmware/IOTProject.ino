// Chương trình chính của ESP32-CAM: khởi tạo các module và chạy vòng lặp.
#include <Arduino.h>
#include <WiFi.h>

#include "WifiControl.h"
#include "CameraControl.h"
#include "LEDControl.h"
#include "BuzzerControl.h"
#include "OutputControl.h"
#include "UltrasonicControl.h"
#include "ServoControl.h"
#include "WirelessSerial.h"

// Khởi tạo camera, Wi-Fi, LED, còi, đầu ra và cảm biến khoảng cách.
void setup()
{
    RemoteSerial.begin(115200);

    RemoteSerial.println("ESP32-CAM starting...");

    bool cameraReady = CameraControl::begin();

    bool wifiConnected = WiFiControl::begin();

    if (cameraReady && wifiConnected) {
        CameraControl::startServer();

        RemoteSerial.print("Camera URL: http://");
        RemoteSerial.println(WiFi.localIP());
    }
    LEDControl::begin();
    BuzzerControl::begin();
    OutputControl::begin();

    RemoteSerial.stopUART();
    UltrasonicControl::begin();
}

// Cập nhật Wi-Fi, cảm biến khoảng cách, đầu ra và servo mỗi vòng.
void loop()
{
    WiFiControl::update();
    UltrasonicControl::update();
    OutputControl::update();
    ServoControl::update();
    delay(2);
}
