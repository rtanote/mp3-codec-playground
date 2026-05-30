"""Tests for FrequencyTransform."""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.frequency_transform import FrequencyTransform


class TestFrequencyTransform:
    def test_get_window_hann(self):
        w = FrequencyTransform.get_window_function("hann", 512)
        assert w.shape == (512,)
        # Periodic Hann starts at 0 and is positive everywhere else.
        assert w[0] == pytest.approx(0.0, abs=1e-9)
        assert np.all(w >= 0)

    def test_get_window_rectangular(self):
        w = FrequencyTransform.get_window_function("rectangular", 64)
        assert np.allclose(w, 1.0)

    def test_get_window_invalid(self):
        with pytest.raises(ValueError):
            FrequencyTransform.get_window_function("triangle", 64)

    def test_apply_window_shape(self):
        frame = np.ones(256)
        out = FrequencyTransform.apply_window(frame, "hann")
        assert out.shape == frame.shape

    def test_fft_ifft_roundtrip(self):
        rng = np.random.default_rng(0)
        x = rng.standard_normal(1024)
        spectrum = FrequencyTransform.fft_transform(x)
        recovered = FrequencyTransform.ifft_transform(spectrum)
        assert np.allclose(x, recovered, atol=1e-10)

    def test_fft_on_sine_peaks_at_expected_bin(self):
        n = 1024
        k = 50  # bin index of pure sinusoid
        t = np.arange(n)
        x = np.sin(2 * np.pi * k * t / n)
        spectrum = np.abs(FrequencyTransform.fft_transform(x))
        # Expect peaks at bin k and n-k.
        peak_idx = int(np.argmax(spectrum[: n // 2]))
        assert peak_idx == k
