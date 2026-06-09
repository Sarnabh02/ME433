"""
HW16 hw16_plot.py
Sends 'a', collects 400 samples, plots desired vs actual current.
One plot, raw counts, markers on each sample point.
"""

import serial
import time
import numpy as np
import matplotlib.pyplot as plt

PORT  = '/dev/cu.usbmodem2102'
BAUD  = 115200
KP = -0.035
KI =0.00005 

print(f"Opening {PORT}...")
with serial.Serial(PORT, BAUD, timeout=15) as ser:
    time.sleep(0.5)
    ser.reset_input_buffer()

    # Flush idle prints for 1.5 seconds
    deadline = time.time() + 1.5
    while time.time() < deadline:
        ser.readline()

    # Send trigger
    ser.write(b'a')
    print("Sent 'a' — waiting for data...")

    # Wait for DATA header
    while True:
        line = ser.readline().decode(errors='replace').strip()
        if line.startswith('DATA'):
            n = int(line.split()[1])
            print(f"Collecting {n} samples...")
            break

    # Read lines until DONE
    lines = []
    while True:
        line = ser.readline().decode(errors='replace').strip()
        if line == 'DONE':
            break
        if line.startswith('D '):
            lines.append(line)

print(f"Received {len(lines)} lines.")

# Parse — raw INA219 counts
indices, desired, actual = [], [], []
for line in lines:
    p = line.split()
    if len(p) < 4:
        continue
    indices.append(int(p[1]))
    desired.append(int(p[2]))   # raw counts
    actual.append( int(p[3]))   # raw counts

indices = np.array(indices)
desired = np.array(desired)
actual  = np.array(actual)

# Single plot — desired and actual, markers on every point
fig, ax = plt.subplots(figsize=(10, 6))
fig.suptitle(f"HW16 Current Control   KP={KP}   KI={KI}", fontsize=13, fontweight='bold')

ax.plot(indices, desired, label='desired', color='steelblue',
        linewidth=1.2, marker='.', markersize=3)
ax.plot(indices, actual,  label='actual',  color='tomato',
        linewidth=1.0, marker='.', markersize=3, alpha=0.85)

ax.set_xlabel('sample')
ax.set_ylabel('value')
ax.legend()
ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig('hw16_current_control.png', dpi=150)
print("Saved hw16_current_control.png")
plt.show()