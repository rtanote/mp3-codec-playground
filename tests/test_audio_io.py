"""Tests for AudioIOManager."""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.audio_io import AudioIOManager


class TestAudioIOManager:
    @pytest.fixture
    def manager(self):
        return AudioIOManager(sample_rate=44100)

    def test_generate_sine_wave(self, manager):
        audio = manager.generate_test_signal("sine", duration=1.0)
        assert audio.shape == (44100,)
        assert np.max(np.abs(audio)) <= 1.0

        # Spectral check — peak should land near 1 kHz.
        spectrum = np.abs(np.fft.rfft(audio))
        freqs = np.fft.rfftfreq(len(audio), d=1.0 / 44100)
        peak_freq = freqs[int(np.argmax(spectrum))]
        assert abs(peak_freq - 1000.0) < 2.0

    def test_generate_multiple_sine(self, manager):
        audio = manager.generate_test_signal("multiple_sine", duration=1.0)
        assert audio.shape == (44100,)

        spectrum = np.abs(np.fft.rfft(audio))
        freqs = np.fft.rfftfreq(len(audio), d=1.0 / 44100)
        # All three target frequencies should be among the loudest bins.
        top_indices = np.argsort(spectrum)[-20:]
        top_freqs = freqs[top_indices]
        for target in (1000.0, 5000.0, 10000.0):
            assert np.any(np.abs(top_freqs - target) < 5.0), (
                f"target {target} Hz missing in top spectrum"
            )

    def test_generate_sweep(self, manager):
        audio = manager.generate_test_signal("sweep", duration=2.0)
        assert audio.shape == (88200,)
        assert np.max(np.abs(audio)) <= 1.0

    def test_generate_noise(self, manager):
        audio = manager.generate_test_signal("noise", duration=1.0)
        assert audio.shape == (44100,)
        assert abs(float(np.mean(audio))) < 0.05

    def test_generate_pink_noise(self, manager):
        audio = manager.generate_test_signal("pink_noise", duration=1.0)
        assert audio.shape == (44100,)
        assert np.max(np.abs(audio)) <= 1.0

    def test_generate_silence(self, manager):
        audio = manager.generate_test_signal("silence", duration=0.5)
        assert audio.shape == (22050,)
        assert np.all(audio == 0)

    def test_invalid_signal_type(self, manager):
        with pytest.raises(ValueError):
            manager.generate_test_signal("not_a_signal", duration=0.1)

    def test_invalid_duration(self, manager):
        with pytest.raises(ValueError):
            manager.generate_test_signal("sine", duration=0.0)

    def test_save_and_load(self, manager, tmp_path):
        original = manager.generate_test_signal("sine", duration=0.1)
        file_path = tmp_path / "test.wav"
        manager.save_audio(original, str(file_path))

        # soundfile + librosa are required for round-tripping.
        librosa = pytest.importorskip("librosa")  # noqa: F841
        loaded, sr = manager.load_audio(str(file_path))
        assert sr == 44100
        assert len(loaded) == len(original)
        # 16-bit PCM quantisation noise is on the order of 1e-4.
        assert np.allclose(loaded, original, atol=2e-4)

    def test_load_missing_file(self, manager):
        with pytest.raises(FileNotFoundError):
            manager.load_audio("/nonexistent/path/file.wav")
