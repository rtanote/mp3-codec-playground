"""Phase 2: MDCT-based frequency-domain compressor.

The Modified Discrete Cosine Transform maps ``N`` time-domain samples to
``N/2`` real frequency coefficients. With a window satisfying the
Princen-Bradley condition (``w[n]^2 + w[n + N/2]^2 = 1``) and 50% frame
overlap, the inverse transform plus overlap-add achieves perfect
reconstruction — the so-called Time-Domain Aliasing Cancellation (TDAC).

Compared with Phase 1 (raw FFT magnitude pruning), MDCT delivers a higher
SNR at the same compression ratio because:

* MDCT coefficients are *real*, so every bin carries unique information
  (no Hermitian symmetry overhead).
* The half-sine analysis/synthesis window pair eliminates the boundary
  aliasing that the plain FFT pipeline must work around.
"""

from __future__ import annotations

from typing import List, Tuple

import numpy as np


VALID_MDCT_WINDOWS = ("sine", "vorbis")


class MdctCompressor:
    """MDCT-based audio compressor with TDAC overlap-add reconstruction.

    Parameters
    ----------
    sample_rate : int
        Sampling rate in Hz.
    frame_size : int
        Analysis frame length ``N``. Must be even (defaults to 1152, MP3-style).
    window : str
        ``"sine"`` (Princen-Bradley sine window, default) or ``"vorbis"``
        (smoother Vorbis-derived window — also satisfies TDAC).

    Notes
    -----
    The hop length is fixed at ``frame_size // 2`` — MDCT only gives perfect
    reconstruction at exactly 50% overlap.
    """

    def __init__(
        self,
        sample_rate: int = 44100,
        frame_size: int = 1152,
        window: str = "sine",
    ):
        if sample_rate <= 0:
            raise ValueError(f"sample_rate must be positive, got {sample_rate}")
        if frame_size <= 0 or frame_size % 2 != 0:
            raise ValueError(
                f"frame_size must be a positive even integer, got {frame_size}"
            )
        if window not in VALID_MDCT_WINDOWS:
            raise ValueError(
                f"window must be one of {VALID_MDCT_WINDOWS}, got {window!r}"
            )

        self.sample_rate = sample_rate
        self.frame_size = frame_size  # N
        self.hop_length = frame_size // 2  # M (fixed for MDCT)
        self.window_name = window

        self._build_window()
        self._build_cosine_matrix()

    # ----------------------------------------------------------------- public

    def compress(
        self,
        audio: np.ndarray,
        compression_ratio: float,
        window: str | None = None,
    ) -> dict:
        """Run the MDCT compression pipeline.

        Parameters
        ----------
        audio : np.ndarray
            Mono input signal of shape ``(n_samples,)``.
        compression_ratio : float
            Fraction of MDCT coefficients to keep, in ``[0.0, 1.0]``.
        window : str, optional
            Override the window selected at construction time.

        Returns
        -------
        dict
            ``compressed_audio``, ``original_audio``, ``frames_processed``,
            ``compression_ratio_specified``, ``compression_ratio_actual``,
            ``preserved_frequencies`` (union of kept bin indices across frames),
            ``mdct_coefficient_count`` (= ``N/2``).
        """
        if not (0.0 <= compression_ratio <= 1.0):
            raise ValueError(
                f"compression_ratio must be 0.0-1.0, got {compression_ratio}"
            )
        if audio.ndim != 1:
            raise ValueError(
                f"audio must be 1-D (mono); got ndim={audio.ndim}."
            )
        if audio.size == 0:
            raise ValueError("audio is empty")

        if window is not None and window != self.window_name:
            self.window_name = window
            self._build_window()

        # Pad with N/2 zeros on each side so OLA reconstruction is clean at
        # the boundaries (the first/last "half frame" still gets a partner).
        N = self.frame_size
        pad = N // 2
        audio_f = audio.astype(np.float64, copy=False)
        padded = np.concatenate(
            [np.zeros(pad, dtype=np.float64), audio_f, np.zeros(pad, dtype=np.float64)]
        )

        # Round padded length up so we have an integer number of hops.
        remainder = (len(padded) - N) % self.hop_length
        if remainder != 0:
            padded = np.concatenate(
                [padded, np.zeros(self.hop_length - remainder, dtype=np.float64)]
            )

        frames = self._frame_audio(padded)
        synth_frames: List[np.ndarray] = []
        kept_bin_set: set[int] = set()
        total_bins = 0
        total_kept = 0

        for frame in frames:
            coeffs = self._mdct(frame)
            filtered, kept_indices = self._frequency_filter(coeffs, compression_ratio)
            synth_frames.append(self._imdct(filtered))

            kept_bin_set.update(int(i) for i in kept_indices)
            total_bins += len(coeffs)
            total_kept += len(kept_indices)

        reconstructed = self._overlap_add_mdct(synth_frames)

        # Strip the leading pad we added, then trim to original length.
        reconstructed = reconstructed[pad : pad + len(audio_f)]
        if len(reconstructed) < len(audio_f):
            reconstructed = np.pad(
                reconstructed, (0, len(audio_f) - len(reconstructed))
            )

        actual_ratio = (total_kept / total_bins) if total_bins > 0 else 0.0

        return {
            "compressed_audio": reconstructed.astype(np.float32),
            "original_audio": audio.astype(np.float32),
            "frames_processed": len(frames),
            "compression_ratio_specified": float(compression_ratio),
            "compression_ratio_actual": float(actual_ratio),
            "preserved_frequencies": np.array(sorted(kept_bin_set), dtype=np.int64),
            "mdct_coefficient_count": int(self.hop_length),
        }

    # --------------------------------------------------------- transform core

    def _mdct(self, frame: np.ndarray) -> np.ndarray:
        """Forward MDCT: ``N`` time samples → ``N/2`` real coefficients."""
        if len(frame) != self.frame_size:
            raise ValueError(
                f"frame length {len(frame)} != frame_size {self.frame_size}"
            )
        windowed = frame * self.window
        return self.cos_matrix @ windowed

    def _imdct(self, coeffs: np.ndarray) -> np.ndarray:
        """Inverse MDCT: ``N/2`` coefficients → ``N`` time samples (windowed).

        Uses the AAC/MP3-style normalisation: forward MDCT has no scalar
        prefactor, so the inverse carries ``4/N``. This keeps the windowed
        OLA reconstruction at unity gain (rather than 0.5) once the sine
        analysis/synthesis window pair satisfies Princen-Bradley.
        """
        if len(coeffs) != self.hop_length:
            raise ValueError(
                f"coeffs length {len(coeffs)} != N/2 = {self.hop_length}"
            )
        y = self.cos_matrix.T @ coeffs
        y *= 4.0 / self.frame_size
        return y * self.window

    # ----------------------------------------------------------------- filter

    def _frequency_filter(
        self,
        coeffs: np.ndarray,
        compression_ratio: float,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Keep the top ``compression_ratio`` fraction of bins by magnitude.

        MDCT coefficients are real, so no Hermitian symmetry handling is
        needed (unlike the FFT case in Phase 1).
        """
        n = len(coeffs)
        filtered = np.zeros_like(coeffs)

        if compression_ratio <= 0.0 or n == 0:
            return filtered, np.array([], dtype=np.int64)
        if compression_ratio >= 1.0:
            return coeffs.copy(), np.arange(n, dtype=np.int64)

        target_kept = max(1, int(round(n * compression_ratio)))
        magnitude = np.abs(coeffs)
        # argsort ascending — take the last ``target_kept`` indices.
        top_indices = np.argsort(magnitude)[-target_kept:]
        filtered[top_indices] = coeffs[top_indices]
        return filtered, np.sort(top_indices.astype(np.int64))

    # ----------------------------------------------------------------- frames

    def _frame_audio(self, audio: np.ndarray) -> List[np.ndarray]:
        """Slide a length-``N`` window with stride ``N/2`` across ``audio``."""
        N = self.frame_size
        hop = self.hop_length
        n = len(audio)

        if n < N:
            frame = np.zeros(N, dtype=audio.dtype)
            frame[:n] = audio
            return [frame]

        n_frames = 1 + (n - N) // hop
        return [audio[i * hop : i * hop + N].copy() for i in range(n_frames)]

    def _overlap_add_mdct(self, frames: List[np.ndarray]) -> np.ndarray:
        """Sum frames at the fixed MDCT hop of ``N/2``."""
        if not frames:
            return np.zeros(0, dtype=np.float64)

        N = self.frame_size
        hop = self.hop_length
        output_size = (len(frames) - 1) * hop + N
        output = np.zeros(output_size, dtype=np.float64)
        for i, frame in enumerate(frames):
            start = i * hop
            output[start : start + N] += frame
        return output

    # ------------------------------------------------------------- precompute

    def _build_window(self) -> None:
        """Build a TDAC-compliant window of length ``N``."""
        N = self.frame_size
        n = np.arange(N, dtype=np.float64)
        if self.window_name == "sine":
            self.window = np.sin(np.pi * (n + 0.5) / N)
        elif self.window_name == "vorbis":
            inner = np.sin(np.pi * (n + 0.5) / N) ** 2
            self.window = np.sin(np.pi / 2.0 * inner)
        else:  # pragma: no cover — guarded in __init__
            raise ValueError(f"Unknown window {self.window_name!r}")

    def _build_cosine_matrix(self) -> None:
        """Precompute the ``(M, N)`` cosine matrix used by MDCT/IMDCT.

        ``X[k] = sum_n x[n] * w[n] * cos(pi/M * (n + M/2 + 0.5) * (k + 0.5))``
        with ``M = N/2``.
        """
        N = self.frame_size
        M = self.hop_length
        n = np.arange(N, dtype=np.float64)
        k = np.arange(M, dtype=np.float64)
        # shape (M, N)
        self.cos_matrix = np.cos(
            np.pi / M * (n[None, :] + M / 2.0 + 0.5) * (k[:, None] + 0.5)
        )
