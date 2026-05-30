"""Audio file I/O and test signal generation."""

from __future__ import annotations

import os
from typing import Tuple

import numpy as np


VALID_SIGNAL_TYPES = (
    "sine",
    "multiple_sine",
    "sweep",
    "noise",
    "pink_noise",
    "silence",
)


class AudioIOManager:
    """Load, save, and synthesize PCM audio.

    Parameters
    ----------
    sample_rate : int
        Default sampling rate used when callers do not override it.

    Attributes
    ----------
    sample_rate : int
        Sampling rate (Hz).
    """

    def __init__(self, sample_rate: int = 44100):
        if sample_rate <= 0:
            raise ValueError(f"sample_rate must be positive, got {sample_rate}")
        self.sample_rate = sample_rate

    def load_audio(
        self,
        file_path: str,
        mono: bool = True,
        duration: float | None = None,
    ) -> Tuple[np.ndarray, int]:
        """Load an audio file from disk.

        Parameters
        ----------
        file_path : str
            Path to an audio file (.wav/.flac/.mp3/...).
        mono : bool
            If True, downmix to mono.
        duration : float, optional
            Maximum number of seconds to read (None reads the entire file).

        Returns
        -------
        (audio, sample_rate) : (np.ndarray, int)
            Decoded float32 samples and their sampling rate.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Audio file not found: {file_path}")

        try:
            import librosa
        except ImportError as exc:  # pragma: no cover - depends on environment
            raise ImportError(
                "librosa is required for load_audio(). Install it via "
                "`pip install librosa`."
            ) from exc

        try:
            audio, sr = librosa.load(
                file_path,
                sr=self.sample_rate,
                mono=mono,
                duration=duration,
            )
        except Exception as exc:
            raise ValueError(f"Failed to decode audio file '{file_path}': {exc}") from exc

        return audio.astype(np.float32), int(sr)

    def save_audio(
        self,
        audio: np.ndarray,
        file_path: str,
        sample_rate: int = 44100,
    ) -> None:
        """Write PCM audio to a WAV file (16-bit by default).

        Parameters
        ----------
        audio : np.ndarray
            Audio samples in the range [-1.0, 1.0].
        file_path : str
            Destination file path.
        sample_rate : int
            Sampling rate (Hz).
        """
        if not isinstance(audio, np.ndarray):
            raise ValueError("audio must be a numpy ndarray")
        if audio.size == 0:
            raise ValueError("audio is empty")
        if sample_rate <= 0:
            raise ValueError(f"sample_rate must be positive, got {sample_rate}")

        try:
            import soundfile as sf
        except ImportError as exc:  # pragma: no cover - depends on environment
            raise ImportError(
                "soundfile is required for save_audio(). Install it via "
                "`pip install soundfile`."
            ) from exc

        clipped = np.clip(audio, -1.0, 1.0).astype(np.float32)
        sf.write(file_path, clipped, sample_rate, subtype="PCM_16")

    def generate_test_signal(
        self,
        signal_type: str,
        duration: float = 1.0,
        sample_rate: int | None = None,
    ) -> np.ndarray:
        """Synthesize a test signal.

        Parameters
        ----------
        signal_type : str
            One of "sine", "multiple_sine", "sweep", "noise", "pink_noise",
            "silence".
        duration : float
            Length in seconds.
        sample_rate : int, optional
            Override the instance sample rate.

        Returns
        -------
        np.ndarray
            Mono float32 samples, shape (n_samples,).
        """
        if signal_type not in VALID_SIGNAL_TYPES:
            raise ValueError(
                f"Invalid signal_type '{signal_type}'. "
                f"Expected one of {VALID_SIGNAL_TYPES}."
            )
        if duration <= 0:
            raise ValueError(f"duration must be positive, got {duration}")

        sr = sample_rate if sample_rate is not None else self.sample_rate
        n_samples = int(round(sr * duration))
        t = np.arange(n_samples, dtype=np.float64) / sr

        if signal_type == "sine":
            signal = 0.8 * np.sin(2 * np.pi * 1000.0 * t)

        elif signal_type == "multiple_sine":
            signal = (
                0.5 * np.sin(2 * np.pi * 1000.0 * t)
                + 0.3 * np.sin(2 * np.pi * 5000.0 * t)
                + 0.2 * np.sin(2 * np.pi * 10000.0 * t)
            )

        elif signal_type == "sweep":
            f0, f1 = 20.0, min(20000.0, sr / 2.0 - 1.0)
            # Logarithmic chirp: instantaneous frequency goes f0 -> f1
            # phase(t) = 2*pi * f0 * T / ln(f1/f0) * (exp(t/T * ln(f1/f0)) - 1)
            T = duration
            k = np.log(f1 / f0)
            phase = 2 * np.pi * f0 * T / k * (np.exp(t / T * k) - 1.0)
            signal = 0.8 * np.sin(phase)

        elif signal_type == "noise":
            rng = np.random.default_rng(seed=42)
            signal = rng.standard_normal(n_samples) * 0.1

        elif signal_type == "pink_noise":
            signal = self._generate_pink_noise(n_samples)

        else:  # "silence"
            signal = np.zeros(n_samples, dtype=np.float64)

        return signal.astype(np.float32)

    @staticmethod
    def _generate_pink_noise(n_samples: int) -> np.ndarray:
        """Generate pink (1/f) noise via spectral shaping of white noise."""
        rng = np.random.default_rng(seed=42)
        white = rng.standard_normal(n_samples)
        spectrum = np.fft.rfft(white)
        # 1/sqrt(f) magnitude shaping -> 1/f power spectrum
        freqs = np.arange(1, len(spectrum) + 1, dtype=np.float64)
        spectrum = spectrum / np.sqrt(freqs)
        pink = np.fft.irfft(spectrum, n=n_samples)
        # Normalise to a comfortable amplitude
        peak = np.max(np.abs(pink))
        if peak > 0:
            pink = pink / peak * 0.2
        return pink
