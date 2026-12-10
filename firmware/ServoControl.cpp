// Điều khiển hai servo xoay ngang và ngẩng camera bằng PWM.
#include <Arduino.h>
#include "ServoControl.h"
#include "WirelessSerial.h"

namespace {
    constexpr uint8_t PAN_PIN = 13;
    constexpr uint8_t TILT_PIN = 2;

    constexpr uint8_t PAN_CHANNEL = 4;
    constexpr uint8_t TILT_CHANNEL = 5;

    constexpr uint32_t PWM_FREQ = 50;
    constexpr uint8_t PWM_RESOLUTION = 16;

    constexpr int MIN_PULSE_US = 1000;
    constexpr int MAX_PULSE_US = 2000;

    constexpr int PAN_MIN = 30;
    constexpr int PAN_MAX = 150;
    constexpr int TILT_MIN = 0;
    constexpr int TILT_MAX = 50;
    constexpr int PAN_STEP = 5;
    constexpr int TILT_STEP = 10;

    constexpr unsigned long HOLD_MS = 700;

    bool initialized = false;
    bool attachFailed = false;
    bool pulsing = false;
    unsigned long lastMove = 0;

    ServoControl::Angles target = {90, 10};

    // Đổi góc sang độ rộng xung PWM.
    uint32_t angleToDuty(int angle)
    {
        angle = constrain(angle, 0, 180);

        uint32_t pulseUs = map(
            angle, 0, 180,
            MIN_PULSE_US, MAX_PULSE_US
        );

        return (pulseUs * 65536UL) / 20000UL;
    }

    bool attach();

    // Xuất xung cho một servo.
    void drive()
    {
        if (!initialized && !attach()) return;
        ledcWrite(PAN_PIN, angleToDuty(target.pan));
        ledcWrite(TILT_PIN, angleToDuty(target.tilt));
        lastMove = millis();
        pulsing = true;
    }
}

namespace {
    // Gắn kênh PWM cho servo lần đầu có lệnh.
    bool attach()
    {
        bool panReady = ledcAttachChannel(PAN_PIN, PWM_FREQ, PWM_RESOLUTION, PAN_CHANNEL);
        bool tiltReady = ledcAttachChannel(TILT_PIN, PWM_FREQ, PWM_RESOLUTION, TILT_CHANNEL);

        if (!panReady || !tiltReady) {
            Serial.println("ERROR: Servo PWM initialization failed");
            if (panReady) ledcDetach(PAN_PIN);
            if (tiltReady) ledcDetach(TILT_PIN);
            attachFailed = true;
            return false;
        }

        initialized = true;
        Serial.println("Pan-Tilt servos attached");
        return true;
    }
}

namespace ServoControl {
    // Khởi tạo trạng thái servo, chưa phát xung.
    bool begin()
    {
        if (!initialized && !attach()) return false;
        drive();
        return true;
    }

    // Servo đã gắn PWM thành công chưa.
    bool isReady()
    {
        return !attachFailed;
    }

    // Góc đích hiện tại của hai servo.
    Angles targetAngles()
    {
        return target;
    }

    // Xoay một bước theo hướng trái, phải, lên, xuống.
    void move(Direction direction)
    {
        switch (direction) {
            case Direction::Left:
                target.pan = min(target.pan + PAN_STEP, PAN_MAX);
                break;
            case Direction::Right:
                target.pan = max(target.pan - PAN_STEP, PAN_MIN);
                break;
            case Direction::Up:
                target.tilt = max(target.tilt - TILT_STEP, TILT_MIN);
                break;
            case Direction::Down:
                target.tilt = min(target.tilt + TILT_STEP, TILT_MAX);
                break;
        }
        drive();
    }

    // Đặt góc tuyệt đối cho hai servo.
    void setAngles(int pan, int tilt)
    {
        target.pan = constrain(pan, PAN_MIN, PAN_MAX);
        target.tilt = constrain(tilt, TILT_MIN, TILT_MAX);
        drive();
    }

    // Ngắt xung servo ngang sau khi xoay xong để đỡ rung.
    void update()
    {
        if (pulsing && millis() - lastMove > HOLD_MS) {
            ledcWrite(PAN_PIN, 0);
            pulsing = false;
        }
    }
}
