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
    // 1000..2000 us covers about half of an SG90's travel, so one "degree" here is ~0.5 degree of
    // the horn: a 3-degree step (~17 us) was barely visible on the tilt axis. 10 -> ~5 degrees.
    constexpr int TILT_STEP = 10;

    // The pan servo only turns the camera sideways and holds its angle through the gear friction:
    // its pulses stop HOLD_MS after a move (no jitter / buzzing while idle, no 50 Hz pulses
    // coupling into the HC-SR04 echo line). The tilt servo carries the camera's weight, so it
    // keeps its pulses all the time; without them the camera would sag back down.
    constexpr unsigned long HOLD_MS = 700;

    bool initialized = false;
    bool attachFailed = false;
    bool pulsing = false;
    unsigned long lastMove = 0;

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

    bool attach();

    void drive()
    {
        // Lazy start: the servos get no PWM until the first command from the website. Starting
        // them in setup() (right as Wi-Fi powers up) pulled the 5V rail down and reset the board.
        if (!initialized && !attach()) return;
        ledcWrite(PAN_PIN, angleToDuty(target.pan));
        ledcWrite(TILT_PIN, angleToDuty(target.tilt));
        lastMove = millis();
        pulsing = true;
    }
}

namespace {
    bool attach()
    {
        bool panReady = ledcAttachChannel(PAN_PIN, PWM_FREQ, PWM_RESOLUTION, PAN_CHANNEL);
        bool tiltReady = ledcAttachChannel(TILT_PIN, PWM_FREQ, PWM_RESOLUTION, TILT_CHANNEL);

        if (!panReady || !tiltReady) {
            Serial.println("ERROR: Servo PWM initialization failed");
            if (panReady) ledcDetach(PAN_PIN);
            if (tiltReady) ledcDetach(TILT_PIN);
            attachFailed = true;
            return false;
        }

        initialized = true;
        Serial.println("Pan-Tilt servos attached");
        return true;
    }
}

namespace ServoControl {

    bool begin()
    {
        if (!initialized && !attach()) return false;
        drive();
        return true;
    }

    bool isReady()
    {
        return !attachFailed;   // not attached yet still counts: the first command attaches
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
                break;
            case Direction::Right:
                target.pan = max(target.pan - PAN_STEP, PAN_MIN);
                break;
            case Direction::Up:
                target.tilt = max(target.tilt - TILT_STEP, TILT_MIN);
                break;
            case Direction::Down:
                target.tilt = min(target.tilt + TILT_STEP, TILT_MAX);
                break;
        }
        drive();
    }

    void setAngles(int pan, int tilt)
    {
        target.pan = constrain(pan, PAN_MIN, PAN_MAX);
        target.tilt = constrain(tilt, TILT_MIN, TILT_MAX);
        drive();
    }

    void update()
    {
        if (pulsing && millis() - lastMove > HOLD_MS) {
            ledcWrite(PAN_PIN, 0);       // duty 0: the pin stays low, no more pulses (tilt keeps holding)
            pulsing = false;
        }
    }
}
