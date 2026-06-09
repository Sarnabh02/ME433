#include <stdio.h>
#include <math.h>
#include "pico/stdlib.h"
#include "hardware/spi.h"

// ── Pin definitions ──────────────────────────────────────────────
#define SPI_PORT        spi0
#define PIN_MISO        16
#define PIN_SCK         18
#define PIN_MOSI        19

#define PIN_CS_RAM      17  
#define PIN_CS_DAC      20   


#define RAM_WRITE       0x02
#define RAM_READ        0x03
#define RAM_WRSR        0x01  
#define RAM_SEQ_MODE    0x40  


#define DAC_CFG_A       0x3000

#define NUM_SAMPLES     1000
#define V_REF           3.3f


static inline void cs_select(uint pin) {
    asm volatile("nop \n nop \n nop");
    gpio_put(pin, 0);
    asm volatile("nop \n nop \n nop");
}

static inline void cs_deselect(uint pin) {
    asm volatile("nop \n nop \n nop");
    gpio_put(pin, 1);
    asm volatile("nop \n nop \n nop");
}

// ── 23K256 init: set sequential mode ────────────────────────────
void spi_ram_init(void) {
    uint8_t cmd[2] = {RAM_WRSR, RAM_SEQ_MODE};
    cs_select(PIN_CS_RAM);
    spi_write_blocking(SPI_PORT, cmd, 2);
    cs_deselect(PIN_CS_RAM);
}


void ram_write_byte(uint16_t addr, uint8_t data) {
    uint8_t buf[4] = {
        RAM_WRITE,
        (addr >> 8) & 0xFF,
        addr & 0xFF,
        data
    };
    cs_select(PIN_CS_RAM);
    spi_write_blocking(SPI_PORT, buf, 4);
    cs_deselect(PIN_CS_RAM);
}



void ram_write_u16(uint16_t addr, uint16_t value) {
    uint8_t buf[4] = {
        RAM_WRITE,
        (addr >> 8) & 0xFF,
        addr & 0xFF,
        (value >> 8) & 0xFF   // MSB first
    };
    cs_select(PIN_CS_RAM);
    spi_write_blocking(SPI_PORT, buf, 4);

    uint8_t lsb = value & 0xFF;
    spi_write_blocking(SPI_PORT, &lsb, 1);
    cs_deselect(PIN_CS_RAM);
}


uint16_t ram_read_u16(uint16_t addr) {
    uint8_t cmd[3] = {
        RAM_READ,
        (addr >> 8) & 0xFF,
        addr & 0xFF
    };
    uint8_t rx[2] = {0, 0};

    cs_select(PIN_CS_RAM);
    spi_write_blocking(SPI_PORT, cmd, 3);
    spi_read_blocking(SPI_PORT, 0x00, rx, 2);
    cs_deselect(PIN_CS_RAM);

    return ((uint16_t)rx[0] << 8) | rx[1];
}


// value: 0–1023
void dac_write(uint16_t value) {
    value &= 0x03FF;
    uint16_t word = DAC_CFG_A | (value << 2);

  
    uint8_t buf[2] = {
        (word >> 8) & 0xFF,
        word & 0xFF
    };

    cs_select(PIN_CS_DAC);
    spi_write_blocking(SPI_PORT, buf, 2);
    cs_deselect(PIN_CS_DAC);
}


int main(void) {
    stdio_init_all();

    // SPI at 1 MHz
    spi_init(SPI_PORT, 1000 * 1000);
    gpio_set_function(PIN_MISO, GPIO_FUNC_SPI);
    gpio_set_function(PIN_SCK,  GPIO_FUNC_SPI);
    gpio_set_function(PIN_MOSI, GPIO_FUNC_SPI);


    gpio_init(PIN_CS_RAM); gpio_set_dir(PIN_CS_RAM, GPIO_OUT); gpio_put(PIN_CS_RAM, 1);
    gpio_init(PIN_CS_DAC); gpio_set_dir(PIN_CS_DAC, GPIO_OUT); gpio_put(PIN_CS_DAC, 1);

    // Init RAM chip
    spi_ram_init();

    for (int i = 0; i < NUM_SAMPLES; i++) {
        float angle = 2.0f * M_PI * i / NUM_SAMPLES;
        // Sine from -1 to 1, shift to 0 to 3.3V
        float voltage = (sinf(angle) + 1.0f) * (V_REF / 2.0f);
        // Scale to 10-bit DAC value (0–1023)
        uint16_t dac_val = (uint16_t)(voltage / V_REF * 1023.0f);

  
        uint16_t word = DAC_CFG_A | ((dac_val & 0x03FF) << 2);


        ram_write_u16((uint16_t)(i * 2), word);
    }

    while (true) {
        for (int i = 0; i < NUM_SAMPLES; i++) {
            uint16_t word = ram_read_u16((uint16_t)(i * 2));

            // Send directly to DAC (word already has config bits baked in)
            uint8_t buf[2] = {
                (word >> 8) & 0xFF,
                word & 0xFF
            };
            cs_select(PIN_CS_DAC);
            spi_write_blocking(SPI_PORT, buf, 2);
            cs_deselect(PIN_CS_DAC);

            sleep_ms(1);
        }
    }

    return 0;
}