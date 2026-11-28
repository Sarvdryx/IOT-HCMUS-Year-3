#pragma once

#include <Arduino.h>

// LED and buzzer commanded by the edge AI worker (edge/scripts/live_posture.py) through
// POST /output on the Wi-Fi API (port 8080). Without a command for WATCHDOG_MS (worker
// stopped, Wi-Fi lost) both turn off, so the board never keeps a stale alert.
namespace OutputControl {
    void begin();
    // led: green | yellow | red | off, buzzer: off | beep | continuous. False if invalid.
    bool apply(const String& led, const String& buzzer);
    void update();
}
