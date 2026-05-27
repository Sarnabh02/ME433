import csv
import matplotlib.pyplot as plt
import numpy as np

def load_signal(csv_file):
	t = []
	y = []
	with open(csv_file) as f:
		reader = csv.reader(f)
		for row in reader:
			t.append(float(row[0]))
			y.append(float(row[1]))
	return np.array(t), np.array(y)


def sample_rate_from_time(t):
	# Sample rate from the provided hint: points / total sample time.
	n = len(t)
	total_time = t[-1] - t[0]
	if total_time <= 0:
		raise ValueError("Time data must increase.")
	return n / total_time


def compute_fft(t, y):
	fs = sample_rate_from_time(t)
	n = len(y)

	k = np.arange(n)
	total_time = n / fs
	freqs = k / total_time
	freqs = freqs[range(int(n / 2))]

	y_fft = np.fft.fft(y) / n
	y_fft = y_fft[range(int(n / 2))]
	magnitude = np.abs(y_fft)

	return freqs, magnitude, fs


def moving_average(y, window):
	filtered = []
	for i in range(len(y)):
		sum_window = 0.0
		for j in range(window):
			idx = i - j
			if idx >= 0:
				sum_window += y[idx]
		filtered.append(sum_window / window)
	return np.array(filtered)


def iir_filter(signal, a, b):
	filtered = []
	for i in range(len(signal)):
		if i == 0:
			new_average = b * signal[i]
		else:
			new_average = a * filtered[i - 1] + b * signal[i]
		filtered.append(new_average)
	return np.array(filtered)


def fir_weights_lowpass(sample_rate, cutoff_hz, num_taps, window_type):
	center = (num_taps - 1) / 2.0
	weights = []
	for n in range(num_taps):
		x = n - center
		if x == 0:
			value = 2.0 * cutoff_hz / sample_rate
		else:
			value = np.sin(2.0 * np.pi * cutoff_hz * x / sample_rate) / (np.pi * x)

		if window_type == "hamming":
			window = 0.54 - 0.46 * np.cos(2.0 * np.pi * n / (num_taps - 1))
		elif window_type == "hann":
			window = 0.5 - 0.5 * np.cos(2.0 * np.pi * n / (num_taps - 1))
		else:
			window = 1.0

		weights.append(value * window)

	weights = np.array(weights)
	return weights / np.sum(weights)


def fir_filter(signal, weights):
	filtered = []
	for i in range(len(signal)):
		value = 0.0
		for j in range(len(weights)):
			idx = i - j
			if idx >= 0:
				value += weights[j] * signal[idx]
		filtered.append(value)
	return np.array(filtered)


def main():
	files = ["sigA.csv", "sigB.csv", "sigC.csv", "sigD.csv"]
	best_windows = {
		"sigA": 20,
		"sigB": 10,
		"sigC": 5,
		"sigD": 8,
	}
	best_weights = {
		"sigA": (0.95, 0.05),
		"sigB": (0.90, 0.10),
		"sigC": (0.80, 0.20),
		"sigD": (0.85, 0.15),
	}
	fir_settings = {
		"sigA": (450.0, 61, "hamming"),
		"sigB": (150.0, 61, "hann"),
		"sigC": (120.0, 41, "hann"),
		"sigD": (25.0, 41, "hamming"),
	}

	for csv_file in files:
		t, y = load_signal(csv_file)
		freqs, magnitude, fs = compute_fft(t, y)
		name = csv_file.replace(".csv", "")

		fig, (ax1, ax2) = plt.subplots(2, 1)
		ax1.plot(t, y, "b")
		ax1.set_xlabel("Time")
		ax1.set_ylabel("Amplitude")
		ax1.set_title(f"{name}: Signal vs Time")

		ax2.loglog(freqs, magnitude, "b")
		ax2.set_xlabel("Freq (Hz)")
		ax2.set_ylabel("|Y(freq)|")
		ax2.set_title(f"{name}: Magnitude vs Frequency")
		print(f"{name} sample rate: {fs:.3f} Hz")

		plt.tight_layout()
		output_file = f"{name}_fft.png"
		plt.savefig(output_file, dpi=300, bbox_inches="tight")
		print(f"Saved plot to {output_file}")
		plt.show()

		x = best_windows[name]
		y_filtered = moving_average(y, x)
		freqs_filtered, magnitude_filtered, _ = compute_fft(t, y_filtered)

		fig, (ax1, ax2) = plt.subplots(2, 1)
		ax1.plot(t, y, "k", label="unfiltered")
		ax1.plot(t, y_filtered, "r", label="filtered")
		ax1.set_xlabel("Time")
		ax1.set_ylabel("Amplitude")
		ax1.set_title(f"{name}: Moving Average Filter, X = {x}")
		ax1.legend(loc="best")

		ax2.loglog(freqs, magnitude, "k", label="unfiltered")
		ax2.loglog(freqs_filtered, magnitude_filtered, "r", label="filtered")
		ax2.set_xlabel("Freq (Hz)")
		ax2.set_ylabel("|Y(freq)|")
		ax2.set_title(f"{name}: Unfiltered vs Filtered FFT")
		ax2.legend(loc="best")

		plt.tight_layout()
		output_file = f"{name}_moving_average.png"
		plt.savefig(output_file, dpi=300, bbox_inches="tight")
		print(f"Saved plot to {output_file}")
		plt.show()

		a, b = best_weights[name]
		y_iir = iir_filter(y, a, b)
		freqs_iir, magnitude_iir, _ = compute_fft(t, y_iir)

		fig, (ax1, ax2) = plt.subplots(2, 1)
		ax1.plot(t, y, "k", label="unfiltered")
		ax1.plot(t, y_iir, "r", label="filtered")
		ax1.set_xlabel("Time")
		ax1.set_ylabel("Amplitude")
		ax1.set_title(f"{name}: IIR Filter, A = {a}, B = {b}")
		ax1.legend(loc="best")

		ax2.loglog(freqs, magnitude, "k", label="unfiltered")
		ax2.loglog(freqs_iir, magnitude_iir, "r", label="filtered")
		ax2.set_xlabel("Freq (Hz)")
		ax2.set_ylabel("|Y(freq)|")
		ax2.set_title(f"{name}: Unfiltered vs IIR-Filtered FFT")
		ax2.legend(loc="best")

		plt.tight_layout()
		output_file = f"{name}_iir.png"
		plt.savefig(output_file, dpi=300, bbox_inches="tight")
		print(f"Saved plot to {output_file}")
		plt.show()

		cutoff_hz, num_taps, window_type = fir_settings[name]
		weights = fir_weights_lowpass(fs, cutoff_hz, num_taps, window_type)
		y_fir = fir_filter(y, weights)
		freqs_fir, magnitude_fir, _ = compute_fft(t, y_fir)

		fig, (ax1, ax2) = plt.subplots(2, 1)
		ax1.plot(t, y, "k", label="unfiltered")
		ax1.plot(t, y_fir, "r", label="filtered")
		ax1.set_xlabel("Time")
		ax1.set_ylabel("Amplitude")
		ax1.set_title(f"{name}: FIR low-pass, taps={num_taps}, window={window_type}, cutoff={cutoff_hz} Hz")
		ax1.legend(loc="best")

		ax2.loglog(freqs, magnitude, "k", label="unfiltered")
		ax2.loglog(freqs_fir, magnitude_fir, "r", label="filtered")
		ax2.set_xlabel("Freq (Hz)")
		ax2.set_ylabel("|Y(freq)|")
		ax2.set_title(f"{name}: Unfiltered vs FIR-Filtered FFT")
		ax2.legend(loc="best")

		plt.tight_layout()
		output_file = f"{name}_fir.png"
		plt.savefig(output_file, dpi=300, bbox_inches="tight")
		print(f"Saved plot to {output_file}")
		plt.show()


if __name__ == "__main__":
	main()