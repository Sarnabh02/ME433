#include <stdio.h>
#include <stdlib.h>
#include "pico/stdlib.h"
#include "hardware/i2c.h"
#include "ssd1306.h"

#define OLED_SDA     12
#define OLED_SCL     13

#define IMU_SDA      2
#define IMU_SCL      3

#define CX  64
#define CY  16

#define IMU_ADDR     0x68
#define WHO_AM_I     0x75
#define PWR_MGMT_1   0x6B
#define ACCEL_CONFIG 0x1C
#define GYRO_CONFIG  0x1B
#define ACCEL_XOUT_H 0x3B

static void imu_write(uint8_t reg, uint8_t val) {
    uint8_t buf[2] = {reg, val};
    i2c_write_blocking(i2c1, IMU_ADDR, buf, 2, false);
}

static void imu_read(int16_t *ax, int16_t *ay, int16_t *az,
                     int16_t *temp,
                     int16_t *gx, int16_t *gy, int16_t *gz) {
    uint8_t buf[14];
    uint8_t reg = ACCEL_XOUT_H;
    i2c_write_blocking(i2c1, IMU_ADDR, &reg, 1, true);
    i2c_read_blocking(i2c1, IMU_ADDR, buf, 14, false);
    *ax   = (int16_t)((buf[0]  << 8) | buf[1]);
    *ay   = (int16_t)((buf[2]  << 8) | buf[3]);
    *az   = (int16_t)((buf[4]  << 8) | buf[5]);
    *temp = (int16_t)((buf[6]  << 8) | buf[7]);
    *gx   = (int16_t)((buf[8]  << 8) | buf[9]);
    *gy   = (int16_t)((buf[10] << 8) | buf[11]);
    *gz   = (int16_t)((buf[12] << 8) | buf[13]);
}

static void draw_line(int x0, int y0, int x1, int y1) {
    int dx = abs(x1 - x0), sx = x0 < x1 ? 1 : -1;
    int dy = -abs(y1 - y0), sy = y0 < y1 ? 1 : -1;
    int err = dx + dy;
    while (1) {
        ssd1306_drawPixel(x0, y0, 1);
        if (x0 == x1 && y0 == y1) break;
        int e2 = 2 * err;
        if (e2 >= dy) { err += dy; x0 += sx; }
        if (e2 <= dx) { err += dx; y0 += sy; }
    }
}

int main() {
    stdio_init_all();
    sleep_ms(2000);

    i2c_init(i2c0, 1700 * 1000);
    gpio_set_function(OLED_SDA, GPIO_FUNC_I2C);
    gpio_set_function(OLED_SCL, GPIO_FUNC_I2C);
    gpio_pull_up(OLED_SDA);
    gpio_pull_up(OLED_SCL);

    i2c_init(i2c1, 400 * 1000);
    gpio_set_function(IMU_SDA, GPIO_FUNC_I2C);
    gpio_set_function(IMU_SCL, GPIO_FUNC_I2C);
    gpio_pull_up(IMU_SDA);
    gpio_pull_up(IMU_SCL);

    sleep_ms(100);
    imu_write(PWR_MGMT_1,   0x00);
    imu_write(ACCEL_CONFIG, 0x00);  // +-2g
    imu_write(GYRO_CONFIG,  0x18);  // +-2000 dps

    uint8_t reg = WHO_AM_I, who = 0;
    i2c_write_blocking(i2c1, IMU_ADDR, &reg, 1, true);
    i2c_read_blocking(i2c1, IMU_ADDR, &who, 1, false);

    ssd1306_setup();

    while (true) {
        int16_t ax, ay, az, temp, gx, gy, gz;
        imu_read(&ax, &ay, &az, &temp, &gx, &gy, &gz);

        printf("ax=%6.2f ay=%6.2f az=%6.2f  gx=%6.2f gy=%6.2f gz=%6.2f  T=%6.2f\n",
               ax*0.000061, ay*0.000061, az*0.000061, gx*0.07, gy*0.07, gz*0.07, temp/340.0 + 36.53);

        int dx = (int)ax * 60 / 16384;
        int dy = -(int)ay * 14 / 16384;

        ssd1306_clear();
        draw_line(CX, CY, CX + dx, CY + dy);
        ssd1306_update();
    }
}
