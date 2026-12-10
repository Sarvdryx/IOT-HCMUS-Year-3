// Nhận lệnh LED và còi từ edge worker, tự tắt khi quá 10 giây không có lệnh.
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
    // Tắt LED và còi lúc khởi động.
    void begin()
    {
        LEDControl::off();
        BuzzerControl::setMode(BuzzerControl::Mode::Off);
        active = false;
    }

    // Áp lệnh LED và còi dạng chữ, trả false nếu lệnh sai.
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

    // Cập nhật còi và tắt mọi thứ khi mất lệnh quá lâu.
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
