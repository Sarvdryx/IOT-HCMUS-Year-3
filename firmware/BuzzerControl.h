// Khai báo module điều khiển còi.
#pragma once

namespace BuzzerControl {
    enum class Mode { Off, Beep, Continuous };

    void begin();
    void on();
    void off();
    void setMode(Mode mode);
    void update();
}
