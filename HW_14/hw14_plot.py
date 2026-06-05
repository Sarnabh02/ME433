import serial
import numpy as np
import matplotlib.pyplot as plt

# ── Configuration ─────────────────────────────────────────────────────────
PORT     = '/dev/cu.usbmodem101'   # Windows: 'COM3', Mac: '/dev/cu.usbmodem...'
BAUD     = 115200
N        = 400              # samples to collect (400 @ 80 Hz = ~5 seconds)
TIMEOUT  = 30               # seconds to wait for all data
ZOOM_S   = 5.0              # show a 5 second window

# ── Collect data from Pico ─────────────────────────────────────────────────
print(f"Opening {PORT} at {BAUD} baud...")
with serial.Serial(PORT, BAUD, timeout=TIMEOUT) as ser:
    ser.reset_input_buffer()

    # Send sample count to Pico
    ser.write(f"{N}\n".encode())
    print(f"Sent N={N}, waiting for OK...")

    # Wait for OK acknowledgement
    while True:
        line = ser.readline().decode(errors='replace').strip()
        if line.startswith("OK"):
            print(f"Pico confirmed: {line}")
            break
        if line.startswith("ERR"):
            raise RuntimeError(f"Pico returned error: {line}")

    # Read DATA header
    while True:
        line = ser.readline().decode(errors='replace').strip()
        if line.startswith("DATA"):
            expected = int(line.split()[1])
            print(f"Receiving {expected} samples...")
            break

    # Read data lines until END
    lines = []
    while True:
        line = ser.readline().decode(errors='replace').strip()
        if line == "END":
            break
        if line:
            lines.append(line)

print(f"Received {len(lines)} lines.")

# ── Parse ──────────────────────────────────────────────────────────────────
raw_vals  = []
filt_vals = []
times_ms  = []

for line in lines:
    parts = line.split()
    if len(parts) < 3:
        continue
    raw_vals.append(int(parts[0]))
    filt_vals.append(float(parts[1]))
    times_ms.append(int(parts[2]))

raw_vals  = np.array(raw_vals,  dtype=float)
filt_vals = np.array(filt_vals, dtype=float)
times_ms  = np.array(times_ms, dtype=float) - times_ms[0]
times_s   = times_ms / 1000.0

# ── Sample rate + FFT ──────────────────────────────────────────────────────
if len(times_s) < 2:
    raise RuntimeError("Not enough samples for FFT")

fs = 1.0 / np.mean(np.diff(times_s))
nyq = fs / 2.0
print(f"Measured sample rate: {fs:.1f} Hz  (Nyquist: {nyq:.1f} Hz)")

raw_ac = raw_vals - np.mean(raw_vals)
filt_ac = filt_vals - np.mean(filt_vals)

freqs = np.fft.rfftfreq(len(raw_ac), d=1.0 / fs)
fft_raw = np.abs(np.fft.rfft(raw_ac))
fft_filt = np.abs(np.fft.rfft(filt_ac))

# avoid log(0) in spectrum plot
fft_raw[fft_raw <= 1e-12] = 1e-12
fft_filt[fft_filt <= 1e-12] = 1e-12

# ── Plot (HW9 style: time + FFT subplots) ─────────────────────────────────
fig, axes = plt.subplots(2, 1, figsize=(10, 7))

axes[0].plot(times_s, raw_vals, 'k-', linewidth=1.0, label='Raw')
axes[0].plot(times_s, filt_vals, 'r-', linewidth=1.3, label='Filtered (IIR)')
axes[0].set_xlabel('Time (s)')
axes[0].set_ylabel('ADC counts')
axes[0].set_xlim(0, ZOOM_S)
axes[0].set_title(f'HW14 Force Sensor: Raw vs IIR Filtered (0-{ZOOM_S:g} s)')
axes[0].grid(True, alpha=0.25)
axes[0].legend()

# skip DC bin for log-x plot
axes[1].loglog(freqs[1:], fft_raw[1:], 'k-', linewidth=1.0, label='Raw FFT')
axes[1].loglog(freqs[1:], fft_filt[1:], 'r-', linewidth=1.3, label='Filtered (IIR) FFT')
axes[1].set_xlabel('Freq (Hz)')
axes[1].set_ylabel('|FFT(val)|')
axes[1].set_xlim(max(freqs[1], 0.1), nyq)
axes[1].set_title('Frequency Domain')
axes[1].grid(True, which='both', alpha=0.25)
axes[1].legend()

plt.tight_layout()
plt.savefig('force_sensor_data.png', dpi=150)
print("Saved force_sensor_data.png")
plt.show()