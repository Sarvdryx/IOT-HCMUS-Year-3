
#include <Arduino.h>
#include "BuzzerControl.h"
#include "LEDControl.h"

namespace {
    constexpr unsigned long BEEP_ON_MS = 150;
    constexpr unsigned long BEEP_PERIOD_MS = 1000;

    BuzzerControl::Mode currentMode = BuzzerControl::Mode::Off;
    bool buzzerState = false;
    unsigned long patternStart = 0;

    void writePin(bool enabled)
    {
        if (enabled != buzzerState) {
            buzzerState = enabled;
            LEDControl::setBuzzer(enabled);
        }
    }
}

namespace BuzzerControl {

    void begin()
    {
        buzzerState = true;     // force the first write
        off();
        Serial.println("Buzzer module initialized");
    }

    void on()
    {
        writePin(true);
    }

    void off()
    {
        writePin(false);
    }

    void setMode(Mode mode)
    {
        if (mode == currentMode) {
            return;
        }
        currentMode = mode;
        patternStart = millis();
        update();
    }

    void update()
    {
        switch (currentMode) {
            case Mode::Off:
                writePin(false);
                break;
            case Mode::Continuous:
                writePin(true);
                break;
            case Mode::Beep:
                writePin((millis() - patternStart) % BEEP_PERIOD_MS < BEEP_ON_MS);
                break;
        }
    }
}
