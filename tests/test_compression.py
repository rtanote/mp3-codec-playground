"""Tests for SimpleFftCompressor and MetricsAnalyzer."""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.analysis.metrics import MetricsAnalyzer
from src.compression.simple_fft import SimpleFftCompressor


SAMPLE_RATE = 44100


def _sine(freq: float, duration: float, sr: int = SAMPLE_RATE,
          amplitude: float = 0.8) -> np.ndarray:
    t = np.arange(int(sr * duration)) / sr
    return amplitude * np.sin(2 * np.pi * freq * t)


class TestSimpleFftCompressor:
    @pytest.fixture
    def compressor(self):
        return SimpleFftCompressor(sample_rate=SAMPLE_RATE, frame_size=1152)

    def test_compress_sine_wave_high_ratio(self, compressor):
        audio = _sine(1000.0, 1.0).astype(np.float32)
        result = compressor.compress(audio, compression_ratio=0.9)

        assert result["compressed_audio"].shape == audio.shape
        assert result["frames_processed"] > 0
        assert result["compression_ratio_specified"] == pytest.approx(0.9)

        # A near-lossless ratio on a pure tone should produce a high SNR.
        # Skip the first/last frame_size samples where OLA windowing tapers.
        skip = compressor.frame_size
        snr = MetricsAnalyzer.compute_snr(
            audio[skip:-skip], result["compressed_audio"][skip:-skip]
        )
        assert snr > 20.0, f"Expected SNR > 20 dB, got {snr:.2f}"

    def test_compression_ratio_effect(self, compressor):
        audio = _sine(1000.0, 0.5).astype(np.float32)
        skip = compressor.frame_size

        snrs = []
        for ratio in (0.05, 0.3, 0.9):
            result = compressor.compress(audio, compression_ratio=ratio)
            snr = MetricsAnalyzer.compute_snr(
                audio[skip:-skip], result["compressed_audio"][skip:-skip]
            )
            snrs.append(snr)

        # Higher compression_ratio => more bins preserved => better SNR.
        assert snrs[0] < snrs[1] < snrs[2], (
            f"SNR did not increase monotonically with ratio: {snrs}"
        )

    def test_frame_boundary_length_match(self, compressor):
        rng = np.random.default_rng(0)
        audio = rng.standard_normal(compressor.frame_size * 2 + 500).astype(
            np.float32
        )
        result = compressor.compress(audio, compression_ratio=0.8)
        assert len(result["compressed_audio"]) == len(audio)

    def test_invalid_ratio(self, compressor):
        audio = _sine(1000.0, 0.1).astype(np.float32)
        with pytest.raises(ValueError):
            compressor.compress(audio, compression_ratio=1.5)
        with pytest.raises(ValueError):
            compressor.compress(audio, compression_ratio=-0.1)

    def test_zero_ratio_produces_silence(self, compressor):
        audio = _sine(1000.0, 0.2).astype(np.float32)
        result = compressor.compress(audio, compression_ratio=0.0)
        # All bins removed => output should be zero everywhere.
        assert np.allclose(result["compressed_audio"], 0.0)

    def test_unit_ratio_preserves_signal(self, compressor):
        audio = _sine(1000.0, 0.5).astype(np.float32)
        result = compressor.compress(audio, compression_ratio=1.0)
        # All bins kept + Hann@50% overlap is COLA => near-perfect reconstruction.
        skip = compressor.frame_size
        diff = audio[skip:-skip] - result["compressed_audio"][skip:-skip]
        assert np.max(np.abs(diff)) < 1e-3

    def test_mono_only_rejects_stereo(self, compressor):
        stereo = np.zeros((10000, 2), dtype=np.float32)
        with pytest.raises(ValueError):
            compressor.compress(stereo, compression_ratio=0.5)

    def test_short_audio_smaller_than_frame(self):
        compressor = SimpleFftCompressor(sample_rate=44100, frame_size=1024)
        audio = _sine(440.0, 0.01).astype(np.float32)  # ~441 samples
        result = compressor.compress(audio, compression_ratio=0.5)
        assert len(result["compressed_audio"]) == len(audio)
        assert result["frames_processed"] == 1


class TestMetricsAnalyzer:
    def test_snr_identical_signals(self):
        rng = np.random.default_rng(0)
        signal = rng.standard_normal(10000)
        assert MetricsAnalyzer.compute_snr(signal, signal) == np.inf

    def test_snr_with_known_noise(self):
        signal = _sine(1000.0, 1.0, amplitude=1.0)
        rng = np.random.default_rng(0)
        noise = rng.standard_normal(len(signal)) * 0.1
        snr = MetricsAnalyzer.compute_snr(signal, signal + noise)
        # signal_power = 0.5, noise_power ≈ 0.01 -> SNR ≈ 17 dB
        assert 14.0 < snr < 22.0

    def test_frequency_error_keys(self):
        signal = _sine(1000.0, 0.5)
        rng = np.random.default_rng(0)
        noisy = signal + rng.standard_normal(len(signal)) * 0.01
        result = MetricsAnalyzer.compute_frequency_error(signal, noisy, SAMPLE_RATE)

        assert set(result.keys()) == {
            "error_spectrum",
            "error_energy_by_band",
            "max_error_frequency",
            "rmse",
        }
        assert result["rmse"] > 0
        assert isinstance(result["error_energy_by_band"], dict)

    def test_spectrogram_distance_self_is_zero(self):
        signal = _sine(1000.0, 0.5)
        dist = MetricsAnalyzer.compute_spectrogram_distance(
            signal, signal, SAMPLE_RATE
        )
        assert dist == pytest.approx(0.0, abs=1e-6)

    def test_spectrogram_distance_nonzero_for_different_signals(self):
        sig1 = _sine(1000.0, 0.5)
        sig2 = _sine(2000.0, 0.5)
        dist = MetricsAnalyzer.compute_spectrogram_distance(
            sig1, sig2, SAMPLE_RATE
        )
        assert dist > 0
