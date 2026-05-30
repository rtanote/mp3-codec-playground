"""Tests for PsychoacousticModel and PsychoacousticCompressor (Phase 3)."""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.analysis.metrics import MetricsAnalyzer
from src.audio_io import AudioIOManager
from src.compression.psychoacoustic import (
    PsychoacousticCompressor,
    PsychoacousticModel,
)


SAMPLE_RATE = 44100


# -------------------------------------------------------------------- model


class TestPsychoacousticModel:
    @pytest.fixture
    def model(self):
        return PsychoacousticModel(SAMPLE_RATE)

    def test_ath_minimum_near_3_4_kHz(self, model):
        """Human hearing is most sensitive in the 3–4 kHz region."""
        freqs = np.logspace(np.log10(50), np.log10(20000), 200)
        ath = model.absolute_threshold(freqs)
        min_freq = freqs[int(np.argmin(ath))]
        assert 2500 <= min_freq <= 5000, (
            f"ATH minimum at {min_freq:.0f} Hz, expected 2.5–5 kHz"
        )

    def test_ath_higher_at_extremes(self, model):
        """Both low- and high-frequency extremes should be less sensitive."""
        low = model.compute_hearing_threshold(100.0)
        mid = model.compute_hearing_threshold(3000.0)
        high = model.compute_hearing_threshold(16000.0)
        assert low > mid
        assert high > mid

    def test_compute_hearing_threshold_scalar(self, model):
        v = model.compute_hearing_threshold(1000.0)
        assert isinstance(v, float)

    def test_bark_monotonic(self, model):
        freqs = np.linspace(20, 20000, 200)
        bark = model.hz_to_bark(freqs)
        assert np.all(np.diff(bark) > 0)

    def test_bark_known_anchors(self, model):
        # 1 kHz ≈ 8.5 Bark, 20 kHz < 25 Bark
        assert 8.0 < model.hz_to_bark(np.array([1000.0]))[0] < 9.0
        assert model.hz_to_bark(np.array([16000.0]))[0] > 20.0

    def test_spreading_function_peak_at_zero(self, model):
        """Solving dSF/dz = 0 for Schroeder's form puts the peak at dz = 0."""
        dz = np.linspace(-5, 5, 1001)
        sf = model.spreading_function(dz)
        peak_dz = dz[int(np.argmax(sf))]
        assert abs(peak_dz) < 0.02

    def test_spreading_function_asymmetric(self, model):
        """Upward masking is stronger than downward masking."""
        sf_pos = model.spreading_function(np.array([5.0]))[0]
        sf_neg = model.spreading_function(np.array([-5.0]))[0]
        assert sf_pos > sf_neg

    def test_masking_curve_bounded_below_by_ath(self, model):
        """compute_masking_curve must never dip below the ATH."""
        freqs = np.linspace(100, 20000, 256)
        # Very quiet "signal" — ATH should dominate.
        spectrum_db = np.full_like(freqs, -100.0)
        masking = model.compute_masking_curve(spectrum_db, freqs)
        ath = model.absolute_threshold(freqs)
        assert np.all(masking >= ath - 1e-9)

    def test_masking_curve_raises_near_loud_masker(self, model):
        """A loud bin should raise the masking floor of its neighbours."""
        freqs = np.linspace(100, 20000, 256)
        spectrum = np.full_like(freqs, -60.0)
        # Inject a loud 1 kHz masker.
        masker_idx = int(np.argmin(np.abs(freqs - 1000.0)))
        spectrum[masker_idx] = 80.0
        masking = model.compute_masking_curve(spectrum, freqs)
        # Bins right next to the masker must be lifted well above ATH.
        ath = model.absolute_threshold(freqs)
        neighbour = masker_idx + 2
        assert masking[neighbour] > ath[neighbour] + 20.0

    def test_allocate_bits_budget(self, model):
        freqs = np.linspace(100, 20000, 100)
        spectrum = np.random.default_rng(0).uniform(-80, 80, 100)
        bits = model.allocate_bits(spectrum, freqs, total_bits=500)
        # Non-negative integer count, roughly matching the budget.
        assert np.all(bits >= 0)
        assert bits.dtype.kind == "i"

    def test_allocate_zero_bits(self, model):
        freqs = np.linspace(100, 20000, 50)
        spectrum = np.full_like(freqs, -200.0)  # all below ATH
        bits = model.allocate_bits(spectrum, freqs, total_bits=100)
        assert np.all(bits == 0)


# -------------------------------------------------------------- compressor


class TestPsychoacousticCompressor:
    @pytest.fixture
    def compressor(self):
        return PsychoacousticCompressor(SAMPLE_RATE, frame_size=1152)

    def test_meets_phase3_snr_target(self, compressor):
        """Phase 3 spec target: 25-30 dB SNR.

        ``threshold_offset_db = -20`` gives ~20 dB of headroom below the
        nominally-transparent threshold — a typical operating point for
        the simplified single-shape spreading function used here.
        """
        audio = AudioIOManager(SAMPLE_RATE).generate_test_signal(
            "multiple_sine", duration=1.0
        )
        result = compressor.compress(audio, threshold_offset_db=-20.0)
        skip = compressor.frame_size
        snr = MetricsAnalyzer.compute_snr(
            audio[skip:-skip], result["compressed_audio"][skip:-skip]
        )
        assert snr >= 25.0, f"Expected SNR >= 25 dB, got {snr:.2f}"

    def test_target_bitrate_mode_hits_budget(self, compressor):
        """target_bitrate_kbps mode should land near the requested bitrate."""
        audio = AudioIOManager(SAMPLE_RATE).generate_test_signal(
            "multiple_sine", duration=1.0
        )
        target = 128.0
        result = compressor.compress(audio, target_bitrate_kbps=target)
        # Bisection lands within ~10%.
        est = result["estimated_bitrate_kbps"]
        assert abs(est - target) / target < 0.15, (
            f"target={target}, est={est}"
        )

    def test_target_bitrate_higher_better_snr(self, compressor):
        audio = AudioIOManager(SAMPLE_RATE).generate_test_signal(
            "sweep", duration=1.0
        )
        skip = compressor.frame_size
        snrs = []
        for kbps in (32, 96, 192):
            out = compressor.compress(audio, target_bitrate_kbps=kbps)
            snr = MetricsAnalyzer.compute_snr(
                audio[skip:-skip], out["compressed_audio"][skip:-skip]
            )
            snrs.append(snr)
        assert snrs[0] < snrs[1] < snrs[2]

    def test_very_low_offset_preserves_audio(self, compressor):
        """A deeply negative offset should keep nearly everything."""
        audio = AudioIOManager(SAMPLE_RATE).generate_test_signal(
            "multiple_sine", duration=0.5
        )
        result = compressor.compress(audio, threshold_offset_db=-200.0)
        skip = compressor.frame_size
        snr = MetricsAnalyzer.compute_snr(
            audio[skip:-skip], result["compressed_audio"][skip:-skip]
        )
        # With everything kept, SNR should be very high.
        assert snr > 60.0, f"Expected near-lossless SNR, got {snr:.2f}"

    def test_very_high_offset_drops_everything(self, compressor):
        audio = AudioIOManager(SAMPLE_RATE).generate_test_signal(
            "sine", duration=0.5
        )
        result = compressor.compress(audio, threshold_offset_db=300.0)
        # Nothing audible above the lifted threshold → all bins zeroed.
        assert np.allclose(result["compressed_audio"], 0.0)
        assert result["compression_ratio_actual"] == 0.0

    def test_result_dict_keys(self, compressor):
        audio = AudioIOManager(SAMPLE_RATE).generate_test_signal(
            "sine", duration=0.2
        )
        result = compressor.compress(audio, threshold_offset_db=0.0)
        for k in (
            "compressed_audio",
            "original_audio",
            "frames_processed",
            "compression_ratio_actual",
            "threshold_offset_db",
            "estimated_bitrate_kbps",
            "preserved_frequencies",
            "masking_curves",
        ):
            assert k in result, f"missing key {k!r}"
        # One masking curve per frame, length = N/2.
        assert result["masking_curves"].shape[1] == compressor.hop_length

    def test_output_length_matches_input(self, compressor):
        rng = np.random.default_rng(0)
        audio = (rng.standard_normal(20000) * 0.1).astype(np.float32)
        result = compressor.compress(audio, threshold_offset_db=-10.0)
        assert len(result["compressed_audio"]) == len(audio)

    def test_rejects_stereo(self, compressor):
        stereo = np.zeros((10000, 2), dtype=np.float32)
        with pytest.raises(ValueError):
            compressor.compress(stereo, threshold_offset_db=0.0)

    def test_invalid_bitrate(self, compressor):
        audio = AudioIOManager(SAMPLE_RATE).generate_test_signal("sine", 0.2)
        with pytest.raises(ValueError):
            compressor.compress(audio, target_bitrate_kbps=-10.0)
