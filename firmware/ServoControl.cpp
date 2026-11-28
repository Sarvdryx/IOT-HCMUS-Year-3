#include <Arduino.h>
#include "ServoControl.h"
#include "WirelessSerial.h"

namespace {
    // GPIO
    constexpr uint8_t PAN_PIN = 13;
    constexpr uint8_t TILT_PIN = 2;

    // LEDC configuration
    constexpr uint8_t PAN_CHANNEL = 4;
    constexpr uint8_t TILT_CHANNEL = 5;

    constexpr uint32_t PWM_FREQ = 50;
    constexpr uint8_t PWM_RESOLUTION = 16;

    // Servo pulse width (microseconds)
    constexpr int MIN_PULSE_US = 1000;
    constexpr int MAX_PULSE_US = 2000;

    constexpr int PAN_MIN = 30;
    constexpr int PAN_MAX = 150;
    constexpr int TILT_MIN = 0;
    constexpr int TILT_MAX = 50;
    constexpr int PAN_STEP = 5;
    constexpr int TILT_STEP = 3;

    bool initialized = false;

    ServoControl::Angles target = {90, 10};

    uint32_t angleToDuty(int angle)
    {
        angle = constrain(angle, 0, 180);

        uint32_t pulseUs = map(
            angle, 0, 180,
            MIN_PULSE_US, MAX_PULSE_US
        );

        // 50Hz => period = 20,000us
        return (pulseUs * 65536UL) / 20000UL;
    }
}

namespace ServoControl {

    bool begin()
    {
        bool panReady = ledcAttachChannel(
            PAN_PIN, PWM_FREQ,
            PWM_RESOLUTION, PAN_CHANNEL
        );

        bool tiltReady = ledcAttachChannel(
            TILT_PIN, PWM_FREQ,
            PWM_RESOLUTION, TILT_CHANNEL
        );

        if (!panReady || !tiltReady) {
            Serial.println("ERROR: Servo PWM initialization failed");

            if (panReady) ledcDetach(PAN_PIN);
            if (tiltReady) ledcDetach(TILT_PIN);

            return false;
        }

        initialized = true;

        ledcWrite(PAN_PIN, angleToDuty(target.pan));
        ledcWrite(TILT_PIN, angleToDuty(target.tilt));

        Serial.println("Pan-Tilt servos initialized");
        return true;
    }

    bool isReady()
    {
        return initialized;
    }

    Angles targetAngles()
    {
        return target;
    }

    void move(Direction direction)
    {
        switch (direction) {
            case Direction::Left:
                target.pan = min(target.pan + PAN_STEP, PAN_MAX);
                ledcWrite(PAN_PIN, angleToDuty(target.pan));
                break;
            case Direction::Right:
                target.pan = max(target.pan - PAN_STEP, PAN_MIN);
                ledcWrite(PAN_PIN, angleToDuty(target.pan));
                break;
            case Direction::Up:
                target.tilt = max(target.tilt - TILT_STEP, TILT_MIN);
                ledcWrite(TILT_PIN, angleToDuty(target.tilt));
                break;
            case Direction::Down:
                target.tilt = min(target.tilt + TILT_STEP, TILT_MAX);
                ledcWrite(TILT_PIN, angleToDuty(target.tilt));
                break;
        }
    }
}
