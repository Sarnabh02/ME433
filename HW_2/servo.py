from machine import Pin, PWM
from utime import sleep_ms

# C original: 150 MHz / clkdiv=50 = 3 MHz tick
# wrap=59999 → 60000 counts × (1/3 MHz) = 20 ms = 50 Hz
# PULSE_MIN=900 counts → 300 µs, PULSE_MAX=7200 counts → 2400 µs
SERVO_PIN = 15
PULSE_MIN_NS = 300_000   # 300 µs → 0°
PULSE_MAX_NS = 2_400_000 # 2400 µs → 180°

servo = PWM(Pin(SERVO_PIN))
servo.freq(50)  # 50 Hz, 20 ms period

def servo_set_angle(angle):
    pulse_ns = PULSE_MIN_NS + (angle * (PULSE_MAX_NS - PULSE_MIN_NS)) // 180
    servo.duty_ns(pulse_ns)

while True:
    for angle in range(10, 171):
        servo_set_angle(angle)
        sleep_ms(20)
    for angle in range(170, 9, -1):
        servo_set_angle(angle)
        sleep_ms(20)
