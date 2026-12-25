"""Zero-dependency BPM detector using numpy (and Blender's aud for decoding)."""

from __future__ import annotations

import numpy as np


def _parabolic_interpolation(values: np.ndarray, peak_idx: int) -> float:
    """Refine a peak index using parabolic interpolation over neighbors."""
    if peak_idx <= 0 or peak_idx >= len(values) - 1:
        return float(peak_idx)
    left = float(values[peak_idx - 1])
    center = float(values[peak_idx])
    right = float(values[peak_idx + 1])
    denom = left - 2.0 * center + right
    if abs(denom) < 1e-12:
        return float(peak_idx)
    return float(peak_idx) + 0.5 * (left - right) / denom


def _fold_bpm_to_range(bpm: float, min_bpm: float, max_bpm: float) -> float:
    """Fold half-time or double-time BPM estimates into [min_bpm, max_bpm]."""
    if bpm <= 0.0:
        return 120.0
    while bpm < min_bpm:
        bpm *= 2.0
    while bpm > max_bpm:
        bpm *= 0.5
    return bpm


def estimate_bpm_from_samples(
    samples: np.ndarray,
    sample_rate: int,
    min_bpm: float = 60.0,
    max_bpm: float = 200.0,
    frame_size: int = 1024,
    hop_size: int = 256,
) -> tuple[float, float]:
    """Estimate BPM and relative confidence (0..1) from audio samples.

    Uses a half-wave rectified log-energy onset envelope combined with
    autocorrelation over lags corresponding to ``[min_bpm, max_bpm]``.
    """
    arr = np.asarray(samples, dtype=np.float32)
    if arr.ndim == 2:
        arr = arr.mean(axis=1)
    if arr.ndim != 1 or sample_rate <= 0:
        return 120.0, 0.0

    # Need enough audio for at least a few beats.
    if arr.size < max(frame_size * 4, sample_rate * 2):
        return 120.0, 0.0

    peak = float(np.max(np.abs(arr)))
    if peak < 1e-7:
        return 120.0, 0.0
    arr = arr / peak

    # Light first-difference pre-emphasis highlights percussive transients.
    emphasized = np.empty_like(arr)
    emphasized[0] = arr[0]
    emphasized[1:] = arr[1:] - 0.95 * arr[:-1]

    num_frames = 1 + (emphasized.size - frame_size) // hop_size
    if num_frames < 16:
        return 120.0, 0.0

    window = np.hanning(frame_size).astype(np.float32)
    # Build strided frame view without copying the entire signal unnecessarily.
    stride = emphasized.strides[0]
    frames = np.lib.stride_tricks.as_strided(
        emphasized,
        shape=(num_frames, frame_size),
        strides=(hop_size * stride, stride),
    )
    energy = np.sqrt(np.mean((frames * window) ** 2, axis=1) + 1e-12)
    log_energy = np.log1p(100.0 * energy)

    # Half-wave rectified first difference gives a clean onset strength curve.
    onset = np.maximum(0.0, np.diff(log_energy, prepend=log_energy[0]))
    onset_std = float(np.std(onset))
    if onset_std < 1e-7:
        return 120.0, 0.0
    onset = (onset - float(np.mean(onset))) / onset_std

    env_rate = sample_rate / float(hop_size)
    min_lag = max(1, int(np.floor(60.0 * env_rate / max_bpm)))
    max_lag = min(onset.size - 2, int(np.ceil(60.0 * env_rate / min_bpm)))
    if max_lag <= min_lag:
        return 120.0, 0.0

    # FFT-based autocorrelation for speed on long tracks.
    n_fft = 1 << int(np.ceil(np.log2(2 * onset.size)))
    spec = np.fft.rfft(onset, n=n_fft)
    ac = np.fft.irfft(spec * np.conj(spec), n=n_fft)[: max_lag + 2]

    # Normalize by overlap count so longer lags aren't penalized.
    counts = np.maximum(1.0, onset.size - np.arange(ac.size, dtype=np.float32))
    ac = ac / counts

    zero_lag = float(ac[0]) if ac[0] > 1e-9 else 1.0
    window_ac = ac[min_lag : max_lag + 1]
    if window_ac.size == 0:
        return 120.0, 0.0

    # Apply a mild log-Gaussian tempo prior centered around 120 BPM (Ellis 2007)
    # to resolve octave ambiguity where half-time lags (e.g. 60 BPM vs 120 BPM)
    # have nearly identical raw autocorrelation strength.
    lags = np.arange(min_lag, max_lag + 1, dtype=np.float32)
    bpms = 60.0 * env_rate / lags
    log_dist = np.log2(bpms / 120.0)
    prior = np.exp(-0.5 * (log_dist / 0.85) ** 2)
    weighted_ac = np.maximum(0.0, window_ac) * prior

    rel_peak_idx = int(np.argmax(weighted_ac))
    best_lag_idx = min_lag + rel_peak_idx

    # If the half-lag (double BPM) has a nearly equal peak, prefer it so
    # rhythmic grids don't lock onto a 2-beat period (e.g. 70 vs 140 BPM).
    while True:
        half_lag = int(round(best_lag_idx * 0.5))
        if half_lag < min_lag:
            break
        lo = max(min_lag, half_lag - 2)
        hi = min(max_lag, half_lag + 2)
        local_idx = lo + int(np.argmax(ac[lo : hi + 1]))
        if ac[local_idx] >= 0.8 * ac[best_lag_idx]:
            best_lag_idx = local_idx
        else:
            break

    # Refine on the unweighted autocorrelation peak for accurate BPM precision.
    refined_lag = _parabolic_interpolation(ac, best_lag_idx)
    if refined_lag <= 0.0:
        return 120.0, 0.0

    bpm = 60.0 * env_rate / refined_lag
    bpm = _fold_bpm_to_range(bpm, min_bpm, max_bpm)

    confidence = float(np.clip(ac[best_lag_idx] / zero_lag, 0.0, 1.0))
    return round(bpm, 2), round(confidence, 3)


def load_audio_mono(
    filepath: str,
    target_rate: int = 22050,
    max_seconds: float = 120.0,
) -> tuple[np.ndarray, int]:
    """Decode an audio file (including MP3) to mono float32 PCM via Blender's ``aud``."""
    import aud  # type: ignore[import-not-found]

    sound = aud.Sound(filepath)
    if max_seconds > 0.0:
        sound = sound.limit(0.0, float(max_seconds))
    # Resample to a consistent analysis rate without altering the VSE.
    sound = sound.resample(int(target_rate), False)
    data = np.asarray(sound.data(), dtype=np.float32)
    if data.ndim == 2:
        data = data.mean(axis=1)
    return data, int(target_rate)


def detect_bpm_file(
    filepath: str,
    min_bpm: float = 60.0,
    max_bpm: float = 200.0,
    max_seconds: float = 120.0,
) -> tuple[float, float]:
    """Load an MP3/audio file with Blender's ``aud`` and estimate its BPM."""
    samples, sample_rate = load_audio_mono(filepath, max_seconds=max_seconds)
    return estimate_bpm_from_samples(
        samples,
        sample_rate,
        min_bpm=min_bpm,
        max_bpm=max_bpm,
    )
