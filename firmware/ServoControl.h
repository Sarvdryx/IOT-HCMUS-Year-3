#pragma once

namespace ServoControl {
    bool begin();
    void update();
    void setAngles(int pan, int tilt);
}