
#include <Arduino.h>
#include "ServoControl.h"
#include "WirelessSerial.h"

namespace {
    // GPIO
    constexpr uint8_t PAN_PIN = 13;
    constexpr uint8_t TILT_PIN = 2;

    // LEDC configuration
    constexpr uint8_t PAN_CHANNEL = 8;
    constexpr uint8_t TILT_CHANNEL = 9;

    constexpr uint32_t PWM_FREQ = 50;
    constexpr uint8_t PWM_RESOLUTION = 16;

    // Servo pulse width (microseconds)
    constexpr int MIN_PULSE_US = 1000;
    constexpr int MAX_PULSE_US = 2000;

    // Test settings
    constexpr unsigned long MOVE_INTERVAL_MS = 2000;
    constexpr unsigned long STEP_INTERVAL_MS = 20;

    unsigned long lastMove = 0;
    bool initialized = false;

    int panAngle = 0;
    int tiltAngle = 0;

    enum class Phase {
        PAN_FORWARD,
        TILT_FORWARD,
        TILT_BACKWARD,
        PAN_BACKWARD
    };

    Phase phase = Phase::PAN_FORWARD;

    uint8_t step = 0;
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

        // Initial position
        setAngles(0, 0);

        lastMove = millis();

        Serial.println("Pan-Tilt servos initialized");
        return true;
    }

    void setAngles(int pan, int tilt)
    {
        if (!initialized) return;

        pan = constrain(pan, 0, 180);
        tilt = constrain(tilt, 0, 180);

        ledcWrite(PAN_PIN, angleToDuty(pan));
        ledcWrite(TILT_PIN, angleToDuty(tilt));
    }

    
    void update()
    {
        if (!initialized) return;

        if (millis() - lastMove < STEP_INTERVAL_MS) {
            return;
        }

        lastMove = millis();

        switch (phase) {

            case Phase::PAN_FORWARD:
                panAngle++;

                if (panAngle >= 180) {
                    panAngle = 180;
                    phase = Phase::TILT_FORWARD;
                    Serial.println("Pan reached 180");
                }
                break;

            case Phase::TILT_FORWARD:
                tiltAngle++;

                if (tiltAngle >= 180) {
                    tiltAngle = 180;
                    phase = Phase::TILT_BACKWARD;
                    Serial.println("Tilt reached 180");
                }
                break;

            case Phase::TILT_BACKWARD:
                tiltAngle--;

                if (tiltAngle <= 0) {
                    tiltAngle = 0;
                    phase = Phase::PAN_BACKWARD;
                    Serial.println("Tilt reached 0");
                }
                break;

            case Phase::PAN_BACKWARD:
                panAngle--;

                if (panAngle <= 0) {
                    panAngle = 0;
                    phase = Phase::PAN_FORWARD;
                    Serial.println("Pan reached 0");
                }
                break;
        }

        setAngles(panAngle, tiltAngle);
    }

}
