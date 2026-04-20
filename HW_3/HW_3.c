#include <stdio.h>
#include "pico/stdlib.h"
#include "pico/time.h"
#include "hardware/i2c.h"

#define I2C_PORT      i2c1
#define I2C_SDA       14
#define I2C_SCL       15
#define HEARTBEAT_PIN 16
#define MCP_ADDR      0x20

// MCP23008 register addresses
#define MCP_IODIR   0x00  // direction: 1=input, 0=output
#define MCP_GPPU    0x06  // pull-ups:  1=enabled
#define MCP_GPIO    0x09  // read current pin states
#define MCP_OLAT    0x0A  // write output latches

void mcp_write(uint8_t reg, uint8_t val) {
    uint8_t buf[2] = {reg, val};
    i2c_write_blocking(I2C_PORT, MCP_ADDR, buf, 2, false);
}

uint8_t mcp_read(uint8_t reg) {
    uint8_t val;
    i2c_write_blocking(I2C_PORT, MCP_ADDR, &reg, 1, true);
    i2c_read_blocking(I2C_PORT, MCP_ADDR, &val, 1, false);
    return val;
}

// Timer interrupt callback — fires every 10 ms
// Return true to keep the timer repeating
bool button_timer_callback(struct repeating_timer *t) {
    uint8_t gpio_val = mcp_read(MCP_GPIO);
    // GP0 pulled high; button press pulls it LOW
    if (gpio_val & 0x01) {
        mcp_write(MCP_OLAT, 0b00000000);  // released → GP7 off
    } else {
        mcp_write(MCP_OLAT, 0b10000000);  // pressed  → GP7 on
    }
    return true;
}

int main() {
    stdio_init_all();

    // Heartbeat LED
    gpio_init(HEARTBEAT_PIN);
    gpio_set_dir(HEARTBEAT_PIN, GPIO_OUT);

    // I2C setup
    i2c_init(I2C_PORT, 100 * 1000);
    gpio_set_function(I2C_SDA, GPIO_FUNC_I2C);
    gpio_set_function(I2C_SCL, GPIO_FUNC_I2C);
    gpio_pull_up(I2C_SDA);
    gpio_pull_up(I2C_SCL);

    // MCP23008 init:
    //   IODIR — GP7 output (bit7=0), GP0–GP6 input (bits 0–6 = 1)
    //   GPPU  — enable internal pull-up on GP0 (bit0=1)
    //   OLAT  — GP7 starts off
    mcp_write(MCP_IODIR, 0b01111111);
    mcp_write(MCP_GPPU,  0b00000001);
    mcp_write(MCP_OLAT,  0b00000000);

    // Start repeating timer: fires button_timer_callback every 10 ms
    struct repeating_timer timer;
    add_repeating_timer_ms(10, button_timer_callback, NULL, &timer);

    while (1) {
        // Heartbeat — main loop is now free; timer handles the button
        gpio_put(HEARTBEAT_PIN, 1); sleep_ms(200);
        gpio_put(HEARTBEAT_PIN, 0); sleep_ms(200);
    }
}
