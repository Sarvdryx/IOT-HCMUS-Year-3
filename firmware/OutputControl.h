// Khai báo module đầu ra LED và còi.
#pragma once

#include <Arduino.h>

namespace OutputControl {
    void begin();
    bool apply(const String& led, const String& buzzer);
    void update();
}
