"""Quality metrics for compressed-vs-original audio."""

from __future__ import annotations

import numpy as np


# Band edges used by ``compute_frequency_error`` to summarise energy by region.
DEFAULT_FREQUENCY_BANDS = (
    ("low", 20.0, 250.0),
    ("low_mid", 250.0, 1000.0),
    ("mid", 1000.0, 4000.0),
    ("high_mid", 4000.0, 8000.0),
    ("high", 8000.0, 20000.0),
)


class MetricsAnalyzer:
    """Standalone metric calculations for compression quality assessment."""

    @staticmethod
    def compute_snr(original: np.ndarray, reconstructed: np.ndarray) -> float:
        """Signal-to-noise ratio in dB.

        Returns ``np.inf`` when the two signals are bit-identical.
        """
        original, reconstructed = _align_lengths(original, reconstructed)

        signal_power = float(np.mean(original.astype(np.float64) ** 2))
        noise = original.astype(np.float64) - reconstructed.astype(np.float64)
        noise_power = float(np.mean(noise ** 2))

        if noise_power == 0.0:
            return float("inf")
        if signal_power == 0.0:
            return float("-inf")
        return 10.0 * float(np.log10(signal_power / noise_power))

    @staticmethod
    def compute_frequency_error(
        original: np.ndarray,
        reconstructed: np.ndarray,
        sample_rate: int,
    ) -> dict:
        """Spectral error summary between two signals.

        Returns
        -------
        dict
            ``error_spectrum``       — magnitude of FFT(original - reconstructed)
            ``error_energy_by_band`` — dict[str, float] band-wise summed energy
            ``max_error_frequency``  — frequency (Hz) of the loudest error bin
            ``rmse``                 — root-mean-square error in the time domain
        """
        if sample_rate <= 0:
            raise ValueError(f"sample_rate must be positive, got {sample_rate}")

        original, reconstructed = _align_lengths(original, reconstructed)

        diff = original.astype(np.float64) - reconstructed.astype(np.float64)
        rmse = float(np.sqrt(np.mean(diff ** 2)))

        spectrum = np.fft.rfft(diff)
        error_spectrum = np.abs(spectrum)
        freqs = np.fft.rfftfreq(len(diff), d=1.0 / sample_rate)

        if error_spectrum.size > 0:
            peak_idx = int(np.argmax(error_spectrum))
            max_error_frequency = float(freqs[peak_idx])
        else:
            max_error_frequency = 0.0

        energy_by_band: dict[str, float] = {}
        power = error_spectrum ** 2
        for name, lo, hi in DEFAULT_FREQUENCY_BANDS:
            mask = (freqs >= lo) & (freqs < hi)
            energy_by_band[name] = float(np.sum(power[mask]))

        return {
            "error_spectrum": error_spectrum,
            "error_energy_by_band": energy_by_band,
            "max_error_frequency": max_error_frequency,
            "rmse": rmse,
        }

    @staticmethod
    def compute_spectrogram_distance(
        original: np.ndarray,
        reconstructed: np.ndarray,
        sample_rate: int,
        n_fft: int = 2048,
        hop_length: int = 512,
    ) -> float:
        """L2 distance between log-magnitude STFT spectrograms.

        Falls back to a numpy STFT if librosa is unavailable.
        """
        original, reconstructed = _align_lengths(original, reconstructed)

        try:
            import librosa

            S_orig = np.abs(librosa.stft(original.astype(np.float32),
                                          n_fft=n_fft, hop_length=hop_length))
            S_rec = np.abs(librosa.stft(reconstructed.astype(np.float32),
                                         n_fft=n_fft, hop_length=hop_length))
        except ImportError:
            S_orig = _numpy_stft(original, n_fft, hop_length)
            S_rec = _numpy_stft(reconstructed, n_fft, hop_length)

        # Log-magnitude (with small floor) to compare perceptually.
        log_orig = np.log10(S_orig + 1e-10)
        log_rec = np.log10(S_rec + 1e-10)
        return float(np.linalg.norm(log_orig - log_rec))


# --------------------------------------------------------------------- helpers


def _align_lengths(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Truncate the longer signal so both arrays match in length."""
    if a.ndim != 1 or b.ndim != 1:
        raise ValueError("Inputs must be 1-D arrays (mono).")
    n = min(len(a), len(b))
    return a[:n], b[:n]


def _numpy_stft(x: np.ndarray, n_fft: int, hop_length: int) -> np.ndarray:
    """Tiny STFT used when librosa is not installed."""
    window = np.hanning(n_fft)
    n_frames = 1 + max(0, (len(x) - n_fft) // hop_length)
    if n_frames == 0:
        # Single zero-padded frame.
        frame = np.zeros(n_fft)
        frame[: len(x)] = x
        return np.abs(np.fft.rfft(frame * window))[:, None]

    out = np.empty((n_fft // 2 + 1, n_frames), dtype=np.float64)
    for i in range(n_frames):
        start = i * hop_length
        frame = x[start : start + n_fft] * window
        out[:, i] = np.abs(np.fft.rfft(frame))
    return out
