"""Shared DSP for the audio generators (spec 18). Run generators with `audio-python`.

Everything works on float32 numpy arrays at SR. Mono = shape (n,), stereo = (n, 2).
Deterministic: pass an np.random.Generator (rng) wherever randomness is used.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 44100


# --- basics -------------------------------------------------------------------------
def n(seconds: float) -> int:
    return max(1, int(round(seconds * SR)))


def t_axis(length: int) -> np.ndarray:
    return np.arange(length, dtype=np.float64) / SR


def db(x: float) -> float:
    return 10 ** (x / 20.0)


def midi_hz(note: float) -> float:
    return 440.0 * 2 ** ((note - 69) / 12.0)


NOTE_NAMES = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6,
              "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def note(name: str) -> int:
    """'A3' -> midi 57, 'C#4' -> 61."""
    pitch, octave = name[:-1], int(name[-1])
    return 12 * (octave + 1) + NOTE_NAMES[pitch]


def as_freq(freq, length: int) -> np.ndarray:
    f = np.asarray(freq, dtype=np.float64)
    return np.full(length, float(f)) if f.ndim == 0 else f[:length]


def glide(f0: float, f1: float, length: int, curve: float = 1.0) -> np.ndarray:
    """Pitch array from f0 to f1 (exponential in pitch; curve>1 = slow start)."""
    k = np.linspace(0.0, 1.0, length) ** curve
    return f0 * (f1 / f0) ** k


def phase(freq, length: int) -> np.ndarray:
    return np.cumsum(as_freq(freq, length) / SR)


# --- oscillators ----------------------------------------------------------------------
def sine(freq, length: int, ph: float = 0.0) -> np.ndarray:
    return np.sin(2 * np.pi * (phase(freq, length) + ph)).astype(np.float32)


def triangle(freq, length: int) -> np.ndarray:
    p = phase(freq, length) % 1.0
    return (4 * np.abs(p - 0.5) - 1).astype(np.float32)


def _polyblep(p: np.ndarray, dt: np.ndarray) -> np.ndarray:
    out = np.zeros_like(p)
    m = p < dt
    x = p[m] / dt[m]
    out[m] = x + x - x * x - 1
    m2 = p > 1 - dt
    x = (p[m2] - 1) / dt[m2]
    out[m2] = x * x + x + x + 1
    return out


def saw(freq, length: int, ph: float = 0.0) -> np.ndarray:
    """Band-limited (polyBLEP) sawtooth."""
    f = as_freq(freq, length)
    dt = np.clip(f / SR, 1e-9, 0.5)
    p = (np.cumsum(dt) + ph) % 1.0
    return (2 * p - 1 - _polyblep(p, dt)).astype(np.float32)


def square(freq, length: int, width: float = 0.5) -> np.ndarray:
    f = as_freq(freq, length)
    dt = np.clip(f / SR, 1e-9, 0.5)
    p = np.cumsum(dt) % 1.0
    p2 = (p + 1 - width) % 1.0
    s = np.where(p < width, 1.0, -1.0) + _polyblep(p, dt) - _polyblep(p2, dt)
    return s.astype(np.float32)


def supersaw(freq, length: int, voices: int = 7, detune_cents: float = 18.0, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(0)
    f = as_freq(freq, length)
    out = np.zeros(length, dtype=np.float32)
    for i in range(voices):
        c = (i - (voices - 1) / 2) / max((voices - 1) / 2, 1) * detune_cents
        out += saw(f * 2 ** (c / 1200), length, ph=rng.random())
    return out / math.sqrt(voices)


def fm(carrier, length: int, ratio: float = 2.0, index=2.0) -> np.ndarray:
    """2-operator FM. `index` may be an array (envelope) for evolving brightness."""
    f = as_freq(carrier, length)
    mod = np.sin(2 * np.pi * phase(f * ratio, length))
    idx = np.asarray(index, dtype=np.float64)
    return np.sin(2 * np.pi * phase(f, length) + idx * mod).astype(np.float32)


def noise(length: int, rng, color: str = "white") -> np.ndarray:
    w = rng.standard_normal(length).astype(np.float32)
    if color == "white":
        return w * 0.5
    if color == "pink":
        b, a = [0.049922035, -0.095993537, 0.050612699, -0.004408786], [1, -2.494956002, 2.017265875, -0.522189400]
        return (signal.lfilter(b, a, w) * 2.0).astype(np.float32)
    if color == "brown":
        x = np.cumsum(w)
        x -= signal.lfilter([1], [1, -0.995], np.r_[0, np.diff(x)]).cumsum() * 0
        x = signal.lfilter([1, -1], [1, -0.999], x)
        return (x / (np.max(np.abs(x)) + 1e-9) * 0.5).astype(np.float32)
    raise ValueError(color)


# --- envelopes ------------------------------------------------------------------------
def adsr(length: int, a: float = 0.005, d: float = 0.1, s: float = 0.7, r: float = 0.2, gate: float | None = None) -> np.ndarray:
    """ADSR over `length` samples; the release starts at `gate` seconds (default: length - r)."""
    env = np.zeros(length, dtype=np.float32)
    gate_n = n(gate) if gate is not None else max(length - n(r), 1)
    an, dn = n(a), n(d)
    idx = np.arange(length)
    env = np.where(idx < an, idx / max(an, 1), env)
    dec = (idx >= an) & (idx < an + dn)
    env = np.where(dec, 1 - (1 - s) * (idx - an) / max(dn, 1), env)
    env = np.where((idx >= an + dn) & (idx < gate_n), s, env)
    level_at_gate = float(env[min(gate_n, length - 1) - 1]) if gate_n > 0 else s
    rel = idx >= gate_n
    env = np.where(rel, level_at_gate * np.exp(-(idx - gate_n) / max(n(r) / 5.0, 1)), env)
    return env.astype(np.float32)


def exp_env(length: int, decay: float, attack: float = 0.0) -> np.ndarray:
    """Instant (or `attack`-second) rise, exponential decay with time constant `decay` seconds."""
    t = t_axis(length)
    e = np.exp(-t / max(decay, 1e-5))
    if attack > 0:
        e *= np.clip(t / attack, 0, 1)
    return e.astype(np.float32)


# --- filters --------------------------------------------------------------------------
def _sos(kind: str, cutoff, order: int = 2):
    nyq = SR / 2
    if kind == "bandpass":
        lo, hi = cutoff
        return signal.butter(order, [max(lo, 10) / nyq, min(hi, nyq * 0.99) / nyq], btype="bandpass", output="sos")
    return signal.butter(order, min(max(cutoff, 10), nyq * 0.99) / nyq, btype=kind, output="sos")


def lowpass(x: np.ndarray, cutoff: float, order: int = 2) -> np.ndarray:
    return signal.sosfilt(_sos("lowpass", cutoff, order), x, axis=0).astype(np.float32)


def highpass(x: np.ndarray, cutoff: float, order: int = 2) -> np.ndarray:
    return signal.sosfilt(_sos("highpass", cutoff, order), x, axis=0).astype(np.float32)


def bandpass(x: np.ndarray, lo: float, hi: float, order: int = 2) -> np.ndarray:
    return signal.sosfilt(_sos("bandpass", (lo, hi), order), x, axis=0).astype(np.float32)


def sweep_lowpass(x: np.ndarray, cutoff, resonance: float = 0.7, block: int = 128) -> np.ndarray:
    """Time-varying resonant low-pass (state-variable filter run per block).
    cutoff: scalar or array (Hz) per sample. resonance 0.5 (soft) .. 0.98 (squelchy)."""
    length = len(x)
    c = as_freq(cutoff, length)
    out = np.empty(length, dtype=np.float64)
    low = band = 0.0
    q = 1.0 - min(max(resonance, 0.0), 0.99)
    xs = x.astype(np.float64)
    for s in range(0, length, block):
        e = min(s + block, length)
        f = 2 * math.sin(math.pi * min(float(c[s]), SR * 0.24) / SR)
        for i in range(s, e):
            low += f * band
            high = xs[i] - low - q * band
            band += f * high
            out[i] = low
    return out.astype(np.float32)


# --- dynamics & effects ---------------------------------------------------------------
def drive(x: np.ndarray, amount: float = 2.0) -> np.ndarray:
    return (np.tanh(x * amount) / math.tanh(amount)).astype(np.float32)


def normalize(x: np.ndarray, peak_db: float = -1.0) -> np.ndarray:
    m = float(np.max(np.abs(x))) or 1.0
    return (x / m * db(peak_db)).astype(np.float32)


def limit(x: np.ndarray, ceiling_db: float = -1.0, pre_gain_db: float = 0.0) -> np.ndarray:
    """Soft limiter: gain, tanh knee, then hard ceiling."""
    c = db(ceiling_db)
    y = np.tanh(x * db(pre_gain_db) / c) * c
    return y.astype(np.float32)


def to_stereo(x: np.ndarray, pan: float = 0.0) -> np.ndarray:
    """Equal-power pan, -1 left .. +1 right."""
    if x.ndim == 2:
        return x
    a = (pan + 1) * math.pi / 4
    return np.stack([x * math.cos(a), x * math.sin(a)], axis=1).astype(np.float32)


def impulse_response(seconds: float, rng, damping: float = 6000.0, predelay: float = 0.01,
                     stereo: bool = True, early: int = 8) -> np.ndarray:
    """Synthetic room/hall IR: early reflections + exponentially decaying, darkening noise tail."""
    length = n(seconds + predelay)
    chans = []
    for _ in range(2 if stereo else 1):
        tail = rng.standard_normal(length) * np.exp(-t_axis(length) * (6.9 / max(seconds, 0.05)))
        tail = signal.sosfilt(_sos("lowpass", damping, 1), tail)
        tail[: n(predelay)] = 0
        for _k in range(early):
            i = n(predelay) + int(rng.integers(0, n(min(0.08, seconds * 0.5))))
            if i < length:
                tail[i] += rng.uniform(0.3, 0.8) * rng.choice([-1, 1])
        chans.append(tail / (np.sqrt(np.sum(tail ** 2)) + 1e-9))
    ir = np.stack(chans, axis=1) if stereo else chans[0]
    return ir.astype(np.float32)


def reverb(x: np.ndarray, ir: np.ndarray, wet: float = 0.25, dry: float = 1.0) -> np.ndarray:
    """Convolution reverb. Mono in + stereo IR -> stereo out. Output length = len(x) (tail truncated)."""
    if ir.ndim == 2 and x.ndim == 1:
        w = np.stack([signal.fftconvolve(x, ir[:, c])[: len(x)] for c in range(2)], axis=1)
        d = to_stereo(x)
    elif ir.ndim == 2:
        w = np.stack([signal.fftconvolve(x[:, c], ir[:, c])[: len(x)] for c in range(2)], axis=1)
        d = x
    else:
        w = signal.fftconvolve(x, ir, axes=0)[: len(x)] if x.ndim == 1 else np.stack(
            [signal.fftconvolve(x[:, c], ir)[: len(x)] for c in range(2)], axis=1)
        d = x
    return (d * dry + w * wet).astype(np.float32)


def delay(x: np.ndarray, seconds: float, feedback: float = 0.35, wet: float = 0.3, taps: int = 8,
          damping: float = 5000.0, pingpong: bool = False) -> np.ndarray:
    """Feedback delay built from decaying, progressively darker shifted copies."""
    d = n(seconds)
    y = x.astype(np.float32).copy()
    echo = x.astype(np.float32)
    for k in range(1, taps + 1):
        echo = lowpass(echo, damping, 1) * feedback
        shifted = np.zeros_like(x, dtype=np.float32)
        if d * k < len(x):
            shifted[d * k:] = echo[: len(x) - d * k]
        if pingpong and shifted.ndim == 2:
            shifted = shifted[:, ::-1] if k % 2 else shifted
        y = y + shifted * (wet / feedback if k == 1 else wet / feedback)
    return y.astype(np.float32)


def duck(x: np.ndarray, trigger_times: list[float], depth: float = 0.6, release: float = 0.18) -> np.ndarray:
    """Sidechain-style pumping: gain dips at each trigger time and recovers."""
    g = np.ones(len(x), dtype=np.float32)
    rel = exp_env(n(release * 4), release)
    for tt in trigger_times:
        i = n(tt)
        if i >= len(x):
            continue
        seg = 1 - depth * rel[: len(x) - i]
        g[i: i + len(seg)] = np.minimum(g[i: i + len(seg)], seg)
    return (x * (g[:, None] if x.ndim == 2 else g)).astype(np.float32)


# --- assembly ---------------------------------------------------------------------------
def place(buf: np.ndarray, x: np.ndarray, at_seconds: float, gain: float = 1.0) -> None:
    """Add x into buf at time (in place). Mono into stereo is centred."""
    i = n(at_seconds) if at_seconds > 0 else 0
    if i >= len(buf):
        return
    seg = x[: len(buf) - i] * gain
    if buf.ndim == 2 and seg.ndim == 1:
        seg = to_stereo(seg)
    buf[i: i + len(seg)] += seg


def mix(*tracks: np.ndarray) -> np.ndarray:
    length = max(len(t) for t in tracks)
    stereo = any(t.ndim == 2 for t in tracks)
    out = np.zeros((length, 2) if stereo else length, dtype=np.float32)
    for t in tracks:
        place(out, t, 0.0)
    return out


def loop_crossfade(x: np.ndarray, fade_seconds: float) -> np.ndarray:
    """Make x loop seamlessly: crossfade its tail into its head and drop the tail."""
    f = n(fade_seconds)
    head, body, tail = x[:f], x[f: len(x) - f], x[len(x) - f:]
    ramp = np.linspace(0, 1, f, dtype=np.float32)
    if x.ndim == 2:
        ramp = ramp[:, None]
    blended = tail * (1 - ramp) + head * ramp
    return np.concatenate([blended, body]).astype(np.float32)


# --- writers ------------------------------------------------------------------------------
def write_wav(path: str | Path, x: np.ndarray, peak_db: float | None = -1.0) -> None:
    y = normalize(x, peak_db) if peak_db is not None else np.clip(x, -1, 1)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), y, SR, subtype="PCM_16")


def write_ogg(path: str | Path, x: np.ndarray, peak_db: float | None = -1.0) -> None:
    y = normalize(x, peak_db) if peak_db is not None else np.clip(x, -1, 1)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    # Written in 1 s chunks: libsndfile's Vorbis encoder segfaults on a single multi-minute write.
    y = y.astype(np.float32)
    with sf.SoundFile(str(path), "w", SR, 1 if y.ndim == 1 else y.shape[1], format="OGG", subtype="VORBIS") as f:
        for i in range(0, len(y), SR):
            f.write(y[i:i + SR])
