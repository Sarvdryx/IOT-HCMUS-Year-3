
#include <Arduino.h>

#include "UltrasonicControl.h"

// Measures only. The LED and buzzer are decided by the edge AI worker (OutputControl), which
// reads this distance through GET/POST /output and raises "too close" itself.
namespace {
    // HC-SR04 pins (UART pins, free after RemoteSerial.stopUART())
    constexpr uint8_t TRIG_PIN = 1;
    constexpr uint8_t ECHO_PIN = 3;

    constexpr unsigned long READ_INTERVAL_MS = 100;
    constexpr unsigned long ECHO_TIMEOUT_US = 25000;     // ~4 m
    constexpr float MIN_CM = 2.0f;                        // HC-SR04 range
    constexpr float MAX_CM = 400.0f;
    constexpr unsigned long STALE_MS = 1000;              // no valid echo for this long -> unknown

    constexpr int WINDOW = 5;                             // median of the last readings: one noisy echo
    float readings[WINDOW];                               // cannot fake a "very close" distance
    int count = 0;
    int next = 0;

    unsigned long lastRead = 0;
    unsigned long lastValid = 0;

    float measureDistance()
    {
        digitalWrite(TRIG_PIN, LOW);
        delayMicroseconds(2);
        digitalWrite(TRIG_PIN, HIGH);
        delayMicroseconds(10);
        digitalWrite(TRIG_PIN, LOW);

        unsigned long duration = pulseIn(ECHO_PIN, HIGH, ECHO_TIMEOUT_US);
        if (duration == 0) {
            return -1.0f;
        }
        return duration * 0.0343f / 2.0f;
    }
}

namespace UltrasonicControl {

    void begin()
    {
        pinMode(TRIG_PIN, OUTPUT);
        pinMode(ECHO_PIN, INPUT);
        digitalWrite(TRIG_PIN, LOW);
        count = next = 0;
        lastRead = millis() - READ_INTERVAL_MS;
        Serial.println("Ultrasonic module initialized");
    }

    float getDistance()
    {
        if (count == 0 || millis() - lastValid > STALE_MS) {
            return -1.0f;
        }
        float sorted[WINDOW];
        for (int i = 0; i < count; i++) {
            sorted[i] = readings[i];
        }
        for (int i = 1; i < count; i++) {                 // insertion sort, at most 5 values
            float v = sorted[i];
            int j = i - 1;
            while (j >= 0 && sorted[j] > v) {
                sorted[j + 1] = sorted[j];
                j--;
            }
            sorted[j + 1] = v;
        }
        return sorted[count / 2];
    }

    void update()
    {
        if (millis() - lastRead < READ_INTERVAL_MS) {
            return;
        }
        lastRead = millis();

        float d = measureDistance();
        if (d < MIN_CM || d > MAX_CM) {
            return;                                       // no echo or out of range: ignore
        }
        readings[next] = d;
        next = (next + 1) % WINDOW;
        if (count < WINDOW) {
            count++;
        }
        lastValid = millis();
    }
}
