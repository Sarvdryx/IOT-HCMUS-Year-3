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
    void setAngles(int pan, int tilt);   // absolute angles, clamped to the allowed range
    void update();   // call from loop(): stops the pulses once the servos have reached their angle
}
