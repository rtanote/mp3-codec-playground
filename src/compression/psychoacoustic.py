"""Phase 3: Psychoacoustic-model-based audio compressor.

Builds on Phase 2 (MDCT + TDAC) by replacing the naive top-magnitude bin
selection with a perceptually motivated mask. Coefficients that fall below
the global masking threshold — the maximum of the Absolute Threshold of
Hearing (ATH) and the simultaneous-masking curve induced by louder
neighbours in the Bark frequency scale — are discarded.

The implementation is deliberately compact and educational rather than a
faithful reproduction of the MP3 / AAC psychoacoustic model:

* ATH uses the Painter & Spanias closed-form approximation.
* The Hz → Bark mapping uses the Zwicker / Terhardt formula.
* The spreading function is Schroeder's analytic form (single-shape).
* Maskers are not separated into tonal vs noise components.
"""

from __future__ import annotations

from typing import Tuple

import numpy as np

from src.compression.mdct_based import MdctCompressor


# Reference SPL for full-scale (|sample| = 1.0) audio. 16-bit PCM gives
# ~96 dB of dynamic range; we treat amplitude 1.0 as 96 dB SPL.
DEFAULT_CALIBRATION_DB = 96.0

# Schroeder spreading function offset (dB). Real psychoacoustic models pick
# this per masker tonality; we use a single compromise value.
_MASKER_OFFSET_DB = 6.0


class PsychoacousticModel:
    """Approximate hearing thresholds and simultaneous masking.

    Parameters
    ----------
    sample_rate : int
        Sampling rate in Hz (used by callers; the math itself is
        sample-rate agnostic).
    """

    def __init__(self, sample_rate: int = 44100):
        if sample_rate <= 0:
            raise ValueError(f"sample_rate must be positive, got {sample_rate}")
        self.sample_rate = sample_rate

    # ------------------------------------------------------------------ ATH

    @staticmethod
    def absolute_threshold(frequencies_hz: np.ndarray) -> np.ndarray:
        """Absolute Threshold of Hearing in dB SPL.

        Closed-form approximation from Painter & Spanias (2000):

            T(f) = 3.64 (f/1000)⁻⁰·⁸
                 − 6.5 exp(−0.6 (f/1000 − 3.3)²)
                 + 10⁻³ (f/1000)⁴

        Below 20 Hz the formula is extrapolated by clipping the input.
        """
        f = np.atleast_1d(np.asarray(frequencies_hz, dtype=np.float64))
        f_khz = np.maximum(f / 1000.0, 0.02)
        return (
            3.64 * f_khz ** (-0.8)
            - 6.5 * np.exp(-0.6 * (f_khz - 3.3) ** 2)
            + 1e-3 * f_khz ** 4
        )

    def compute_hearing_threshold(self, frequency: float) -> float:
        """Scalar wrapper around :meth:`absolute_threshold`."""
        return float(self.absolute_threshold(np.array([float(frequency)]))[0])

    # ----------------------------------------------------------- Bark scale

    @staticmethod
    def hz_to_bark(frequencies_hz: np.ndarray) -> np.ndarray:
        """Map frequency to Bark scale (Zwicker/Terhardt)."""
        f = np.asarray(frequencies_hz, dtype=np.float64)
        return 13.0 * np.arctan(0.00076 * f) + 3.5 * np.arctan((f / 7500.0) ** 2)

    # --------------------------------------------------- spreading function

    @staticmethod
    def spreading_function(dz: np.ndarray) -> np.ndarray:
        """Schroeder's spreading function (dB) on Bark difference ``dz``.

        Maximum at ``dz ≈ -0.474`` (a masker spreads slightly more towards
        higher frequencies than lower ones).
        """
        dz = np.asarray(dz, dtype=np.float64)
        return 15.81 + 7.5 * (dz + 0.474) - 17.5 * np.sqrt(1.0 + (dz + 0.474) ** 2)

    # ---------------------------------------------------- masking threshold

    def compute_masking_curve(
        self,
        spectrum_db: np.ndarray,
        frequencies: np.ndarray,
    ) -> np.ndarray:
        """Global masking threshold per frequency bin (dB SPL).

        Combines the ATH with the maximum-over-maskers spreading-function
        contributions.

        Parameters
        ----------
        spectrum_db : np.ndarray
            Per-bin signal level in dB SPL (calibrated by the caller).
        frequencies : np.ndarray
            Centre frequency of each bin in Hz, same length as
            ``spectrum_db``.
        """
        spectrum_db = np.asarray(spectrum_db, dtype=np.float64)
        frequencies = np.asarray(frequencies, dtype=np.float64)
        if spectrum_db.shape != frequencies.shape:
            raise ValueError(
                "spectrum_db and frequencies must have the same shape, "
                f"got {spectrum_db.shape} and {frequencies.shape}"
            )

        ath = self.absolute_threshold(frequencies)
        bark = self.hz_to_bark(frequencies)

        # dz[i, j] = bark[i] - bark[j]  → vectorised SF lookup.
        dz = bark[:, None] - bark[None, :]
        sf = self.spreading_function(dz)
        contrib = spectrum_db[None, :] + sf - _MASKER_OFFSET_DB  # (N, N)
        masker_threshold = np.max(contrib, axis=1)
        return np.maximum(ath, masker_threshold)

    # ----------------------------------------------------- bit allocation

    def allocate_bits(
        self,
        spectrum_db: np.ndarray,
        frequencies: np.ndarray,
        total_bits: int,
    ) -> np.ndarray:
        """Distribute ``total_bits`` across bins by signal-to-mask ratio.

        Each quantization bit gives roughly 6.02 dB of SNR, so the raw
        bit demand for a bin is ``max(0, SMR / 6.02)``. We then rescale to
        match the requested budget.
        """
        if total_bits < 0:
            raise ValueError(f"total_bits must be >= 0, got {total_bits}")

        threshold = self.compute_masking_curve(spectrum_db, frequencies)
        smr = np.maximum(0.0, spectrum_db - threshold)  # dB above threshold
        raw_bits = smr / 6.02

        total_raw = float(np.sum(raw_bits))
        if total_raw <= 0 or total_bits == 0:
            return np.zeros_like(raw_bits, dtype=np.int64)

        scaled = raw_bits * (total_bits / total_raw)
        return np.ceil(scaled).astype(np.int64)


class PsychoacousticCompressor:
    """MDCT compressor that prunes coefficients below the masking threshold.

    Parameters
    ----------
    sample_rate : int
        Sampling rate in Hz.
    frame_size : int
        Analysis frame length (N). Must be even.
    calibration_db : float
        SPL level mapped to ``|sample| = 1.0``. Defaults to 96 dB (the
        practical dynamic range of 16-bit PCM).
    """

    def __init__(
        self,
        sample_rate: int = 44100,
        frame_size: int = 1152,
        calibration_db: float = DEFAULT_CALIBRATION_DB,
    ):
        self.sample_rate = sample_rate
        self.frame_size = frame_size
        self.hop_length = frame_size // 2
        self.calibration_db = float(calibration_db)

        self._mdct_engine = MdctCompressor(sample_rate, frame_size, window="sine")
        self.psycho_model = PsychoacousticModel(sample_rate)

        # Bin centre frequencies. MDCT bin k corresponds roughly to
        # frequency (k + 0.5) * sr / N.
        self.bin_frequencies = (
            (np.arange(self.hop_length, dtype=np.float64) + 0.5)
            * sample_rate
            / frame_size
        )

    # ----------------------------------------------------------------- API

    def compress(
        self,
        audio: np.ndarray,
        target_bitrate_kbps: float | None = None,
        threshold_offset_db: float = 0.0,
        bits_per_coefficient: int = 16,
    ) -> dict:
        """Run the Phase 3 compression pipeline.

        Parameters
        ----------
        audio : np.ndarray
            Mono input signal.
        target_bitrate_kbps : float, optional
            If given, a binary search picks ``threshold_offset_db`` so that
            the estimated bitrate (assuming ``bits_per_coefficient`` per
            surviving bin) approaches this target.
        threshold_offset_db : float
            Manual offset applied to the masking curve. Higher values drop
            more coefficients. Ignored when ``target_bitrate_kbps`` is set.
        bits_per_coefficient : int
            Used only for the bitrate estimate / search.

        Returns
        -------
        dict
            ``compressed_audio``, ``original_audio``, ``frames_processed``,
            ``compression_ratio_actual``, ``threshold_offset_db``,
            ``estimated_bitrate_kbps``, ``preserved_frequencies``,
            ``masking_curves`` (one per frame, shape ``(F, N/2)``).
        """
        if audio.ndim != 1:
            raise ValueError(f"audio must be 1-D mono, got ndim={audio.ndim}")
        if audio.size == 0:
            raise ValueError("audio is empty")
        if bits_per_coefficient <= 0:
            raise ValueError(
                f"bits_per_coefficient must be positive, got {bits_per_coefficient}"
            )

        # Precompute MDCT coefficients, dB spectrum, and masking curves once.
        # The threshold offset only affects the keep/drop decision, so the
        # bisection (if any) plus the final reconstruction can reuse this
        # work — that's a ~20x speed-up vs. recomputing per iteration.
        frames, all_coeffs, all_spectrum_db, all_masking = self._precompute(audio)

        if target_bitrate_kbps is not None:
            offset = self._search_offset_for_bitrate(
                all_spectrum_db,
                all_masking,
                float(target_bitrate_kbps),
                bits_per_coefficient,
            )
        else:
            offset = float(threshold_offset_db)

        return self._reconstruct(
            audio, frames, all_coeffs, all_masking, offset, bits_per_coefficient
        )

    # ------------------------------------------------------------- helpers

    def _precompute(
        self, audio: np.ndarray
    ) -> Tuple[list, np.ndarray, np.ndarray, np.ndarray]:
        """Frame, MDCT, dB-convert and mask every frame of ``audio`` once.

        Returns
        -------
        (frames, all_coeffs, all_spectrum_db, all_masking)
            ``frames`` is the list of padded time-domain frames.
            The three arrays each have shape ``(n_frames, N/2)``.
        """
        N = self.frame_size
        pad = N // 2
        audio_f = audio.astype(np.float64, copy=False)

        padded = np.concatenate([np.zeros(pad), audio_f, np.zeros(pad)])
        remainder = (len(padded) - N) % self.hop_length
        if remainder != 0:
            padded = np.concatenate(
                [padded, np.zeros(self.hop_length - remainder)]
            )

        frames = self._mdct_engine._frame_audio(padded)
        n_frames = len(frames)
        M = self.hop_length

        all_coeffs = np.empty((n_frames, M), dtype=np.float64)
        all_spectrum_db = np.empty((n_frames, M), dtype=np.float64)
        all_masking = np.empty((n_frames, M), dtype=np.float64)
        for i, frame in enumerate(frames):
            c = self._mdct_engine._mdct(frame)
            s_db = self._coeffs_to_db(c)
            mask = self.psycho_model.compute_masking_curve(
                s_db, self.bin_frequencies
            )
            all_coeffs[i] = c
            all_spectrum_db[i] = s_db
            all_masking[i] = mask
        return frames, all_coeffs, all_spectrum_db, all_masking

    def _search_offset_for_bitrate(
        self,
        all_spectrum_db: np.ndarray,
        all_masking: np.ndarray,
        target_kbps: float,
        bits_per_coefficient: int,
    ) -> float:
        """Bisect ``threshold_offset_db`` using the cached spectra/masks."""
        if target_kbps <= 0:
            raise ValueError(f"target_bitrate_kbps must be > 0, got {target_kbps}")

        n_frames = all_spectrum_db.shape[0]
        frames_per_sec = self.sample_rate / self.hop_length
        scale = bits_per_coefficient * frames_per_sec / (n_frames * 1000.0)

        def bitrate_at(offset_db: float) -> float:
            kept = int(np.sum(all_spectrum_db > (all_masking + offset_db)))
            return kept * scale

        low, high = -80.0, 200.0
        for _ in range(20):
            mid = 0.5 * (low + high)
            if bitrate_at(mid) > target_kbps:
                low = mid  # need more aggressive pruning
            else:
                high = mid
        return 0.5 * (low + high)

    def _reconstruct(
        self,
        audio: np.ndarray,
        frames: list,
        all_coeffs: np.ndarray,
        all_masking: np.ndarray,
        threshold_offset_db: float,
        bits_per_coefficient: int,
    ) -> dict:
        """Apply the threshold mask, run IMDCT + OLA, build the result dict."""
        N = self.frame_size
        pad = N // 2
        audio_f = audio.astype(np.float64, copy=False)

        all_spectrum_db = self._coeffs_to_db(all_coeffs)  # (F, M)
        keep_mask = all_spectrum_db > (all_masking + threshold_offset_db)
        filtered = np.where(keep_mask, all_coeffs, 0.0)

        synth_frames = [self._mdct_engine._imdct(filtered[i]) for i in range(len(frames))]
        reconstructed = self._mdct_engine._overlap_add_mdct(synth_frames)
        reconstructed = reconstructed[pad : pad + len(audio_f)]
        if len(reconstructed) < len(audio_f):
            reconstructed = np.pad(
                reconstructed, (0, len(audio_f) - len(reconstructed))
            )

        total_kept = int(np.sum(keep_mask))
        total_bins = int(keep_mask.size)
        actual_ratio = (total_kept / total_bins) if total_bins > 0 else 0.0
        avg_kept_per_frame = total_kept / max(1, len(frames))
        bits_per_frame = avg_kept_per_frame * bits_per_coefficient
        frames_per_sec = self.sample_rate / self.hop_length
        estimated_bitrate_kbps = bits_per_frame * frames_per_sec / 1000.0

        kept_bin_set: set[int] = set(np.unique(np.where(keep_mask)[1]).tolist())

        return {
            "compressed_audio": reconstructed.astype(np.float32),
            "original_audio": audio.astype(np.float32),
            "frames_processed": len(frames),
            "compression_ratio_actual": float(actual_ratio),
            "threshold_offset_db": float(threshold_offset_db),
            "estimated_bitrate_kbps": float(estimated_bitrate_kbps),
            "preserved_frequencies": np.array(
                sorted(kept_bin_set), dtype=np.int64
            ),
            "masking_curves": all_masking.copy(),
        }

    # ----------------------------------------------------------- utilities

    def _coeffs_to_db(self, coeffs: np.ndarray) -> np.ndarray:
        """Convert MDCT coefficient magnitudes to dB SPL.

        Accepts either a single (M,) frame or a stacked (F, M) batch.
        """
        return self.calibration_db + 20.0 * np.log10(np.abs(coeffs) + 1e-10)
