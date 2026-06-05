#include <stdio.h>
#include <math.h>
#include "pico/stdlib.h"
#include "hardware/spi.h"

#define SPI_PORT  spi0
#define PIN_MISO  16
#define PIN_CS    17
#define PIN_SCK   18
#define PIN_MOSI  19

#define DAC_CH_A  0x3000
#define DAC_CH_B  0xB000

// Dropped to 1 kHz. A 1ms period is plenty fast for a 2Hz signal
#define UPDATE_HZ        1000
#define UPDATE_PERIOD_US (1000000 / UPDATE_HZ)  


#define SINE_SAMPLES     (UPDATE_HZ / 2)     
#define TRI_SAMPLES      (UPDATE_HZ / 1)     

static inline void cs_select(void) {
    asm volatile("nop \n nop \n nop");
    gpio_put(PIN_CS, 0);
    asm volatile("nop \n nop \n nop");
}

static inline void cs_deselect(void) {
    asm volatile("nop \n nop \n nop");
    gpio_put(PIN_CS, 1);
    asm volatile("nop \n nop \n nop");
}

void dac_write(uint16_t channel_prefix, uint16_t value) {
    uint16_t cmd = channel_prefix | ((value & 0x3FF) << 2);
    uint8_t bytes[2] = { cmd >> 8, cmd & 0xFF };

    cs_select();
    spi_write_blocking(SPI_PORT, bytes, 2);
    cs_deselect();
}

uint16_t sine_sample(uint32_t sample) {
    double phase = 2.0 * M_PI * (sample % SINE_SAMPLES) / SINE_SAMPLES;
    return (uint16_t)((sin(phase) + 1.0) * 511.5);
}

uint16_t triangle_sample(uint32_t sample) {
    int pos  = sample % TRI_SAMPLES;
    int half = TRI_SAMPLES / 2;

    if (pos < half) {
        return (uint16_t)(pos * 1023 / (half - 1));         
    } else {
        return (uint16_t)((TRI_SAMPLES - 1 - pos) * 1023 / (half - 1));  
    }
}

int main(void) {
    stdio_init_all();

    spi_init(SPI_PORT, 1000 * 1000);
    gpio_set_function(PIN_MISO, GPIO_FUNC_SPI);
    gpio_set_function(PIN_SCK,  GPIO_FUNC_SPI);
    gpio_set_function(PIN_MOSI, GPIO_FUNC_SPI);

    gpio_init(PIN_CS);
    gpio_set_dir(PIN_CS, GPIO_OUT);
    gpio_put(PIN_CS, 1);

    uint64_t next_tick = time_us_64() + UPDATE_PERIOD_US;
    uint32_t sample = 0;

    while (true) {
        dac_write(DAC_CH_A, sine_sample(sample));      
        dac_write(DAC_CH_B, triangle_sample(sample));  

        sample++;

        while (time_us_64() < next_tick) { tight_loop_contents(); }
        next_tick += UPDATE_PERIOD_US;
    }
}