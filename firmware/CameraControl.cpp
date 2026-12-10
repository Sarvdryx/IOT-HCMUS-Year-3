#include <Arduino.h>
#include "esp_camera.h"

#include "CameraControl.h"
#include "board_config.h"
#include "WirelessSerial.h"
// Hàm này được định nghĩa trong mã Camera Web Server
void startCameraServer();

namespace 
{
    bool cameraInitialized = false;
    bool serverStarted = false;
}

namespace CameraControl
{
  bool begin()
  {
    if (cameraInitialized)
    {
      return true;
    }

    camera_config_t config = {};
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer = LEDC_TIMER_0;

    config.pin_d0 = Y2_GPIO_NUM;
    config.pin_d1 = Y3_GPIO_NUM;
    config.pin_d2 = Y4_GPIO_NUM;
    config.pin_d3 = Y5_GPIO_NUM;
    config.pin_d4 = Y6_GPIO_NUM;
    config.pin_d5 = Y7_GPIO_NUM;
    config.pin_d6 = Y8_GPIO_NUM;
    config.pin_d7 = Y9_GPIO_NUM;
    config.pin_xclk = XCLK_GPIO_NUM;
    config.pin_pclk = PCLK_GPIO_NUM;
    config.pin_vsync = VSYNC_GPIO_NUM;
    config.pin_href = HREF_GPIO_NUM;
    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;
    config.pin_pwdn = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;
    
    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;
    if (psramFound()) {
      // AI-Thinker has 4 MB PSRAM: VGA 640x480 for a sharp Live page and better MediaPipe input
      // (~30 KB per frame at quality 12, ~15-20 fps on a normal home Wi-Fi).
      // Two frame buffers + GRAB_LATEST: the sensor fills one buffer while Wi-Fi sends the other,
      // and the stream always gets the newest picture (with 1 buffer + WHEN_EMPTY capture and
      // send took turns, and each frame was already one capture old when it left the board).
      config.frame_size = FRAMESIZE_VGA;
      config.jpeg_quality = 12;          // 0-63, lower = better
      config.fb_count = 2;
      config.grab_mode = CAMERA_GRAB_LATEST;
      config.fb_location = CAMERA_FB_IN_PSRAM;
    } else {
      // no PSRAM: one small buffer in DRAM, as before
      config.frame_size = FRAMESIZE_QVGA;
      config.jpeg_quality = 20;
      config.fb_count = 1;
      config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
      config.fb_location = CAMERA_FB_IN_DRAM;
    }

    esp_err_t error = esp_camera_init(&config);
    if (error != ESP_OK) {
      Serial.printf("ERROR: Camera init failed: 0x%x\n", error);
      return false;
    }

    cameraInitialized = true;
    Serial.println("Camera initialized");
    return true;

  }
  void startServer()
  {
      if (!cameraInitialized) {
          Serial.println("ERROR: Camera not initialized");
          return;
      }

      if (serverStarted) {
          return;
      }

      startCameraServer();

      serverStarted = true;
      Serial.println("Camera server startup requested");
  }
}