"""Phase 1: Simple FFT-based frequency-domain compressor."""

from __future__ import annotations

from typing import List

import numpy as np

from src.frequency_transform import FrequencyTransform


class SimpleFftCompressor:
    """FFT-based audio compressor that keeps the strongest frequency bins.

    The pipeline is:
        1. Split audio into overlapping frames.
        2. Apply an analysis window to each frame.
        3. Forward FFT.
        4. Zero out all but the top ``compression_ratio`` fraction of bins
           (ranked by magnitude). Hermitian symmetry is preserved so the
           inverse transform is real.
        5. Inverse FFT.
        6. Overlap-add back to a single waveform.

    Parameters
    ----------
    sample_rate : int
        Sampling rate in Hz.
    frame_size : int
        Analysis frame length in samples (default 1152, matching MP3).
    hop_length : int, optional
        Frame stride. Defaults to ``frame_size // 2`` (50% overlap), which is
        the COLA condition for the Hann window.
    """

    def __init__(
        self,
        sample_rate: int = 44100,
        frame_size: int = 1152,
        hop_length: int | None = None,
    ):
        if sample_rate <= 0:
            raise ValueError(f"sample_rate must be positive, got {sample_rate}")
        if frame_size <= 0:
            raise ValueError(f"frame_size must be positive, got {frame_size}")

        self.sample_rate = sample_rate
        self.frame_size = frame_size
        self.hop_length = hop_length if hop_length is not None else frame_size // 2

        if self.hop_length <= 0 or self.hop_length > self.frame_size:
            raise ValueError(
                f"hop_length must be in (0, frame_size], got {self.hop_length}"
            )

        self.freq_transform = FrequencyTransform()

    # ------------------------------------------------------------------ public

    def compress(
        self,
        audio: np.ndarray,
        compression_ratio: float,
        window: str = "hann",
    ) -> dict:
        """Run the FFT compression pipeline.

        Parameters
        ----------
        audio : np.ndarray
            Mono input signal of shape ``(n_samples,)``.
        compression_ratio : float
            Fraction of frequency bins to keep, in ``[0.0, 1.0]``.
        window : str
            Analysis window name (see
            :func:`~src.frequency_transform.FrequencyTransform.get_window_function`).

        Returns
        -------
        dict
            ``compressed_audio``, ``original_audio``, ``frames_processed``,
            ``compression_ratio_specified``, ``compression_ratio_actual``,
            ``preserved_frequencies``.
        """
        if not (0.0 <= compression_ratio <= 1.0):
            raise ValueError(
                f"compression_ratio must be 0.0-1.0, got {compression_ratio}"
            )
        if audio.ndim != 1:
            raise ValueError(
                f"audio must be 1-D (mono); got ndim={audio.ndim}. "
                "Convert stereo to mono before compressing."
            )
        if audio.size == 0:
            raise ValueError("audio is empty")

        audio_f = audio.astype(np.float64, copy=False)
        frames = self._frame_audio(audio_f)

        processed_frames: List[np.ndarray] = []
        kept_bin_set: set[int] = set()
        total_bins = 0
        total_kept = 0

        for frame in frames:
            windowed = self.freq_transform.apply_window(frame, window)
            spectrum = self.freq_transform.fft_transform(windowed)
            filtered, kept_indices = self._frequency_filter(
                spectrum, compression_ratio
            )
            time_frame = self.freq_transform.ifft_transform(filtered)
            processed_frames.append(time_frame)

            kept_bin_set.update(int(i) for i in kept_indices)
            total_bins += len(spectrum)
            total_kept += len(kept_indices)

        reconstructed = self._overlap_add(processed_frames, self.hop_length)

        # Trim/pad to the original length so downstream metrics align.
        if len(reconstructed) >= len(audio_f):
            reconstructed = reconstructed[: len(audio_f)]
        else:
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
        }

    # ----------------------------------------------------------------- internal

    def _frame_audio(self, audio: np.ndarray) -> List[np.ndarray]:
        """Split ``audio`` into frames of ``frame_size`` with ``hop_length`` stride.

        The trailing frame is zero-padded if it would extend past the signal.
        """
        n = len(audio)
        if n <= self.frame_size:
            padded = np.zeros(self.frame_size, dtype=audio.dtype)
            padded[:n] = audio
            return [padded]

        # Number of frames covering the input (inclusive of a final padded frame
        # if the signal does not end on a frame boundary).
        n_frames = int(np.ceil((n - self.frame_size) / self.hop_length)) + 1

        frames: List[np.ndarray] = []
        for i in range(n_frames):
            start = i * self.hop_length
            end = start + self.frame_size
            if end <= n:
                frames.append(audio[start:end].copy())
            else:
                frame = np.zeros(self.frame_size, dtype=audio.dtype)
                tail = audio[start:n]
                frame[: len(tail)] = tail
                frames.append(frame)
        return frames

    def _frequency_filter(
        self,
        fft_bins: np.ndarray,
        compression_ratio: float,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Keep the top ``compression_ratio`` fraction of bins by magnitude.

        Hermitian symmetry of the original real signal is preserved by always
        retaining both ``k`` and ``N - k`` together. The DC bin (index 0) and,
        when present, the Nyquist bin (index ``N/2`` for even ``N``) are their
        own conjugates and are treated as single units.

        Returns
        -------
        (filtered, kept_indices) : (np.ndarray, np.ndarray)
            ``filtered`` is the same shape as ``fft_bins``; ``kept_indices``
            holds the bin indices that survived filtering (including their
            symmetric partners).
        """
        n = len(fft_bins)
        filtered = np.zeros_like(fft_bins)

        if compression_ratio <= 0.0 or n == 0:
            return filtered, np.array([], dtype=np.int64)

        if compression_ratio >= 1.0:
            return fft_bins.copy(), np.arange(n, dtype=np.int64)

        magnitude = np.abs(fft_bins)

        # Build the set of "unique" bin groups (each group is the set
        # {k, N-k}). Rank groups by their magnitude.
        groups: list[tuple[float, tuple[int, ...]]] = []
        seen = np.zeros(n, dtype=bool)
        for k in range(n):
            if seen[k]:
                continue
            partner = (n - k) % n
            if partner == k:
                group = (k,)
            else:
                group = (k, partner)
            seen[k] = True
            seen[partner] = True
            groups.append((float(magnitude[k]), group))

        # Sort groups by magnitude descending.
        groups.sort(key=lambda item: item[0], reverse=True)

        target_kept = int(round(n * compression_ratio))
        if target_kept < 1:
            target_kept = 1

        kept: list[int] = []
        for _, group in groups:
            if len(kept) >= target_kept:
                break
            for idx in group:
                kept.append(idx)

        kept_array = np.array(kept, dtype=np.int64)
        filtered[kept_array] = fft_bins[kept_array]
        return filtered, kept_array

    def _overlap_add(self, frames: List[np.ndarray], hop_length: int) -> np.ndarray:
        """Sum overlapping frames at a stride of ``hop_length``."""
        if not frames:
            return np.zeros(0, dtype=np.float64)

        frame_len = len(frames[0])
        output_size = (len(frames) - 1) * hop_length + frame_len
        output = np.zeros(output_size, dtype=np.float64)

        for i, frame in enumerate(frames):
            start = i * hop_length
            output[start : start + len(frame)] += frame

        return output
