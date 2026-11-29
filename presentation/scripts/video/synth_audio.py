"""Procedural 48kHz stereo ambient tech soundtrack + event-synced telemetry SFX generator."""

from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000

SAMPLE_DURATIONS = [5.0, 5.0, 5.0, 5.0]  # 20.0s sample
FULL_DURATIONS = [38.0, 14.0, 15.0, 14.0, 15.0, 26.0, 27.0, 15.0, 25.0, 26.0, 27.0, 28.0]  # 270.0s


def warm_tone(t: np.ndarray, freq: float, detune: float = 0.0) -> np.ndarray:
    f = freq * (1.0 + detune)
    return (
        0.68 * np.sin(2 * np.pi * f * t)
        + 0.22 * np.sin(2 * np.pi * (2.0 * f) * t)
        + 0.10 * np.sin(2 * np.pi * (3.0 * f) * t)
    )


def add_chime(buf_l: np.ndarray, buf_r: np.ndarray, t_sec: float, freqs: list[float], amp: float = 0.11) -> None:
    start = int(t_sec * SR)
    dur_s = 1.15
    length = int(dur_s * SR)
    if start < 0 or start >= len(buf_l):
        return
    end = min(len(buf_l), start + length)
    n = end - start
    lt = np.arange(n, dtype=np.float64) / SR
    env = (1.0 - np.exp(-lt * 85.0)) * np.exp(-lt * 4.2)
    sig_l = np.zeros(n, dtype=np.float64)
    sig_r = np.zeros(n, dtype=np.float64)
    for idx, f in enumerate(freqs):
        delay_s = idx * 0.055
        mask = lt >= delay_s
        t_sub = lt[mask] - delay_s
        e_sub = (1.0 - np.exp(-t_sub * 95.0)) * np.exp(-t_sub * 4.6)
        tone = np.sin(2 * np.pi * f * t_sub) + 0.25 * np.sin(2 * np.pi * 2.0 * f * t_sub)
        pan_l = 0.72 if idx % 2 == 0 else 0.48
        pan_r = 0.48 if idx % 2 == 0 else 0.72
        sig_l[mask] += amp * pan_l * tone * e_sub
        sig_r[mask] += amp * pan_r * tone * e_sub
    _ = env
    buf_l[start:end] += sig_l
    buf_r[start:end] += sig_r


def add_soft_tick(buf_l: np.ndarray, buf_r: np.ndarray, t_sec: float, freq: float = 1320.0, amp: float = 0.035) -> None:
    start = int(t_sec * SR)
    n = int(0.065 * SR)
    if start < 0 or start + n >= len(buf_l):
        return
    lt = np.arange(n, dtype=np.float64) / SR
    env = np.exp(-lt * 75.0)
    sig = amp * np.sin(2 * np.pi * freq * lt) * env
    buf_l[start : start + n] += sig * 0.85
    buf_r[start : start + n] += sig * 1.0


def generate_audio(mode: str, out_wav: Path) -> None:
    durs = SAMPLE_DURATIONS if mode == "sample" else FULL_DURATIONS
    total_sec = float(sum(durs))
    total_samples = int(total_sec * SR)

    left = np.zeros(total_samples, dtype=np.float64)
    right = np.zeros(total_samples, dtype=np.float64)

    # 4-chord warm ambient progression (8 seconds per chord)
    chords = [
        [130.81, 196.00, 246.94, 293.66],  # Cmaj9
        [110.00, 164.81, 220.00, 261.63],  # Am7
        [87.31, 130.81, 174.61, 220.00],   # Fmaj7
        [98.00, 146.83, 196.00, 293.66],   # G6sus4
    ]
    chord_len_sec = 5.0 if mode == "sample" else 8.0
    chord_samples = int(chord_len_sec * SR)

    pos = 0
    c_idx = 0
    while pos < total_samples:
        end = min(total_samples, pos + chord_samples)
        n = end - pos
        lt = np.arange(n, dtype=np.float64) / SR
        fade = np.ones(n, dtype=np.float64)
        xf = min(int(0.45 * SR), n // 3)
        if xf > 0:
            fade[:xf] = np.linspace(0.0, 1.0, xf)
            fade[-xf:] = np.linspace(1.0, 0.0, xf)

        freqs = chords[c_idx % len(chords)]
        seg_l = np.zeros(n, dtype=np.float64)
        seg_r = np.zeros(n, dtype=np.float64)
        for f in freqs:
            seg_l += 0.032 * warm_tone(lt, f, detune=-0.0018)
            seg_r += 0.032 * warm_tone(lt, f, detune=+0.0018)

        # Gentle futuristic pulse (2 Hz soft sub-rhythm)
        pulse = 0.5 + 0.5 * np.sin(2 * np.pi * 2.0 * lt - np.pi / 2)
        sub = 0.028 * np.sin(2 * np.pi * (freqs[0] * 0.5) * lt) * (pulse**2)

        left[pos:end] += (seg_l + sub) * fade
        right[pos:end] += (seg_r + sub) * fade
        pos += chord_samples
        c_idx += 1

    # Add crisp chapter unlock chimes & subtle telemetry ticks per chapter
    t_cursor = 0.0
    for idx, dur in enumerate(durs):
        if idx == 0:
            add_chime(left, right, 0.12, [523.25, 659.25, 783.99], amp=0.085)
        else:
            # Task transition harmonic chime
            add_chime(left, right, t_cursor + 0.05, [587.33, 880.00], amp=0.095)

        # 3 subtle tool-call telemetry ticks inside each chapter
        for frac, tfreq in [(0.22, 1174.66), (0.48, 1318.51), (0.74, 1567.98)]:
            add_soft_tick(left, right, t_cursor + dur * frac, freq=tfreq, amp=0.032)

        t_cursor += dur

    # Final resolution chord near the end
    add_chime(left, right, max(0.5, total_sec - 1.8), [523.25, 659.25, 783.99, 1046.50], amp=0.09)

    # Global smooth fade-in (0.6s) and fade-out (1.4s)
    fi = min(int(0.6 * SR), total_samples // 4)
    fo = min(int(1.4 * SR), total_samples // 4)
    left[:fi] *= np.linspace(0.0, 1.0, fi)
    right[:fi] *= np.linspace(0.0, 1.0, fi)
    left[-fo:] *= np.linspace(1.0, 0.0, fo)
    right[-fo:] *= np.linspace(1.0, 0.0, fo)

    # Soft limiter & 16-bit PCM interleaving
    stereo = np.stack([left, right], axis=1)
    peak = np.max(np.abs(stereo))
    if peak > 0.85:
        stereo = stereo * (0.85 / peak)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Synthesized {mode} audio -> {out_wav} ({total_sec:.1f}s)")


if __name__ == "__main__":
    mode_arg = sys.argv[1] if len(sys.argv) > 1 else "sample"
    out_arg = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("sample_audio.wav")
    generate_audio(mode_arg, out_arg)
