#include <stdio.h>
#include "pico/stdlib.h"
#include "hardware/i2c.h"
#include "ssd1306.h"
#include "font.h"

#define I2C_PORT i2c0
#define I2C_SDA  12
#define I2C_SCL  13
#define LED_PIN  16

// Draw a single ASCII character at pixel position (x, y)
void drawLetter(int x, int y, char ch) {
    for (int col = 0; col < 5; col++) {
        char column_data = ASCII[ch - 0x20][col];
        for (int row = 0; row < 8; row++) {
            int bit = (column_data >> row) & 1;
            ssd1306_drawPixel(x + col, y + row, bit);
        }
    }
}

void drawMessage(int x, int y, const char* message) {
    int k = 0;
    while (*message) {
        drawLetter(x + k * 5, y, *message);
        k++;
        message++;
    }
}

int main() {
    stdio_init_all();

    // LED heartbeat setup
    i2c_init(I2C_PORT, 1700 * 1000);
    gpio_init(LED_PIN);
    gpio_set_dir(LED_PIN, GPIO_OUT);

    
    gpio_set_function(I2C_SDA, GPIO_FUNC_I2C);
    gpio_set_function(I2C_SCL, GPIO_FUNC_I2C);
    gpio_pull_up(I2C_SDA);
    gpio_pull_up(I2C_SCL);

    ssd1306_setup();
    ssd1306_clear();
    ssd1306_update();

    int led_state = 0;
    while (true) {
        led_state = !led_state;
        gpio_put(LED_PIN, led_state);
        absolute_time_t t1, t2;
        t1 = get_absolute_time();
        ssd1306_clear();
        char message[50];
        sprintf(message, "Hello 1234567890123456789");
        drawMessage(0, 0, message);
        sprintf(message, "Row 2 1234567890123456789");
        drawMessage(0, 8, message);
        sprintf(message, "Row 3 1234567890123456789");
        drawMessage(0, 16, message);
        sprintf(message, "Row 4 1234567890123456789");
        drawMessage(0, 24, message);
        ssd1306_update();
        t2 = get_absolute_time();
        uint64_t ta;
        ta = to_us_since_boot(t2) - to_us_since_boot(t1);
        char speed[30];
        sprintf(speed, "FPS = %6.3f  ", 1.0 / (ta / 1000000.0));
        drawMessage(0, 24, speed);
        ssd1306_update();
        sleep_ms(1000);
    }
}
