"""Pure Python LFO waveform math engine (no bpy dependency)."""

from __future__ import annotations

import math

SHAPES = ("SINE", "TRIANGLE", "SAWTOOTH", "SQUARE")


def evaluate_normalized_waveform(phase_01: float, shape: str) -> float:
    """Evaluate a waveform at normalized phase in [0, 1) returning [0, 1]."""
    t = phase_01 % 1.0
    if shape == "SINE":
        return 0.5 - 0.5 * math.cos(2.0 * math.pi * t)
    if shape == "TRIANGLE":
        return 2.0 * t if t < 0.5 else 2.0 * (1.0 - t)
    if shape == "SAWTOOTH":
        return t
    if shape == "SQUARE":
        return 1.0 if t < 0.5 else 0.0
    raise ValueError(f"Unsupported LFO shape: {shape!r}")


def evaluate_lfo(
    time_seconds: float,
    bpm: float,
    beat_division: float,
    phase: float,
    shape: str,
    min_value: float,
    max_value: float,
) -> float:
    """Evaluate a BPM-synced LFO mapped between min_value and max_value.

    Parameters
    ----------
    time_seconds:
        Current elapsed time in seconds (e.g. relative to scene.frame_start).
    bpm:
        Tempo in beats per minute (> 0).
    beat_division:
        Number of beats per single LFO cycle (e.g. 0.25 = quarter beat, 1.0 = 1 beat, 4.0 = 1 bar).
    phase:
        Normalized phase offset in cycles (0.0 to 1.0).
    shape:
        One of ``"SINE"``, ``"TRIANGLE"``, ``"SAWTOOTH"``, ``"SQUARE"``.
    min_value:
        Output value when the normalized waveform is 0.0.
    max_value:
        Output value when the normalized waveform is 1.0.
    """
    if bpm <= 0.0 or beat_division <= 0.0:
        return min_value

    cycles_per_second = bpm / (60.0 * beat_division)
    t = (time_seconds * cycles_per_second + phase) % 1.0
    y = evaluate_normalized_waveform(t, shape)
    return min_value + (max_value - min_value) * y


def format_driver_expression(name: str) -> str:
    """Return a safe Blender driver expression calling ``lfo(...)``."""
    escaped = name.replace("\\", "\\\\").replace('"', '\\"')
    return f'lfo("{escaped}")'
