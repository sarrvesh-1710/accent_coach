"""Keep a little of the guide's high-frequency detail in unvoiced sounds."""
import numpy as np
from scipy.signal import butter, sosfiltfilt


def preserve_consonants(guide, converted, rate):
    # Both tracks follow the guide's timing. Work on their common part.
    n = min(len(guide), len(converted))
    x = guide[:n]
    y = converted[:n]
    filt = butter(4, 2200, 'highpass', fs=rate, output='sos')
    x_high = sosfiltfilt(filt, x)
    y_high = sosfiltfilt(filt, y)
    half = rate // 64
    centers = np.arange(0, n, rate // 100)
    floor = np.max(x*x) * .0005
    mix = []
    for c in centers:
        sl = slice(max(c-half, 0), min(c+half, n))
        total = np.mean(x[sl] ** 2)
        high_fraction = np.mean(x_high[sl] ** 2) / (total + 1e-10)
        # Fricatives and releases have proportionally more high-band energy.
        strength = np.clip((high_fraction - .15) / .45, 0, 1)
        mix.append(.8 * strength if total > floor else 0)
    weight = np.interp(np.arange(n), centers, mix)
    level = np.percentile(np.abs(y), 96) / max(np.percentile(np.abs(x), 96), 1e-6)
    result = converted.copy()
    result[:n] += weight * (level * x_high - y_high)
    return result / max(1., np.max(np.abs(result)) / .98)
