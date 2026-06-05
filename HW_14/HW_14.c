#include <stdio.h>
#include "pico/stdlib.h"
#include "pico/time.h"

// ── Pin assignments ────────────────────────────────────────────────────────
#define SCK_PIN     2
#define DT_PIN      3

// ── Buffer size ────────────────────────────────────────────────────────────
#define MAX_SAMPLES 800


#define ALPHA 0.20f

// ── Static storage (keeps these off the stack) ─────────────────────────────
static int32_t  raw_buf[MAX_SAMPLES];
static float    filt_buf[MAX_SAMPLES];
static uint32_t time_buf[MAX_SAMPLES];



void hx711_init(void) {
    gpio_init(SCK_PIN);
    gpio_set_dir(SCK_PIN, GPIO_OUT);
    gpio_put(SCK_PIN, 0);   

    gpio_init(DT_PIN);
    gpio_set_dir(DT_PIN, GPIO_IN);
    
}

int32_t hx711_read(void) {
   
    while (gpio_get(DT_PIN) == 1) {
        tight_loop_contents();
    }

    uint32_t raw = 0;

    // Clock out 24 bits, MSB first.
    for (int i = 0; i < 24; i++) {
        gpio_put(SCK_PIN, 1);
        sleep_us(1);
        raw = (raw << 1) | (gpio_get(DT_PIN) ? 1u : 0u);
        gpio_put(SCK_PIN, 0);
        sleep_us(1);
    }


    gpio_put(SCK_PIN, 1);
    sleep_us(1);
    gpio_put(SCK_PIN, 0);
    sleep_us(1);

  
    if (raw & 0x800000) {
        raw |= 0xFF000000;
    }

    return (int32_t)raw;
}


int main(void) {
    stdio_init_all();
    hx711_init();

    
    while (!stdio_usb_connected()) {
        sleep_ms(10);
    }

    
    hx711_read();
    sleep_ms(20);

    while (true) {
        
        int n = 0;
        if (scanf("%d", &n) != 1 || n <= 0 || n > MAX_SAMPLES) {
            printf("ERR bad_n\n");
            continue;
        }
        printf("OK %d\n", n);

        
        float filtered = (float)hx711_read();

        
        for (int i = 0; i < n; i++) {
            int32_t raw = hx711_read();
            filtered = ALPHA * (float)raw + (1.0f - ALPHA) * filtered;
            raw_buf[i]  = raw;
            filt_buf[i] = filtered;
            time_buf[i] = to_ms_since_boot(get_absolute_time());
        }

        
        printf("DATA %d\n", n);
        for (int i = 0; i < n; i++) {
            printf("%ld %.4f %lu\n",
                   (long)raw_buf[i],
                   (double)filt_buf[i],
                   (unsigned long)time_buf[i]);
        }
        printf("END\n");
    }

    return 0;
}