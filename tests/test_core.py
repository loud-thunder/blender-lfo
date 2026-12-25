"""Unit tests for pure-Python math_engine and numpy bpm detector."""

from __future__ import annotations

import math
import unittest

import numpy as np

import bpm
import math_engine


def make_click_track(
    target_bpm: float,
    duration_seconds: float = 12.0,
    sample_rate: int = 22050,
) -> np.ndarray:
    """Generate a synthetic percussive click track at an exact BPM."""
    total_samples = int(duration_seconds * sample_rate)
    signal = np.zeros(total_samples, dtype=np.float32)
    beat_interval = 60.0 / target_bpm
    click_len = int(0.04 * sample_rate)
    t_click = np.arange(click_len, dtype=np.float32) / sample_rate
    # Exponentially decaying low-mid thump resembling a kick drum.
    click = np.sin(2.0 * math.pi * 110.0 * t_click) * np.exp(-t_click * 60.0)

    beat = 0
    while True:
        start = int(round(beat * beat_interval * sample_rate))
        if start >= total_samples:
            break
        end = min(total_samples, start + click_len)
        signal[start:end] += click[: end - start]
        beat += 1

    return signal


class TestMathEngine(unittest.TestCase):
    def test_sine_key_points(self):
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.0, "SINE"), 0.0, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.25, "SINE"), 0.5, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.5, "SINE"), 1.0, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.75, "SINE"), 0.5, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(1.0, "SINE"), 0.0, places=6)

    def test_triangle_key_points(self):
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.0, "TRIANGLE"), 0.0, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.25, "TRIANGLE"), 0.5, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.5, "TRIANGLE"), 1.0, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.75, "TRIANGLE"), 0.5, places=6)

    def test_sawtooth_key_points(self):
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.0, "SAWTOOTH"), 0.0, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.25, "SAWTOOTH"), 0.25, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.5, "SAWTOOTH"), 0.5, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.75, "SAWTOOTH"), 0.75, places=6)

    def test_square_key_points(self):
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.0, "SQUARE"), 1.0, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.49, "SQUARE"), 1.0, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.5, "SQUARE"), 0.0, places=6)
        self.assertAlmostEqual(math_engine.evaluate_normalized_waveform(0.99, "SQUARE"), 0.0, places=6)

    def test_evaluate_lfo_scaling_and_timing(self):
        # At 120 BPM, 1 beat = 0.5s. With beat_division=1.0, t=0.25s => phase 0.5 => peak.
        val = math_engine.evaluate_lfo(
            time_seconds=0.25,
            bpm=120.0,
            beat_division=1.0,
            phase=0.0,
            shape="SINE",
            min_value=-2.0,
            max_value=6.0,
        )
        self.assertAlmostEqual(val, 6.0, places=6)

        # With beat_division=2.0 (1.0s per cycle), t=0.25s => phase 0.25 => midpoint.
        val_div2 = math_engine.evaluate_lfo(
            time_seconds=0.25,
            bpm=120.0,
            beat_division=2.0,
            phase=0.0,
            shape="TRIANGLE",
            min_value=10.0,
            max_value=20.0,
        )
        self.assertAlmostEqual(val_div2, 15.0, places=6)

        # Inverted range (min > max) and phase offset.
        val_inv = math_engine.evaluate_lfo(
            time_seconds=0.0,
            bpm=120.0,
            beat_division=1.0,
            phase=0.5,
            shape="SINE",
            min_value=10.0,
            max_value=0.0,
        )
        self.assertAlmostEqual(val_inv, 0.0, places=6)

    def test_format_driver_expression(self):
        self.assertEqual(math_engine.format_driver_expression("kick"), 'lfo("kick")')
        self.assertEqual(math_engine.format_driver_expression('a"b'), 'lfo("a\\"b")')

    def test_invalid_shape_raises(self):
        with self.assertRaises(ValueError):
            math_engine.evaluate_normalized_waveform(0.0, "INVALID")


class TestBPMDetector(unittest.TestCase):
    def test_detects_synthetic_tempos(self):
        for target_bpm in (90.0, 120.0, 140.0):
            samples = make_click_track(target_bpm, duration_seconds=12.0, sample_rate=22050)
            detected, confidence = bpm.estimate_bpm_from_samples(samples, 22050)
            self.assertAlmostEqual(
                detected,
                target_bpm,
                delta=1.5,
                msg=f"Expected ~{target_bpm} BPM, got {detected} BPM (conf={confidence})",
            )
            self.assertGreater(confidence, 0.1)

    def test_silence_returns_zero_confidence(self):
        silence = np.zeros(22050 * 4, dtype=np.float32)
        detected, confidence = bpm.estimate_bpm_from_samples(silence, 22050)
        self.assertEqual(confidence, 0.0)
        self.assertEqual(detected, 120.0)


if __name__ == "__main__":
    unittest.main()
