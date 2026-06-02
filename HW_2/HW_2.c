#include "pico/stdlib.h"
#include "hardware/pwm.h"

// 150 MHz / clkdiv=50 = 3 MHz tick (0.333 us/count)
// wrap=59999 → 60000 counts × 0.333 us = 20 ms = 50 Hz
#define SERVO_PIN  15
#define PULSE_MIN  900    // 1.5% duty = 0°
#define PULSE_MAX  7200   // 12.0% duty = 180°

void servo_set_angle(uint slice, uint channel, int angle) {
    uint16_t pulse = PULSE_MIN + (angle * (PULSE_MAX - PULSE_MIN)) / 180;
    pwm_set_chan_level(slice, channel, pulse);
}

int main() {
    gpio_set_function(SERVO_PIN, GPIO_FUNC_PWM);
    uint slice   = pwm_gpio_to_slice_num(SERVO_PIN);
    uint channel = pwm_gpio_to_channel(SERVO_PIN);

    pwm_set_clkdiv(slice, 50.0f);
    pwm_set_wrap(slice, 59999);
    pwm_set_enabled(slice, true);

    while (true) {
        for (int angle = 10; angle <= 170; angle++) {
            servo_set_angle(slice, channel, angle);
            sleep_ms(20);
        }
        for (int angle = 170; angle >= 10; angle--) {
            servo_set_angle(slice, channel, angle);
            sleep_ms(20);
        }
    }
}
