
#include <Arduino.h>

#include "UltrasonicControl.h"
#include "LEDControl.h"
#include "BuzzerControl.h"
#include "WirelessSerial.h"

namespace {
    // HC-SR04 pins
    constexpr uint8_t TRIG_PIN = 1;
    constexpr uint8_t ECHO_PIN = 3;

    // Distance thresholds (cm)
    constexpr float DANGER_DISTANCE = 5.0f;
    constexpr float WARNING_DISTANCE = 10.0f;

    // Measurement settings
    constexpr unsigned long READ_INTERVAL_MS = 100;
    constexpr unsigned long ECHO_TIMEOUT_US = 25000;

    unsigned long lastRead = 0;
    float lastDistance = -1.0f;

    enum class Zone {
        UNKNOWN,
        SAFE,
        WARNING,
        DANGER
    };

    Zone currentZone = Zone::UNKNOWN;

    float measureDistance()
    {
        digitalWrite(TRIG_PIN, LOW);
        delayMicroseconds(2);

        digitalWrite(TRIG_PIN, HIGH);
        delayMicroseconds(10);
        digitalWrite(TRIG_PIN, LOW);

        unsigned long duration = pulseIn(
            ECHO_PIN,
            HIGH,
            ECHO_TIMEOUT_US
        );

        if (duration == 0) {
            return -1.0f;
        }

        return duration * 0.0343f / 2.0f;
    }

    Zone classifyDistance(float distance)
    {
        if (distance < 0) {
            return Zone::UNKNOWN;
        }

        if (distance <= DANGER_DISTANCE) {
            return Zone::DANGER;
        }

        if (distance <= WARNING_DISTANCE) {
            return Zone::WARNING;
        }

        return Zone::SAFE;
    }

    void applyZone(Zone zone)
    {
        switch (zone) {
            case Zone::SAFE:
                LEDControl::set(true, false, false);
                BuzzerControl::off();
                Serial.println("[ULTRASONIC] SAFE - GREEN");
                break;

            case Zone::WARNING:
                LEDControl::set(false, true, false);
                BuzzerControl::off();
                Serial.println("[ULTRASONIC] WARNING - YELLOW");
                break;

            case Zone::DANGER:
                LEDControl::set(false, false, true);
                BuzzerControl::on();
                Serial.println("[ULTRASONIC] DANGER - RED + BUZZER");
                break;

            case Zone::UNKNOWN:
                LEDControl::off();
                BuzzerControl::off();
                Serial.println("[ULTRASONIC] No echo received");
                break;
        }
    }
}

namespace UltrasonicControl {

    void begin()
    {
        pinMode(TRIG_PIN, OUTPUT);
        pinMode(ECHO_PIN, INPUT);
        digitalWrite(TRIG_PIN, LOW);

        lastDistance = -1.0f;
        currentZone = Zone::UNKNOWN;
        lastRead = millis() - READ_INTERVAL_MS;

        LEDControl::off();
        BuzzerControl::off();

        Serial.println("Ultrasonic module initialized");
    }

    float getDistance()
    {
        return lastDistance;
    }

    void update()
    {
        if (millis() - lastRead < READ_INTERVAL_MS) {
            return;
        }

        lastRead = millis();

        // Measure distance
        lastDistance = measureDistance();

        // Classify distance
        Zone newZone = classifyDistance(lastDistance);

        // Only update outputs when zone changes
        if (newZone != currentZone) {
            currentZone = newZone;
            applyZone(currentZone);
        }
    }
}
