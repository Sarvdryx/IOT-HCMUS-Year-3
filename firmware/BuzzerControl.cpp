// Điều khiển còi qua thanh ghi dịch: tắt, kêu ngắt quãng, kêu liên tục.
#include <Arduino.h>
#include "BuzzerControl.h"
#include "LEDControl.h"

namespace {
    constexpr unsigned long BEEP_ON_MS = 150;
    constexpr unsigned long BEEP_PERIOD_MS = 1000;

    BuzzerControl::Mode currentMode = BuzzerControl::Mode::Off;
    bool buzzerState = false;
    unsigned long patternStart = 0;

    // Bật hoặc tắt còi khi trạng thái thay đổi.
    void writePin(bool enabled)
    {
        if (enabled != buzzerState) {
            buzzerState = enabled;
            LEDControl::setBuzzer(enabled);
        }
    }
}

namespace BuzzerControl {
    // Khởi tạo còi ở trạng thái tắt.
    void begin()
    {
        buzzerState = true;
        off();
        Serial.println("Buzzer module initialized");
    }

    // Bật còi.
    void on()
    {
        writePin(true);
    }

    // Tắt còi.
    void off()
    {
        writePin(false);
    }

    // Chọn chế độ kêu của còi.
    void setMode(Mode mode)
    {
        if (mode == currentMode) {
            return;
        }
        currentMode = mode;
        patternStart = millis();
        update();
    }

    // Bật tắt còi theo nhịp của chế độ đang chọn, gọi trong loop.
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
