"""Vocal/stem analysis engine. Pure numpy. Produces explainable metrics + flags.

IMPORTANT FRAMING: the usability score measures how *clean/usable* a take is,
NOT how good the performance is. No metric here hears phrasing, emotion, or vibe.
Use the score to throw out broken takes; pick the performance yourself.
"""
import numpy as np

FRAME = 2048
HOP = 1024
EPS = 1e-12


def _frame(x: np.ndarray):
    if len(x) < FRAME:
        pad = np.zeros(FRAME, dtype=np.float64)
        pad[: len(x)] = x
        return pad[None, :]
    n = 1 + (len(x) - FRAME) // HOP
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(n)[:, None]
    return x[idx]


def _spectrum(frames: np.ndarray, sr: int):
    win = np.hanning(frames.shape[1])
    spec = np.abs(np.fft.rfft(frames * win, axis=1))
    freqs = np.fft.rfftfreq(frames.shape[1], 1.0 / sr)
    return spec, freqs


def analyze(mono: np.ndarray, sr: int) -> dict:
    """Return metrics + usability score + human-readable flags for one signal."""
    n = len(mono)
    duration = n / sr if sr else 0.0
    if n == 0 or float(np.max(np.abs(mono))) < EPS:
        return {
            "duration_s": round(duration, 2),
            "score": 0,
            "flags": ["empty / silent file"],
            "metrics": {"peak_db": -120.0, "rms_db": -120.0, "clip_ratio": 0.0,
                        "silence_ratio": 1.0, "snr_db": 0.0, "dyn_range_db": 0.0,
                        "centroid_hz": 0.0, "low_freq_ratio": 0.0, "dc_offset": 0.0},
            "suggestions": [],
        }

    peak = float(np.max(np.abs(mono)))
    rms = float(np.sqrt(np.mean(mono ** 2) + EPS))
    peak_db = 20 * np.log10(peak + EPS)
    rms_db = 20 * np.log10(rms + EPS)
    clip_ratio = float(np.mean(np.abs(mono) >= 0.99))
    dc_offset = float(np.mean(mono))

    frames = _frame(mono)
    frame_rms = np.sqrt(np.mean(frames ** 2, axis=1) + EPS)
    frame_db = 20 * np.log10(frame_rms + EPS)

    active_thresh = max(rms_db - 25, -60)
    silent = frame_db < active_thresh
    silence_ratio = float(np.mean(silent))
    voiced = frame_db[~silent]

    order = np.sort(frame_db)
    k = max(1, len(order) // 10)
    noise_floor_db = float(np.mean(order[:k]))
    snr_db = float(rms_db - noise_floor_db)
    dyn_range_db = float(np.std(voiced)) if len(voiced) > 1 else 0.0

    spec, freqs = _spectrum(frames, sr)
    mag = spec.sum(axis=1) + EPS
    cent_per_frame = (spec * freqs[None, :]).sum(axis=1) / mag
    energy = (spec ** 2).sum(axis=1) + EPS
    centroid_hz = float(np.average(cent_per_frame, weights=energy))

    power = spec ** 2
    total_pow = power.sum() + EPS
    low_freq_ratio = float(power[:, freqs < 200].sum() / total_pow)

    # ---- usability scoring (technical cleanliness, NOT performance) ----
    score = 100.0
    flags = []
    if clip_ratio > 0.0:
        pen = min(40, 8 + clip_ratio * 4000)
        score -= pen
        flags.append(f"clipping ({clip_ratio * 100:.2f}% of samples at ceiling)")
    if rms_db < -32:
        score -= min(25, (-32 - rms_db) * 1.5)
        flags.append(f"low level (avg {rms_db:.1f} dBFS)")
    if peak_db > -0.3 and clip_ratio == 0.0:
        flags.append("hot peaks (near 0 dBFS, watch headroom)")
    if snr_db < 18:
        score -= min(25, (18 - snr_db) * 1.5)
        flags.append(f"noisy (SNR ~{snr_db:.0f} dB)")
    if silence_ratio > 0.6:
        score -= min(20, (silence_ratio - 0.6) * 60)
        flags.append(f"mostly silent ({silence_ratio * 100:.0f}% empty)")
    if duration < 1.0:
        score -= 15
        flags.append(f"very short ({duration:.1f}s)")
    if abs(dc_offset) > 0.01:
        score -= 5
        flags.append("DC offset present")
    score = int(max(0, min(100, round(score))))

    # ---- text-based EQ / compression suggestions (not applied in v0) ----
    suggestions = []
    if centroid_hz and centroid_hz < 1400:
        suggestions.append("dark tone -> try +2-3 dB high shelf ~8 kHz")
    elif centroid_hz > 4200:
        suggestions.append("bright/harsh -> consider -2 dB around 6-8 kHz")
    if dyn_range_db > 6.5:
        suggestions.append("uneven level -> compression ~3:1, 3-5 dB GR")
    if low_freq_ratio > 0.35:
        suggestions.append("low-end rumble -> high-pass ~80-100 Hz")
    if snr_db < 18:
        suggestions.append("audible noise floor -> gentle denoise before mix")

    return {
        "duration_s": round(duration, 2),
        "score": score,
        "flags": flags,
        "metrics": {
            "peak_db": round(peak_db, 1),
            "rms_db": round(rms_db, 1),
            "clip_ratio": round(clip_ratio, 5),
            "silence_ratio": round(silence_ratio, 3),
            "snr_db": round(snr_db, 1),
            "dyn_range_db": round(dyn_range_db, 1),
            "centroid_hz": round(centroid_hz, 0),
            "low_freq_ratio": round(low_freq_ratio, 3),
            "dc_offset": round(dc_offset, 4),
        },
        "suggestions": suggestions,
    }
