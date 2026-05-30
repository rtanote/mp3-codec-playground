"""Frequency-domain transform primitives (FFT/IFFT, window functions)."""

from __future__ import annotations

import numpy as np


VALID_WINDOWS = ("hann", "hamming", "blackman", "rectangular", "boxcar")


class FrequencyTransform:
    """Static helpers for windowing and (inverse) FFT.

    All methods are stateless, so they are exposed as ``@staticmethod``.
    """

    @staticmethod
    def get_window_function(window_type: str, size: int) -> np.ndarray:
        """Build a window of the requested type and length.

        Parameters
        ----------
        window_type : str
            One of "hann", "hamming", "blackman", "rectangular".
        size : int
            Window length in samples.

        Returns
        -------
        np.ndarray
            Window array of shape ``(size,)``.
        """
        if size <= 0:
            raise ValueError(f"size must be positive, got {size}")

        wt = window_type.lower()
        if wt not in VALID_WINDOWS:
            raise ValueError(
                f"Unsupported window_type '{window_type}'. "
                f"Expected one of {VALID_WINDOWS}."
            )

        try:
            from scipy.signal import get_window
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "scipy is required for get_window_function(). "
                "Install it via `pip install scipy`."
            ) from exc

        scipy_name = "boxcar" if wt == "rectangular" else wt
        # fftbins=True yields a periodic window suitable for FFT / overlap-add.
        return get_window(scipy_name, size, fftbins=True).astype(np.float64)

    @staticmethod
    def apply_window(frame: np.ndarray, window_type: str) -> np.ndarray:
        """Multiply ``frame`` element-wise by the requested window.

        Parameters
        ----------
        frame : np.ndarray
            Input signal of shape ``(n_samples,)``.
        window_type : str
            Window name (see :func:`get_window_function`).

        Returns
        -------
        np.ndarray
            Windowed signal of the same shape as ``frame``.
        """
        if frame.ndim != 1:
            raise ValueError(f"frame must be 1-D, got ndim={frame.ndim}")

        window = FrequencyTransform.get_window_function(window_type, len(frame))
        return frame * window

    @staticmethod
    def fft_transform(frame: np.ndarray) -> np.ndarray:
        """Compute the forward FFT of a 1-D frame.

        Parameters
        ----------
        frame : np.ndarray
            Time-domain samples.

        Returns
        -------
        np.ndarray
            Complex spectrum of length ``len(frame)``.
        """
        if frame.ndim != 1:
            raise ValueError(f"frame must be 1-D, got ndim={frame.ndim}")
        return np.fft.fft(frame)

    @staticmethod
    def ifft_transform(fft_bins: np.ndarray) -> np.ndarray:
        """Compute the inverse FFT and return the real part.

        Parameters
        ----------
        fft_bins : np.ndarray
            Complex spectrum.

        Returns
        -------
        np.ndarray
            Real-valued time-domain signal.
        """
        if fft_bins.ndim != 1:
            raise ValueError(f"fft_bins must be 1-D, got ndim={fft_bins.ndim}")
        return np.real(np.fft.ifft(fft_bins))
