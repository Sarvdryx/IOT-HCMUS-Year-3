#pragma once

namespace ServoControl {
    enum class Direction { Left, Right, Up, Down };

    struct Angles {
        int pan;
        int tilt;
    };

    bool begin();
    bool isReady();
    Angles targetAngles();
    void move(Direction direction);
}
