/*
 * Pico 2W game controller for Nova Blast
 *
 * Hardware:
 *   IMU  : MPU-6050 on I2C1 — SDA=GP2, SCL=GP3
 *   SHOOT: momentary push-button, GPIO 16 → GND  (internal pull-up)
 *
 * USB HID output (keyboard report only):
 *   Tilt right  → D     (ship right)
 *   Tilt left   → A     (ship left)
 *   Tilt forward → W    (ship up)
 *   Tilt back   → S     (ship down)
 *   Button press → SPACE (shoot / start)
 *
 * If tilt directions feel reversed, swap the sign checks for ax/ay below.
 */

#include <stdlib.h>
#include <string.h>

#include "bsp/board_api.h"
#include "tusb.h"
#include "hardware/gpio.h"
#include "hardware/i2c.h"

#include "usb_descriptors.h"

//--------------------------------------------------------------------+
// IMU (MPU-6050) — I2C1 on GP2/GP3
//--------------------------------------------------------------------+
#define IMU_SDA       2
#define IMU_SCL       3
#define IMU_ADDR      0x68
#define PWR_MGMT_1    0x6B
#define ACCEL_CONFIG  0x1C
#define ACCEL_XOUT_H  0x3B

// Shoot button: GPIO 16, active-low with internal pull-up
#define SHOOT_PIN     16

// Raw acceleration threshold to register a tilt (~0.18 g at ±2 g range)
#define IMU_DEADZONE  3000

static void imu_write(uint8_t reg, uint8_t val) {
    uint8_t buf[2] = {reg, val};
    i2c_write_blocking(i2c1, IMU_ADDR, buf, 2, false);
}

static void imu_read(int16_t *ax, int16_t *ay) {
    uint8_t buf[6];
    uint8_t reg = ACCEL_XOUT_H;
    i2c_write_blocking(i2c1, IMU_ADDR, &reg, 1, true);
    i2c_read_blocking(i2c1, IMU_ADDR, buf, 6, false);
    *ax = (int16_t)((buf[0] << 8) | buf[1]);
    *ay = (int16_t)((buf[2] << 8) | buf[3]);
}

static void imu_init(void) {
    i2c_init(i2c1, 400 * 1000);
    gpio_set_function(IMU_SDA, GPIO_FUNC_I2C);
    gpio_set_function(IMU_SCL, GPIO_FUNC_I2C);
    gpio_pull_up(IMU_SDA);
    gpio_pull_up(IMU_SCL);
    sleep_ms(100);
    imu_write(PWR_MGMT_1,   0x00);  // wake up
    imu_write(ACCEL_CONFIG, 0x00);  // ±2 g range
}

//--------------------------------------------------------------------+
// LED blink state
//--------------------------------------------------------------------+
enum {
    BLINK_NOT_MOUNTED = 250,
    BLINK_MOUNTED     = 1000,
    BLINK_SUSPENDED   = 2500,
};

static uint32_t blink_interval_ms = BLINK_NOT_MOUNTED;

//--------------------------------------------------------------------+
// Forward declarations
//--------------------------------------------------------------------+
void hid_task(void);
void led_blinking_task(void);

//--------------------------------------------------------------------+
// Main
//--------------------------------------------------------------------+
int main(void) {
    board_init();
    imu_init();

    gpio_init(SHOOT_PIN);
    gpio_set_dir(SHOOT_PIN, GPIO_IN);
    gpio_pull_up(SHOOT_PIN);

    tud_init(BOARD_TUD_RHPORT);
    if (board_init_after_tusb) {
        board_init_after_tusb();
    }

    while (1) {
        tud_task();
        hid_task();
        led_blinking_task();
    }
}

//--------------------------------------------------------------------+
// HID keyboard report
//--------------------------------------------------------------------+
static void send_keyboard_report(void) {
    if (!tud_hid_ready()) return;

    int16_t ax, ay;
    imu_read(&ax, &ay);

    uint8_t keycode[6] = {0};
    uint8_t n = 0;

    // Left/right: tilt along X axis
    if      (ax >  IMU_DEADZONE && n < 6) keycode[n++] = HID_KEY_A;
    else if (ax < -IMU_DEADZONE && n < 6) keycode[n++] = HID_KEY_D;

    // Forward/back: tilt along Y axis (forward = W / up on screen)
    if      (ay < -IMU_DEADZONE && n < 6) keycode[n++] = HID_KEY_W;
    else if (ay >  IMU_DEADZONE && n < 6) keycode[n++] = HID_KEY_S;

    // Shoot button (active-low) → SPACE
    if (!gpio_get(SHOOT_PIN) && n < 6) keycode[n++] = HID_KEY_SPACE;

    tud_hid_keyboard_report(REPORT_ID_KEYBOARD, 0, keycode);
}

void hid_task(void) {
    const uint32_t interval_ms = 10;
    static uint32_t start_ms = 0;
    if (board_millis() - start_ms < interval_ms) return;
    start_ms += interval_ms;

    if (tud_suspended() && !gpio_get(SHOOT_PIN)) {
        tud_remote_wakeup();
    } else {
        send_keyboard_report();
    }
}

void led_blinking_task(void) {
    static uint32_t start_ms = 0;
    static bool led_state = false;
    if (!blink_interval_ms) return;
    if (board_millis() - start_ms < blink_interval_ms) return;
    start_ms += blink_interval_ms;
    board_led_write(led_state);
    led_state = !led_state;
}

//--------------------------------------------------------------------+
// TinyUSB device callbacks
//--------------------------------------------------------------------+
void tud_mount_cb(void)   { blink_interval_ms = BLINK_MOUNTED; }
void tud_umount_cb(void)  { blink_interval_ms = BLINK_NOT_MOUNTED; }
void tud_suspend_cb(bool remote_wakeup_en) {
    (void)remote_wakeup_en;
    blink_interval_ms = BLINK_SUSPENDED;
}
void tud_resume_cb(void) {
    blink_interval_ms = tud_mounted() ? BLINK_MOUNTED : BLINK_NOT_MOUNTED;
}

uint16_t tud_hid_get_report_cb(uint8_t instance, uint8_t report_id,
                                hid_report_type_t report_type,
                                uint8_t *buffer, uint16_t reqlen) {
    (void)instance; (void)report_id; (void)report_type; (void)buffer; (void)reqlen;
    return 0;
}

void tud_hid_set_report_cb(uint8_t instance, uint8_t report_id,
                            hid_report_type_t report_type,
                            uint8_t const *buffer, uint16_t bufsize) {
    (void)instance; (void)report_id; (void)report_type; (void)buffer; (void)bufsize;
}

void tud_hid_report_complete_cb(uint8_t instance, uint8_t const *report, uint16_t len) {
    (void)instance; (void)report; (void)len;
}
