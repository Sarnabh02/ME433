#include <stdio.h>
#include "pico/stdlib.h"
#include "hardware/uart.h"

#define STM32_UART      uart0
#define STM32_UART_TX   0
#define STM32_UART_RX   1
#define STM32_BAUD      115200

int main() {
    
    stdio_usb_init();

    
    uart_init(STM32_UART, STM32_BAUD);
    gpio_set_function(STM32_UART_TX, GPIO_FUNC_UART);
    gpio_set_function(STM32_UART_RX, GPIO_FUNC_UART);

    while (true) {
        
        int c = getchar_timeout_us(0);
        if (c != PICO_ERROR_TIMEOUT) {
            uart_putc(STM32_UART, (char)c);
        }

        
        if (uart_is_readable(STM32_UART)) {
            putchar(uart_getc(STM32_UART));
        }
    }
}
