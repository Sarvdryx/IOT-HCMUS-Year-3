// Khai báo module LED.
#pragma once

namespace LEDControl {
    void begin();
    void set(bool green, bool yellow, bool red);
    void setBuzzer(bool enabled);
    void off();
    void update();
}
