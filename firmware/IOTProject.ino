#include <Arduino.h>
#include <WiFi.h>

#include "WiFiControl.h"
#include "CameraControl.h"
#include "LEDControl.h"
#include "BuzzerControl.h"
#include "OutputControl.h"
#include "UltrasonicControl.h"
#include "ServoControl.h"
#include "WirelessSerial.h"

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
    OutputControl::begin();   // LED + buzzer follow the edge AI worker (POST /output)

    ServoControl::begin();

    RemoteSerial.stopUART();
    UltrasonicControl::begin();

}

void loop()
{
    WiFiControl::update();
    UltrasonicControl::update();
    OutputControl::update();
    ServoControl::update();
    delay(2);
}
