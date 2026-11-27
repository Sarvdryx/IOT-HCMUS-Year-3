
#include <Arduino.h>
#include "LEDControl.h"
#include "WirelessSerial.h"

namespace {
    // ESP32-CAM -> 74HC595
    constexpr uint8_t DATA_PIN = 12;
    constexpr uint8_t CLOCK_PIN = 14;
    constexpr uint8_t LATCH_PIN = 15;

    // 74HC595 outputs
    // QA = bit 0, QB = bit 1, QC = bit 2
    constexpr uint8_t GREEN_BIT = 0;
    constexpr uint8_t YELLOW_BIT = 1;
    constexpr uint8_t RED_BIT = 2;

    uint8_t registerState = 0;
    constexpr uint8_t BUZZER_BIT = 3;
    constexpr uint8_t LED_MASK = 0b00000111;

    constexpr unsigned long TEST_INTERVAL_MS = 1000;

    unsigned long lastUpdate = 0;
    uint8_t step = 0;

    void writeRegister(uint8_t data)
    {
        digitalWrite(LATCH_PIN, LOW);

        shiftOut(
            DATA_PIN,
            CLOCK_PIN,
            MSBFIRST,
            data
        );

        digitalWrite(LATCH_PIN, HIGH);
    }

    
}

namespace LEDControl {

    void begin()
    {
        pinMode(DATA_PIN, OUTPUT);
        pinMode(CLOCK_PIN, OUTPUT);
        pinMode(LATCH_PIN, OUTPUT);

        digitalWrite(DATA_PIN, LOW);
        digitalWrite(CLOCK_PIN, LOW);
        digitalWrite(LATCH_PIN, LOW);

        off();

        lastUpdate = millis();
        Serial.println("LED module initialized");
    }
    void off()
    {
        registerState &= ~LED_MASK;
        writeRegister(registerState);
    }
    void set(bool green, bool yellow, bool red)
    {
        uint8_t ledData = 0;

        if (green)  ledData |= (1 << GREEN_BIT);
        if (yellow) ledData |= (1 << YELLOW_BIT);
        if (red)    ledData |= (1 << RED_BIT);

        // Chỉ thay đổi ba bit LED
        registerState = (registerState & ~LED_MASK) | ledData;

        writeRegister(registerState);
    }

    void setBuzzer(bool enabled)
    {
        if (enabled) {
            registerState |= (1 << BUZZER_BIT);
        } else {
            registerState &= ~(1 << BUZZER_BIT);
        }

        writeRegister(registerState);
    }


    void update()
    {
        if (millis() - lastUpdate < TEST_INTERVAL_MS) {
            return;
        }

        lastUpdate = millis();

        switch (step) {
            case 0:
                set(true, false, false);
                Serial.println("[LED] GREEN");
                break;

            case 1:
                set(false, true, false);
                Serial.println("[LED] YELLOW");
                break;

            case 2:
                set(false, false, true);
                Serial.println("[LED] RED");
                break;

            case 3:
                set(true, true, true);
                Serial.println("[LED] ALL ON");
                break;

            case 4:
                off();
                Serial.println("[LED] ALL OFF");
                break;
        }

        step = (step + 1) % 5;
    }
}
