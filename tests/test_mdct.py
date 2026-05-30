"""Tests for MdctCompressor (Phase 2)."""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.analysis.metrics import MetricsAnalyzer
from src.audio_io import AudioIOManager
from src.compression.mdct_based import MdctCompressor


SAMPLE_RATE = 44100


def _sine(freq: float, duration: float, sr: int = SAMPLE_RATE,
          amplitude: float = 0.8) -> np.ndarray:
    t = np.arange(int(sr * duration)) / sr
    return (amplitude * np.sin(2 * np.pi * freq * t)).astype(np.float32)


class TestMdctTransformCore:
    def test_mdct_output_length(self):
        c = MdctCompressor(SAMPLE_RATE, 1152)
        frame = np.random.default_rng(0).standard_normal(1152)
        coeffs = c._mdct(frame)
        assert coeffs.shape == (576,)
        # MDCT coefficients of real input are real-valued.
        assert np.isrealobj(coeffs)

    def test_imdct_output_length(self):
        c = MdctCompressor(SAMPLE_RATE, 1152)
        coeffs = np.random.default_rng(0).standard_normal(576)
        y = c._imdct(coeffs)
        assert y.shape == (1152,)

    def test_mdct_rejects_wrong_frame_size(self):
        c = MdctCompressor(SAMPLE_RATE, 1152)
        with pytest.raises(ValueError):
            c._mdct(np.zeros(1024))

    def test_imdct_rejects_wrong_coeff_size(self):
        c = MdctCompressor(SAMPLE_RATE, 1152)
        with pytest.raises(ValueError):
            c._imdct(np.zeros(100))

    def test_sine_window_tdac_condition(self):
        """w[n]^2 + w[n+N/2]^2 should equal 1 for the sine window."""
        c = MdctCompressor(SAMPLE_RATE, 1152, window="sine")
        N, M = c.frame_size, c.hop_length
        check = c.window[:M] ** 2 + c.window[M:] ** 2
        assert np.allclose(check, 1.0, atol=1e-12)

    def test_vorbis_window_tdac_condition(self):
        c = MdctCompressor(SAMPLE_RATE, 1152, window="vorbis")
        N, M = c.frame_size, c.hop_length
        check = c.window[:M] ** 2 + c.window[M:] ** 2
        assert np.allclose(check, 1.0, atol=1e-12)


class TestMdctCompressor:
    @pytest.fixture
    def compressor(self):
        return MdctCompressor(SAMPLE_RATE, frame_size=1152)

    def test_perfect_reconstruction_no_compression(self, compressor):
        """ratio=1.0 should give near-bit-exact reconstruction (TDAC)."""
        audio = _sine(1000.0, 1.0)
        result = compressor.compress(audio, compression_ratio=1.0)
        skip = compressor.frame_size
        diff = (
            audio[skip:-skip].astype(np.float64)
            - result["compressed_audio"][skip:-skip].astype(np.float64)
        )
        # 1e-6 is generous; we typically see 1e-13.
        assert np.max(np.abs(diff)) < 1e-5

    def test_compress_sine_high_snr(self, compressor):
        audio = _sine(1000.0, 1.0)
        result = compressor.compress(audio, compression_ratio=0.1)
        skip = compressor.frame_size
        snr = MetricsAnalyzer.compute_snr(
            audio[skip:-skip], result["compressed_audio"][skip:-skip]
        )
        # Phase 2 target is 20-25 dB; for a pure tone we should crush it.
        assert snr > 40.0, f"Expected SNR > 40 dB, got {snr:.2f}"

    def test_meets_phase2_snr_target_on_sweep(self, compressor):
        """Phase 2 spec target: 20-25 dB SNR even on broadband signals."""
        audio = AudioIOManager(SAMPLE_RATE).generate_test_signal("sweep", 1.0)
        result = compressor.compress(audio, compression_ratio=0.1)
        skip = compressor.frame_size
        snr = MetricsAnalyzer.compute_snr(
            audio[skip:-skip], result["compressed_audio"][skip:-skip]
        )
        assert snr >= 20.0, f"Expected SNR >= 20 dB, got {snr:.2f}"

    def test_compression_ratio_monotonic_snr(self, compressor):
        audio = _sine(1000.0, 0.5)
        skip = compressor.frame_size
        snrs = []
        for ratio in (0.05, 0.3, 0.9):
            result = compressor.compress(audio, compression_ratio=ratio)
            snr = MetricsAnalyzer.compute_snr(
                audio[skip:-skip], result["compressed_audio"][skip:-skip]
            )
            snrs.append(snr)
        assert snrs[0] < snrs[1] < snrs[2]

    def test_frame_boundary_length_match(self, compressor):
        rng = np.random.default_rng(0)
        audio = rng.standard_normal(
            compressor.frame_size * 2 + 500
        ).astype(np.float32)
        result = compressor.compress(audio, compression_ratio=0.8)
        assert len(result["compressed_audio"]) == len(audio)

    def test_invalid_ratio(self, compressor):
        audio = _sine(1000.0, 0.1)
        with pytest.raises(ValueError):
            compressor.compress(audio, compression_ratio=1.5)
        with pytest.raises(ValueError):
            compressor.compress(audio, compression_ratio=-0.1)

    def test_zero_ratio_produces_silence(self, compressor):
        audio = _sine(1000.0, 0.2)
        result = compressor.compress(audio, compression_ratio=0.0)
        assert np.allclose(result["compressed_audio"], 0.0)

    def test_mono_only(self, compressor):
        stereo = np.zeros((10000, 2), dtype=np.float32)
        with pytest.raises(ValueError):
            compressor.compress(stereo, compression_ratio=0.5)

    def test_short_audio(self):
        c = MdctCompressor(SAMPLE_RATE, frame_size=1024)
        audio = _sine(440.0, 0.01)  # ~441 samples
        result = c.compress(audio, compression_ratio=0.5)
        assert len(result["compressed_audio"]) == len(audio)

    def test_invalid_frame_size(self):
        with pytest.raises(ValueError):
            MdctCompressor(SAMPLE_RATE, frame_size=1023)  # odd
        with pytest.raises(ValueError):
            MdctCompressor(SAMPLE_RATE, frame_size=0)

    def test_invalid_window(self):
        with pytest.raises(ValueError):
            MdctCompressor(SAMPLE_RATE, window="rectangular")

    def test_result_dict_keys(self, compressor):
        audio = _sine(1000.0, 0.3)
        result = compressor.compress(audio, compression_ratio=0.2)
        for k in (
            "compressed_audio",
            "original_audio",
            "frames_processed",
            "compression_ratio_specified",
            "compression_ratio_actual",
            "preserved_frequencies",
            "mdct_coefficient_count",
        ):
            assert k in result, f"missing key {k!r}"
        assert result["mdct_coefficient_count"] == 576
