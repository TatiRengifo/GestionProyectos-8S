"""Physical signal processing for ADXL345 triaxial gravity removal, FFT spectrum, and DS18B20 thermal rate."""

from __future__ import annotations

from collections import deque
import cmath
import math
from typing import Any

# Broadband acceleration (g RMS) -> velocity (mm/s RMS) calibration consistent with contracts/schemas.md §3.1
# (0.16 g <-> 1.45 mm/s nominal; 0.50 g <-> 4.53 mm/s warning; 0.80 g <-> 7.25 mm/s critical)
G_RMS_TO_MMS_SCALE = 9.066


def _radix2_fft(x: list[complex]) -> list[complex]:
    """Iterative radix-2 Cooley-Tukey FFT (len(x) must be a power of 2)."""
    n = len(x)
    if n <= 1:
        return list(x)
    a = list(x)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]

    length = 2
    while length <= n:
        ang = -2.0 * math.pi / length
        wlen = complex(math.cos(ang), math.sin(ang))
        half = length >> 1
        for i in range(0, n, length):
            w = 1.0 + 0.0j
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * w
                a[i + k] = u + v
                a[i + k + half] = u - v
                w *= wlen
        length <<= 1
    return a


def compute_dominant_frequency_hz(
    dx: list[float],
    dy: list[float],
    dz: list[float],
    fs_hz: float | None,
    *,
    min_dynamic_rms_g: float = 0.004,
) -> float | None:
    """
    Estimate dominant mechanical vibration frequency (Hz) from gravity-removed 3-axis samples.
    Sums Hann-windowed power spectra across X, Y, Z so orientation never hides the dominant harmonic.
    """
    n = len(dx)
    if n < 16 or fs_hz is None or fs_hz <= 0.0:
        return None

    rms_3d = math.sqrt(
        sum(dx[i] * dx[i] + dy[i] * dy[i] + dz[i] * dz[i] for i in range(n)) / n
    )
    if rms_3d < min_dynamic_rms_g:
        return None

    # Apply Hann window to suppress spectral leakage
    hann = [
        0.5 * (1.0 - math.cos(2.0 * math.pi * i / (n - 1)))
        for i in range(n)
    ]
    wx = [dx[i] * hann[i] for i in range(n)]
    wy = [dy[i] * hann[i] for i in range(n)]
    wz = [dz[i] * hann[i] for i in range(n)]

    is_pow2 = (n & (n - 1)) == 0
    if is_pow2 or n > 256:
        # Zero-pad to at least 2*n next power of 2 for fine frequency bin resolution
        n_fft = 1
        target = n if is_pow2 else (n * 2)
        while n_fft < target:
            n_fft <<= 1
        fx = _radix2_fft([complex(v, 0.0) for v in wx] + [0j] * (n_fft - n))
        fy = _radix2_fft([complex(v, 0.0) for v in wy] + [0j] * (n_fft - n))
        fz = _radix2_fft([complex(v, 0.0) for v in wz] + [0j] * (n_fft - n))
        half_bins = n_fft // 2
        power = [
            (fx[k].real ** 2 + fx[k].imag ** 2)
            + (fy[k].real ** 2 + fy[k].imag ** 2)
            + (fz[k].real ** 2 + fz[k].imag ** 2)
            for k in range(half_bins + 1)
        ]
        bin_hz = fs_hz / float(n_fft)
    else:
        # Exact DFT for arbitrary block sizes (16..256)
        half_bins = n // 2
        power = [0.0] * (half_bins + 1)
        two_pi_over_n = -2.0 * math.pi / float(n)
        for k in range(1, half_bins + 1):
            sx = 0j
            sy = 0j
            sz = 0j
            step = two_pi_over_n * k
            for i in range(n):
                phasor = cmath.rect(1.0, step * i)
                sx += wx[i] * phasor
                sy += wy[i] * phasor
                sz += wz[i] * phasor
            power[k] = (abs(sx) ** 2) + (abs(sy) ** 2) + (abs(sz) ** 2)
        bin_hz = fs_hz / float(n)

    if half_bins < 2:
        return None

    # Ignore DC bin k=0
    peak_k = max(range(1, half_bins + 1), key=lambda k: power[k])
    if power[peak_k] <= 1e-12:
        return None

    # Parabolic interpolation around peak bin for sub-bin accuracy
    delta = 0.0
    if 1 < peak_k < half_bins:
        p_prev = math.sqrt(max(power[peak_k - 1], 0.0))
        p_curr = math.sqrt(max(power[peak_k], 0.0))
        p_next = math.sqrt(max(power[peak_k + 1], 0.0))
        denom = p_prev - 2.0 * p_curr + p_next
        if abs(denom) > 1e-12:
            delta = max(-0.5, min(0.5, 0.5 * (p_prev - p_next) / denom))

    freq_hz = (peak_k + delta) * bin_hz
    return round(max(0.1, freq_hz), 2)


class VibrationWindowProcessor:
    """
    Maintains a sliding triaxial window per motor, removes static 1g Earth gravity,
    and computes dynamic mechanical RMS, std dev (sigma), peak, crest factor, kurtosis, and FFT peak.
    """

    def __init__(self, maxlen: int = 128) -> None:
        self.maxlen = max(16, maxlen)
        # Stores tuples (x_g, y_g, z_g, t_sec_or_none)
        self._samples: deque[tuple[float, float, float, float | None]] = deque(
            maxlen=self.maxlen
        )
        self._last_dominant_freq_hz: float | None = None

    @property
    def sample_count(self) -> int:
        return len(self._samples)

    def push_sample(
        self,
        x_g: float,
        y_g: float,
        z_g: float,
        t_sec: float | None = None,
    ) -> dict[str, Any]:
        self._samples.append((float(x_g), float(y_g), float(z_g), t_sec))
        # Estimate fs_hz if timestamps in window are spaced rapidly and uniformly (>= 10 Hz)
        inferred_fs = self._infer_sampling_rate_hz(list(self._samples))
        return self._compute_metrics(
            list(self._samples),
            fs_hz=inferred_fs,
            update_freq_if_valid=True,
        )

    def push_block(
        self,
        points: list[tuple[float, float, float, float | None]],
        fs_hz: float | None = None,
    ) -> dict[str, Any]:
        if not points:
            return self.current_metrics()
        for pt in points:
            self._samples.append((float(pt[0]), float(pt[1]), float(pt[2]), pt[3]))

        effective_fs = fs_hz if (fs_hz is not None and fs_hz > 0) else self._infer_sampling_rate_hz(points)
        # Analyze the coherent timed block directly for sharp spectral resolution
        return self._compute_metrics(
            points,
            fs_hz=effective_fs,
            update_freq_if_valid=True,
        )

    @staticmethod
    def _infer_sampling_rate_hz(
        seq: list[tuple[float, float, float, float | None]]
    ) -> float | None:
        timed = [pt[3] for pt in seq if pt[3] is not None]
        if len(timed) < 16:
            return None
        diffs = [timed[i] - timed[i - 1] for i in range(1, len(timed)) if timed[i] > timed[i - 1]]
        if len(diffs) < 8:
            return None
        diffs_sorted = sorted(diffs)
        median_dt = diffs_sorted[len(diffs_sorted) // 2]
        if median_dt <= 0.0 or median_dt > 0.2:  # Only run FFT when fs >= 5 Hz
            return None
        return round(1.0 / median_dt, 2)

    def _compute_metrics(
        self,
        seq: list[tuple[float, float, float, float | None]],
        *,
        fs_hz: float | None = None,
        update_freq_if_valid: bool = False,
    ) -> dict[str, Any]:
        n = len(seq)
        if n == 0:
            return {
                "vib_x_g": None,
                "vib_y_g": None,
                "vib_z_g": None,
                "vib_dynamic_x_g": None,
                "vib_dynamic_y_g": None,
                "vib_dynamic_z_g": None,
                "gravity_x_g": None,
                "gravity_y_g": None,
                "gravity_z_g": None,
                "vibration_g": None,
                "vibration_std_g": None,
                "vibration_mms": None,
                "vibration_peak_g": None,
                "vibration_crest_factor": None,
                "vibration_kurtosis": None,
                "vibration_window_samples": 0,
                "vibration_dominant_freq_hz": None,
            }

        last_x, last_y, last_z, _ = seq[-1]
        mean_x = sum(p[0] for p in seq) / n
        mean_y = sum(p[1] for p in seq) / n
        mean_z = sum(p[2] for p in seq) / n

        # When only 1 sample exists in a fresh window, static gravity equals that sample -> dynamic is 0.0!
        if n == 1:
            return {
                "vib_x_g": round(last_x, 4),
                "vib_y_g": round(last_y, 4),
                "vib_z_g": round(last_z, 4),
                "vib_dynamic_x_g": 0.0,
                "vib_dynamic_y_g": 0.0,
                "vib_dynamic_z_g": 0.0,
                "gravity_x_g": round(mean_x, 4),
                "gravity_y_g": round(mean_y, 4),
                "gravity_z_g": round(mean_z, 4),
                "vibration_g": 0.0,
                "vibration_std_g": 0.0,
                "vibration_mms": 0.0,
                "vibration_peak_g": 0.0,
                "vibration_crest_factor": 1.414,
                "vibration_kurtosis": 3.0,
                "vibration_window_samples": 1,
                "vibration_dominant_freq_hz": self._last_dominant_freq_hz,
            }

        dx = [p[0] - mean_x for p in seq]
        dy = [p[1] - mean_y for p in seq]
        dz = [p[2] - mean_z for p in seq]

        sq_mags = [dx[i] * dx[i] + dy[i] * dy[i] + dz[i] * dz[i] for i in range(n)]
        mags = [math.sqrt(s) for s in sq_mags]

        sum_sq = sum(sq_mags)
        vib_rms_g = math.sqrt(sum_sq / n)
        vib_std_g = math.sqrt(sum_sq / (n - 1))
        vib_peak_g = max(mags)
        vib_mms = vib_rms_g * G_RMS_TO_MMS_SCALE
        crest_factor = (vib_peak_g / vib_rms_g) if vib_rms_g > 1e-4 else 1.414

        # Compute Pearson kurtosis along dominant dynamic axis (when N >= 4)
        kurtosis = 3.0
        if n >= 4:
            axis_vars = [
                (sum(v * v for v in axis_vals) / n, axis_vals)
                for axis_vals in (dx, dy, dz)
            ]
            max_var, dom_axis = max(axis_vars, key=lambda item: item[0])
            if max_var > 1e-7:
                m4 = sum((v ** 4) for v in dom_axis) / n
                kurtosis = max(1.0, min(25.0, m4 / (max_var * max_var)))

        dom_freq: float | None = None
        if fs_hz is not None and n >= 16:
            dom_freq = compute_dominant_frequency_hz(dx, dy, dz, fs_hz)
            if update_freq_if_valid:
                self._last_dominant_freq_hz = dom_freq
        elif self._last_dominant_freq_hz is not None and vib_rms_g >= 0.004:
            dom_freq = self._last_dominant_freq_hz
        elif vib_rms_g < 0.004:
            self._last_dominant_freq_hz = None
            dom_freq = None

        return {
            "vib_x_g": round(last_x, 4),
            "vib_y_g": round(last_y, 4),
            "vib_z_g": round(last_z, 4),
            "vib_dynamic_x_g": round(dx[-1], 4),
            "vib_dynamic_y_g": round(dy[-1], 4),
            "vib_dynamic_z_g": round(dz[-1], 4),
            "gravity_x_g": round(mean_x, 4),
            "gravity_y_g": round(mean_y, 4),
            "gravity_z_g": round(mean_z, 4),
            "vibration_g": round(vib_rms_g, 4),
            "vibration_std_g": round(vib_std_g, 4),
            "vibration_mms": round(vib_mms, 3),
            "vibration_peak_g": round(vib_peak_g, 4),
            "vibration_crest_factor": round(crest_factor, 3),
            "vibration_kurtosis": round(kurtosis, 3),
            "vibration_window_samples": n,
            "vibration_dominant_freq_hz": dom_freq,
        }

    def current_metrics(self) -> dict[str, Any]:
        return self._compute_metrics(list(self._samples))


class ThermalRateTracker:
    """Tracks DS18B20 temperature evolution and computes dT/dt (°C/min) + abnormal thermal rise flag."""

    def __init__(
        self,
        warning_rate_c_per_min: float = 4.0,
        min_net_delta_c: float = 1.5,
        lookback_seconds: float = 120.0,
    ) -> None:
        self.warning_rate_c_per_min = warning_rate_c_per_min
        self.min_net_delta_c = min_net_delta_c
        self.lookback_seconds = lookback_seconds
        self._history: deque[tuple[float, float]] = deque(maxlen=120)

    def push(self, epoch_s: float, temperature_c: float) -> dict[str, Any]:
        t_val = float(temperature_c)
        now_s = float(epoch_s)
        self._history.append((now_s, t_val))

        # Prune points older than 5 minutes while retaining lookback reference
        cutoff = now_s - max(300.0, self.lookback_seconds * 2.0)
        while len(self._history) > 2 and self._history[0][0] < cutoff:
            self._history.popleft()

        if len(self._history) < 2:
            return {
                "temperature_rate_c_per_min": 0.0,
                "temperature_delta_window_c": 0.0,
                "abnormal_temp_rise": False,
            }

        # Pick earliest sample within lookback_seconds (at least >= 0.5 s older than now)
        ref_epoch, ref_temp = self._history[0]
        target_cutoff = now_s - self.lookback_seconds
        for ts_i, temp_i in self._history:
            if ts_i >= target_cutoff and (now_s - ts_i) >= 0.5:
                ref_epoch, ref_temp = ts_i, temp_i
                break

        dt_sec = now_s - ref_epoch
        if dt_sec < 0.5:
            return {
                "temperature_rate_c_per_min": 0.0,
                "temperature_delta_window_c": 0.0,
                "abnormal_temp_rise": False,
            }

        delta_c = t_val - ref_temp
        rate_per_min = (delta_c / dt_sec) * 60.0
        abnormal = (
            rate_per_min >= self.warning_rate_c_per_min
            and delta_c >= self.min_net_delta_c
        )
        return {
            "temperature_rate_c_per_min": round(rate_per_min, 2),
            "temperature_delta_window_c": round(delta_c, 2),
            "abnormal_temp_rise": bool(abnormal),
        }
