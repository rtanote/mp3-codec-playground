"""Matplotlib helpers for inspecting compression results."""

from __future__ import annotations

from typing import Tuple

import numpy as np


class Visualizer:
    """Plot waveforms, spectra and spectrograms for original/reconstructed pairs.

    Parameters
    ----------
    sample_rate : int
        Sampling rate used to label axes (Hz).
    """

    def __init__(self, sample_rate: int = 44100):
        if sample_rate <= 0:
            raise ValueError(f"sample_rate must be positive, got {sample_rate}")
        self.sample_rate = sample_rate

    # --------------------------------------------------------------- waveform

    def plot_waveform_comparison(
        self,
        original: np.ndarray,
        reconstructed: np.ndarray,
        title: str = "Waveform Comparison",
        figsize: Tuple[int, int] = (14, 4),
    ) -> "matplotlib.figure.Figure":
        """Plot original and reconstructed waveforms stacked vertically."""
        import matplotlib.pyplot as plt

        original, reconstructed = _align(original, reconstructed)
        t = np.arange(len(original)) / self.sample_rate

        fig, axes = plt.subplots(2, 1, figsize=figsize, sharex=True)
        axes[0].plot(t, original, color="tab:blue", linewidth=0.8)
        axes[0].set_title(f"{title} — Original")
        axes[0].set_ylabel("Amplitude")
        axes[0].grid(True, alpha=0.3)

        axes[1].plot(t, reconstructed, color="tab:orange", linewidth=0.8)
        axes[1].set_title(f"{title} — Reconstructed")
        axes[1].set_xlabel("Time (s)")
        axes[1].set_ylabel("Amplitude")
        axes[1].grid(True, alpha=0.3)

        fig.tight_layout()
        return fig

    # --------------------------------------------------------------- spectrum

    def plot_spectrum_comparison(
        self,
        original: np.ndarray,
        reconstructed: np.ndarray,
        title: str = "Frequency Spectrum",
        figsize: Tuple[int, int] = (14, 5),
    ) -> "matplotlib.figure.Figure":
        """Plot magnitude spectra (dB, log-frequency) of both signals."""
        import matplotlib.pyplot as plt

        original, reconstructed = _align(original, reconstructed)
        n = len(original)
        freqs = np.fft.rfftfreq(n, d=1.0 / self.sample_rate)
        mag_orig = np.abs(np.fft.rfft(original)) + 1e-12
        mag_rec = np.abs(np.fft.rfft(reconstructed)) + 1e-12

        fig, ax = plt.subplots(figsize=figsize)
        ax.semilogx(freqs[1:], 20 * np.log10(mag_orig[1:]),
                    label="Original", color="tab:blue", linewidth=0.8)
        ax.semilogx(freqs[1:], 20 * np.log10(mag_rec[1:]),
                    label="Reconstructed", color="tab:orange",
                    linewidth=0.8, alpha=0.8)
        ax.set_xlim(20, self.sample_rate / 2)
        ax.set_xlabel("Frequency (Hz)")
        ax.set_ylabel("Magnitude (dB)")
        ax.set_title(title)
        ax.grid(True, which="both", alpha=0.3)
        ax.legend()
        fig.tight_layout()
        return fig

    # ----------------------------------------------------------- spectrogram

    def plot_spectrogram_comparison(
        self,
        original: np.ndarray,
        reconstructed: np.ndarray,
        title: str = "Spectrogram",
        figsize: Tuple[int, int] = (14, 6),
        n_fft: int = 2048,
        hop_length: int = 512,
    ) -> "matplotlib.figure.Figure":
        """Plot side-by-side spectrograms in dB."""
        import matplotlib.pyplot as plt

        original, reconstructed = _align(original, reconstructed)
        S_orig_db = _stft_db(original, n_fft, hop_length)
        S_rec_db = _stft_db(reconstructed, n_fft, hop_length)

        vmin = min(S_orig_db.min(), S_rec_db.min())
        vmax = max(S_orig_db.max(), S_rec_db.max())

        fig, axes = plt.subplots(1, 2, figsize=figsize, sharey=True)
        extent = (0, len(original) / self.sample_rate, 0, self.sample_rate / 2)
        for ax, S, label in (
            (axes[0], S_orig_db, "Original"),
            (axes[1], S_rec_db, "Reconstructed"),
        ):
            im = ax.imshow(
                S,
                origin="lower",
                aspect="auto",
                cmap="viridis",
                extent=extent,
                vmin=vmin,
                vmax=vmax,
            )
            ax.set_title(f"{title} — {label}")
            ax.set_xlabel("Time (s)")
        axes[0].set_ylabel("Frequency (Hz)")
        fig.colorbar(im, ax=axes, format="%+2.0f dB", shrink=0.9)
        return fig

    # ----------------------------------------------------- aggregate analysis

    def plot_compression_analysis(
        self,
        original: np.ndarray,
        compressed: np.ndarray,
        metrics: dict,
        algorithm_name: str,
        figsize: Tuple[int, int] = (16, 10),
        n_fft: int = 2048,
        hop_length: int = 512,
    ) -> "matplotlib.figure.Figure":
        """Composite 2x3 panel summarising a compression run."""
        import matplotlib.pyplot as plt

        original, compressed = _align(original, compressed)
        t = np.arange(len(original)) / self.sample_rate

        fig, axes = plt.subplots(2, 3, figsize=figsize)
        fig.suptitle(f"Compression Analysis — {algorithm_name}", fontsize=14)

        # (0,0) original waveform
        axes[0, 0].plot(t, original, linewidth=0.6, color="tab:blue")
        axes[0, 0].set_title("Original waveform")
        axes[0, 0].set_xlabel("Time (s)")
        axes[0, 0].set_ylabel("Amplitude")
        axes[0, 0].grid(True, alpha=0.3)

        # (0,1) compressed waveform
        axes[0, 1].plot(t, compressed, linewidth=0.6, color="tab:orange")
        axes[0, 1].set_title("Compressed waveform")
        axes[0, 1].set_xlabel("Time (s)")
        axes[0, 1].grid(True, alpha=0.3)

        # (0,2) metrics panel
        axes[0, 2].axis("off")
        text_lines = [f"Algorithm: {algorithm_name}"]
        for k, v in metrics.items():
            if isinstance(v, float):
                text_lines.append(f"{k}: {v:.4f}")
            elif isinstance(v, (int, np.integer)):
                text_lines.append(f"{k}: {v}")
            elif isinstance(v, dict):
                text_lines.append(f"{k}:")
                for sub_k, sub_v in v.items():
                    if isinstance(sub_v, float):
                        text_lines.append(f"  {sub_k}: {sub_v:.4f}")
                    else:
                        text_lines.append(f"  {sub_k}: {sub_v}")
        axes[0, 2].text(
            0.02, 0.98, "\n".join(text_lines),
            transform=axes[0, 2].transAxes,
            verticalalignment="top",
            family="monospace",
            fontsize=10,
        )

        # (1,0) spectrum comparison
        freqs = np.fft.rfftfreq(len(original), d=1.0 / self.sample_rate)
        mag_orig = np.abs(np.fft.rfft(original)) + 1e-12
        mag_rec = np.abs(np.fft.rfft(compressed)) + 1e-12
        axes[1, 0].semilogx(freqs[1:], 20 * np.log10(mag_orig[1:]),
                            label="Original", linewidth=0.8)
        axes[1, 0].semilogx(freqs[1:], 20 * np.log10(mag_rec[1:]),
                            label="Compressed", linewidth=0.8, alpha=0.8)
        axes[1, 0].set_xlim(20, self.sample_rate / 2)
        axes[1, 0].set_xlabel("Frequency (Hz)")
        axes[1, 0].set_ylabel("Magnitude (dB)")
        axes[1, 0].set_title("Spectrum comparison")
        axes[1, 0].grid(True, which="both", alpha=0.3)
        axes[1, 0].legend(fontsize=8)

        # (1,1) spectrogram of compressed
        S_db = _stft_db(compressed, n_fft, hop_length)
        extent = (0, len(compressed) / self.sample_rate, 0, self.sample_rate / 2)
        im = axes[1, 1].imshow(
            S_db, origin="lower", aspect="auto", cmap="viridis", extent=extent
        )
        axes[1, 1].set_title("Compressed spectrogram")
        axes[1, 1].set_xlabel("Time (s)")
        axes[1, 1].set_ylabel("Frequency (Hz)")
        fig.colorbar(im, ax=axes[1, 1], format="%+2.0f dB", shrink=0.7)

        # (1,2) error waveform
        error = original - compressed
        axes[1, 2].plot(t, error, linewidth=0.6, color="tab:red")
        axes[1, 2].set_title("Error waveform (original − compressed)")
        axes[1, 2].set_xlabel("Time (s)")
        axes[1, 2].set_ylabel("Amplitude")
        axes[1, 2].grid(True, alpha=0.3)

        fig.tight_layout(rect=(0, 0, 1, 0.96))
        return fig


# --------------------------------------------------------------------- helpers


def _align(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = min(len(a), len(b))
    return a[:n].astype(np.float64), b[:n].astype(np.float64)


def _stft_db(x: np.ndarray, n_fft: int, hop_length: int) -> np.ndarray:
    """Compute a log-magnitude STFT in dB. Tries librosa, then numpy."""
    try:
        import librosa
        S = np.abs(librosa.stft(x.astype(np.float32),
                                 n_fft=n_fft, hop_length=hop_length))
    except ImportError:
        window = np.hanning(n_fft)
        n_frames = 1 + max(0, (len(x) - n_fft) // hop_length)
        if n_frames == 0:
            frame = np.zeros(n_fft)
            frame[: len(x)] = x
            S = np.abs(np.fft.rfft(frame * window))[:, None]
        else:
            S = np.empty((n_fft // 2 + 1, n_frames))
            for i in range(n_frames):
                start = i * hop_length
                frame = x[start : start + n_fft] * window
                S[:, i] = np.abs(np.fft.rfft(frame))
    return 20.0 * np.log10(S + 1e-10)
