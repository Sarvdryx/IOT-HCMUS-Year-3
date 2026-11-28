#include <Arduino.h>

#include "OutputControl.h"
#include "LEDControl.h"
#include "BuzzerControl.h"
#include "WirelessSerial.h"

namespace {
    constexpr unsigned long WATCHDOG_MS = 10000;

    unsigned long lastCommand = 0;
    bool active = false;
}

namespace OutputControl {

    void begin()
    {
        LEDControl::off();
        BuzzerControl::setMode(BuzzerControl::Mode::Off);
        active = false;
    }

    bool apply(const String& led, const String& buzzer)
    {
        BuzzerControl::Mode mode;
        if (buzzer == "off") mode = BuzzerControl::Mode::Off;
        else if (buzzer == "beep") mode = BuzzerControl::Mode::Beep;
        else if (buzzer == "continuous") mode = BuzzerControl::Mode::Continuous;
        else return false;

        if (led == "green") LEDControl::set(true, false, false);
        else if (led == "yellow") LEDControl::set(false, true, false);
        else if (led == "red") LEDControl::set(false, false, true);
        else if (led == "off") LEDControl::off();
        else return false;

        BuzzerControl::setMode(mode);
        lastCommand = millis();
        active = true;
        return true;
    }

    void update()
    {
        BuzzerControl::update();

        if (active && millis() - lastCommand > WATCHDOG_MS) {
            LEDControl::off();
            BuzzerControl::setMode(BuzzerControl::Mode::Off);
            active = false;
            RemoteSerial.println("[output] no command from the edge worker for 10 s: LED and buzzer off");
        }
    }
}
