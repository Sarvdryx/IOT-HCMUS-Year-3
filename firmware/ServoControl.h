// Khai báo module servo.
#pragma once

namespace ServoControl {
    enum class Direction { Left, Right, Up, Down };

    // Cặp góc ngang và ngẩng.
    struct Angles {
        int pan;
        int tilt;
    };

    bool begin();
    bool isReady();
    Angles targetAngles();
    void move(Direction direction);
    void setAngles(int pan, int tilt);
    void update();
}
