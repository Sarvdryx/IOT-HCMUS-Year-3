#pragma once

namespace BuzzerControl {
    enum class Mode { Off, Beep, Continuous };

    void begin();
    void on();
    void off();
    void setMode(Mode mode);   // Beep: short beep once per second; Continuous: always on
    void update();             // call from loop(): drives the beep pattern
}
