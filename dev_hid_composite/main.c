/*
 * The MIT License (MIT)
 *
 * Copyright (c) 2019 Ha Thach (tinyusb.org)
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in
 * all copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
 * THE SOFTWARE.
 *
 */

#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <math.h>

#include "bsp/board_api.h"
#include "tusb.h"
#include "hardware/gpio.h"
#include "hardware/i2c.h"

#include "usb_descriptors.h"

//--------------------------------------------------------------------+
// IMU (MPU-6050) via I2C1 on GP2/GP3
//--------------------------------------------------------------------+
#define IMU_SDA      2
#define IMU_SCL      3
#define IMU_ADDR     0x68
#define PWR_MGMT_1   0x6B
#define ACCEL_CONFIG 0x1C
#define GYRO_CONFIG  0x1B
#define ACCEL_XOUT_H 0x3B

static void imu_write(uint8_t reg, uint8_t val) {
    uint8_t buf[2] = {reg, val};
    i2c_write_blocking(i2c1, IMU_ADDR, buf, 2, false);
}

static void imu_read(int16_t *ax, int16_t *ay) {
    uint8_t buf[6];
    uint8_t reg = ACCEL_XOUT_H;
    // Tell the IMU which register to start reading from, keep the bus held (true)
    i2c_write_blocking(i2c1, IMU_ADDR, &reg, 1, true);
    // Read 6 bytes: ACCEL_X high, ACCEL_X low, ACCEL_Y high, ACCEL_Y low, ACCEL_Z high, ACCEL_Z low
    i2c_read_blocking(i2c1, IMU_ADDR, buf, 6, false);
    // Each axis is a 16-bit signed value split across two bytes (big-endian)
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
    imu_write(ACCEL_CONFIG, 0x00);  // ±2g
    imu_write(GYRO_CONFIG,  0x18);  // ±2000 dps
}

//--------------------------------------------------------------------+
// CONSTANTS, GLOBALS, AND FORWARD DECLARATIONS
//--------------------------------------------------------------------+

/* Blink pattern
 * - 250 ms  : device not mounted
 * - 1000 ms : device mounted
 * - 2500 ms : device is suspended
 */
enum  {
  BLINK_NOT_MOUNTED = 250,
  BLINK_MOUNTED = 1000,
  BLINK_SUSPENDED = 2500,
};

enum {
  MODE_IMU = 0,
  MODE_CIRCLE = 1
};

#define MODE_BUTTON_PIN   16
#define MODE_LED_PIN       18
#define CIRCLE_RADIUS      14.0f   // pixels
#define CIRCLE_STEP_RAD    0.03f   // radians advanced each 10ms frame
#define TWO_PI             6.28318f

#define IMU_DEADZONE       1500
#define IMU_LVL1_THRESH    4000
#define IMU_LVL2_THRESH    7200
#define IMU_LVL3_THRESH   10800

// Clamp a 32-bit value to the [-127, 127] range that an int8_t HID delta accepts
#define CLAMP_INT8(v)  (int8_t)((v) >  127 ?  127 : (v) < -127 ? -127 : (v))

static uint32_t blink_interval_ms = BLINK_NOT_MOUNTED;
static uint8_t current_mode = MODE_IMU;
static bool last_button_state = false;
static uint32_t last_debounce_time = 0;
static const uint32_t DEBOUNCE_MS = 30;

void led_blinking_task(void);
void hid_task(void);
static void mode_button_task(void);
static void get_circle_mouse_delta(int8_t *deltax, int8_t *deltay);
static int8_t imu_to_step_delta(int16_t accel_raw, bool invert_dir);

/*------------- MAIN -------------*/
int main(void)
{
  board_init();

  imu_init();

  gpio_init(MODE_BUTTON_PIN);
  gpio_set_dir(MODE_BUTTON_PIN, GPIO_IN);
  gpio_pull_up(MODE_BUTTON_PIN);

  gpio_init(MODE_LED_PIN);
  gpio_set_dir(MODE_LED_PIN, GPIO_OUT);
  gpio_put(MODE_LED_PIN, current_mode == MODE_CIRCLE);

  // init device stack on configured roothub port
  tud_init(BOARD_TUD_RHPORT);

  if (board_init_after_tusb) {
    board_init_after_tusb();
  }

  while (1)
  {
    tud_task(); // tinyusb device task
    led_blinking_task();

    hid_task();
  }
}

// Called every 10ms from hid_task(). Toggles current_mode between MODE_IMU
// and MODE_CIRCLE on each new button press. The debounce guard ignores
// presses that arrive within DEBOUNCE_MS of the last accepted one.
static void mode_button_task(void)
{
  bool is_pressed = !gpio_get(MODE_BUTTON_PIN); // pin is active-low (pulled up)
  uint32_t now_ms = board_millis();

  // Detect a rising edge (button just went from not-pressed to pressed)
  bool is_new_press = (is_pressed && !last_button_state);

  // Only accept the press if enough time has passed since the last one
  bool debounce_done = ((now_ms - last_debounce_time) > DEBOUNCE_MS);

  if (is_new_press && debounce_done)
  {
    // Toggle between the two modes
    current_mode = (current_mode == MODE_CIRCLE) ? MODE_IMU : MODE_CIRCLE;

    // LED on = circle mode, LED off = IMU mode
    gpio_put(MODE_LED_PIN, current_mode == MODE_CIRCLE);
    last_debounce_time = now_ms;
  }

  last_button_state = is_pressed;
}

static void get_circle_mouse_delta(int8_t *deltax, int8_t *deltay)
{
  static float angle = 0.0f;

  *deltax = (int8_t) (CIRCLE_RADIUS * cosf(angle));
  *deltay = (int8_t) (CIRCLE_RADIUS * sinf(angle));

  angle += CIRCLE_STEP_RAD;
  if (angle >= TWO_PI)
  {
    angle = 0.0f;
  }
}

// Convert raw IMU acceleration to 4 discrete cursor-speed levels.
// This avoids noisy tiny movements and produces predictable stepping.
static int8_t imu_to_step_delta(int16_t accel_raw, bool invert_dir)
{
  int32_t mag = abs(accel_raw);
  int8_t step = 0;

  if (mag < IMU_DEADZONE)
  {
    step = 0;
  }
  else if (mag < IMU_LVL1_THRESH)
  {
    step = 2;
  }
  else if (mag < IMU_LVL2_THRESH)
  {
    step = 4;
  }
  else if (mag < IMU_LVL3_THRESH)
  {
    step = 6;
  }
  else
  {
    step = 8;
  }

  if (accel_raw < 0)
  {
    step = -step;
  }

  if (invert_dir)
  {
    step = -step;
  }

  return step;
}

//--------------------------------------------------------------------+
// Device callbacks
//--------------------------------------------------------------------+

// Invoked when device is mounted
void tud_mount_cb(void)
{
  blink_interval_ms = BLINK_MOUNTED;
}

// Invoked when device is unmounted
void tud_umount_cb(void)
{
  blink_interval_ms = BLINK_NOT_MOUNTED;
}

// Invoked when usb bus is suspended
// remote_wakeup_en : if host allow us  to perform remote wakeup
// Within 7ms, device must draw an average of current less than 2.5 mA from bus
void tud_suspend_cb(bool remote_wakeup_en)
{
  (void) remote_wakeup_en;
  blink_interval_ms = BLINK_SUSPENDED;
}

// Invoked when usb bus is resumed
void tud_resume_cb(void)
{
  blink_interval_ms = tud_mounted() ? BLINK_MOUNTED : BLINK_NOT_MOUNTED;
}

//--------------------------------------------------------------------+
// USB HID
//--------------------------------------------------------------------+

static void send_hid_report(uint8_t report_id, uint32_t btn)
{
  // skip if hid is not ready yet
  if ( !tud_hid_ready() ) return;

  switch(report_id)
  {
    case REPORT_ID_KEYBOARD:
    {
      // Track whether a key is held so we send exactly one key-release report
      static bool has_keyboard_key = false;

      if ( btn )
      {
        uint8_t keycode[6] = { 0 };
        keycode[0] = HID_KEY_A;

        tud_hid_keyboard_report(REPORT_ID_KEYBOARD, 0, keycode);
        has_keyboard_key = true;
      }else
      {
        // send empty key report if previously has key pressed
        if (has_keyboard_key) tud_hid_keyboard_report(REPORT_ID_KEYBOARD, 0, NULL);
        has_keyboard_key = false;
      }
    }
    break;

    case REPORT_ID_MOUSE:
    {
      int8_t deltax = 0;
      int8_t deltay = 0;

      if (current_mode == MODE_CIRCLE)
      {
        // Autonomous circle mode: move cursor in a circle using pre-computed deltas
        get_circle_mouse_delta(&deltax, &deltay);
      } else
      {
        // IMU mode: tilt the board to move the cursor
        int16_t ax, ay;
        imu_read(&ax, &ay);
        deltax = imu_to_step_delta(ax, true);
        deltay = imu_to_step_delta(ay, false);
      }

      tud_hid_mouse_report(REPORT_ID_MOUSE, 0x00, deltax, deltay, 0, 0);
    }
    break;

    case REPORT_ID_CONSUMER_CONTROL:
    {
      // Track whether a key is held so we send exactly one key-release report
      static bool has_consumer_key = false;

      if ( btn )
      {
        // volume down
        uint16_t volume_down = HID_USAGE_CONSUMER_VOLUME_DECREMENT;
        tud_hid_report(REPORT_ID_CONSUMER_CONTROL, &volume_down, 2);
        has_consumer_key = true;
      }else
      {
        // send empty key report (release key) if previously has key pressed
        uint16_t empty_key = 0;
        if (has_consumer_key) tud_hid_report(REPORT_ID_CONSUMER_CONTROL, &empty_key, 2);
        has_consumer_key = false;
      }
    }
    break;

    case REPORT_ID_GAMEPAD:
    {
      // Track whether a key is held so we send exactly one key-release report
      static bool has_gamepad_key = false;

      hid_gamepad_report_t report =
      {
        .x   = 0, .y = 0, .z = 0, .rz = 0, .rx = 0, .ry = 0,
        .hat = 0, .buttons = 0
      };

      if ( btn )
      {
        report.hat = GAMEPAD_HAT_UP;
        report.buttons = GAMEPAD_BUTTON_A;
        tud_hid_report(REPORT_ID_GAMEPAD, &report, sizeof(report));

        has_gamepad_key = true;
      }else
      {
        report.hat = GAMEPAD_HAT_CENTERED;
        report.buttons = 0;
        if (has_gamepad_key) tud_hid_report(REPORT_ID_GAMEPAD, &report, sizeof(report));
        has_gamepad_key = false;
      }
    }
    break;

    default: break;
  }
}

// Sends HID reports on a 10ms schedule. Only the first report (mouse) is sent
// here; the rest are chained via tud_hid_report_complete_cb() so each report
// is only sent after the previous one has been acknowledged by the host.
void hid_task(void)
{
  // Poll every 10ms
  const uint32_t interval_ms = 10;
  static uint32_t start_ms = 0;

  if ( board_millis() - start_ms < interval_ms) return; // not enough time
  start_ms += interval_ms;

  mode_button_task();

  uint32_t const btn = board_button_read();

  // Remote wakeup
  if ( tud_suspended() && btn )
  {
    // Wake up host if we are in suspend mode
    // and REMOTE_WAKEUP feature is enabled by host
    tud_remote_wakeup();
  }else
  {
    // Send the 1st of report chain, the rest will be sent by tud_hid_report_complete_cb()
    send_hid_report(REPORT_ID_MOUSE, btn);
  }
}

// Called by TinyUSB after each report is successfully delivered to the host.
// We use this to send the next report in the chain (keyboard → mouse → consumer → gamepad).
// report[0] holds the report ID of the just-completed report, so incrementing it
// gives us the next one. Stops when all report IDs have been sent.
void tud_hid_report_complete_cb(uint8_t instance, uint8_t const* report, uint16_t len)
{
  (void) instance;
  (void) len;

  uint8_t next_report_id = report[0] + 1u;

  if (next_report_id < REPORT_ID_COUNT)
  {
    send_hid_report(next_report_id, board_button_read());
  }
}

// Invoked when received GET_REPORT control request
// Application must fill buffer report's content and return its length.
// Return zero will cause the stack to STALL request
uint16_t tud_hid_get_report_cb(uint8_t instance, uint8_t report_id, hid_report_type_t report_type, uint8_t* buffer, uint16_t reqlen)
{
  // TODO not Implemented
  (void) instance;
  (void) report_id;
  (void) report_type;
  (void) buffer;
  (void) reqlen;

  return 0;
}

// Invoked when received SET_REPORT control request or
// received data on OUT endpoint ( Report ID = 0, Type = 0 )
void tud_hid_set_report_cb(uint8_t instance, uint8_t report_id, hid_report_type_t report_type, uint8_t const* buffer, uint16_t bufsize)
{
  (void) instance;

  if (report_type == HID_REPORT_TYPE_OUTPUT)
  {
    // Set keyboard LED e.g Capslock, Numlock etc...
    if (report_id == REPORT_ID_KEYBOARD)
    {
      // bufsize should be (at least) 1
      if ( bufsize < 1 ) return;

      uint8_t const kbd_leds = buffer[0];

      if (kbd_leds & KEYBOARD_LED_CAPSLOCK)
      {
        // Capslock On: disable blink, turn led on
        blink_interval_ms = 0;
        board_led_write(true);
      }else
      {
        // Caplocks Off: back to normal blink
        board_led_write(false);
        blink_interval_ms = BLINK_MOUNTED;
      }
    }
  }
}

//--------------------------------------------------------------------+
// BLINKING TASK
//--------------------------------------------------------------------+
void led_blinking_task(void)
{
  static uint32_t start_ms = 0;
  static bool led_state = false;

  // blink is disabled
  if (!blink_interval_ms) return;

  // Blink every interval ms
  if ( board_millis() - start_ms < blink_interval_ms) return; // not enough time
  start_ms += blink_interval_ms;

  board_led_write(led_state);
  led_state = !led_state; // toggle between on and off
}
