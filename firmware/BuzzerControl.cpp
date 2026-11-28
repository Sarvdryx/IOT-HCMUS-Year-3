
#include <Arduino.h>
#include "BuzzerControl.h"
#include "LEDControl.h"

namespace {
    constexpr unsigned long BEEP_INTERVAL_MS = 500;

    bool buzzerState = false;
    unsigned long lastToggle = 0;
}

namespace BuzzerControl {

    void begin()
    {
        off();
        lastToggle = millis();
        Serial.println("Buzzer module initialized");
    }

    void on()
    {
        buzzerState = true;
        LEDControl::setBuzzer(true);
    }

    void off()
    {
        buzzerState = false;
        LEDControl::setBuzzer(false);
    }

    void update()
    {
        if (millis() - lastToggle < BEEP_INTERVAL_MS) {
            return;
        }

        lastToggle = millis();

        if (buzzerState) {
            off();
        } else {
            on();
        }
    }
}
