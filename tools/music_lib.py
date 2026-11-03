"""Music toolkit for tools/gen_music.py (spec 18): theory, instruments, a beat sequencer and the mixdown.

Built on tools/audio_dsp.py. Everything is numpy-vectorised; the only Python loops are per note,
per block (64-256 samples) for time-varying filters, or per trigger.

Conventions
- Time is in beats (quarter notes) from the start of the song; 4/4 throughout.
- Notes are tuples (beat, midi_pitch, length_beats, velocity).
- Instruments return float32 mono (n,) or stereo (n, 2) arrays, peak about 1 at velocity 1.
  Per-note instruments are cached by their arguments, so a repeated note costs nothing.
"""
from __future__ import annotations

import itertools
import math
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d

import audio_dsp as D

SR = D.SR
PC = D.NOTE_NAMES

# ======================================================================================
# theory
# ======================================================================================
QUALITIES = {
    "": [0, 4, 7], "m": [0, 3, 7], "5": [0, 7], "dim": [0, 3, 6], "aug": [0, 4, 8],
    "7": [0, 4, 7, 10], "m7": [0, 3, 7, 10], "maj7": [0, 4, 7, 11], "m7b5": [0, 3, 6, 10],
    "6": [0, 4, 7, 9], "m6": [0, 3, 7, 9], "9": [0, 4, 7, 10, 14], "m9": [0, 3, 7, 10, 14],
    "maj9": [0, 4, 7, 11, 14], "add9": [0, 4, 7, 14], "madd9": [0, 3, 7, 14], "sus2": [0, 2, 7],
    "sus4": [0, 5, 7], "7sus4": [0, 5, 7, 10], "m11": [0, 3, 7, 10, 14, 17], "maj7#11": [0, 4, 7, 11, 18],
    "6/9": [0, 4, 7, 9, 14], "mmaj7": [0, 3, 7, 11],
}


def parse_chord(sym: str):
    """'F#m7/C#' -> (root_pc, [pitch classes], bass_pc)."""
    root = sym[0]
    i = 1
    if len(sym) > 1 and sym[1] in "#b":
        root += sym[1]
        i = 2
    rest = sym[i:]
    bass = None
    if "/" in rest and not rest.startswith("6/9"):
        rest, b = rest.split("/")
        bass = PC[b]
    elif rest.count("/") == 2:  # 6/9/X
        q, x, b = rest.split("/")
        rest, bass = q + "/" + x, PC[b]
    r = PC[root]
    pcs = [(r + iv) % 12 for iv in QUALITIES[rest]]
    return r, pcs, (r if bass is None else bass)


def voice_chord(sym: str, prev=None, lo: int = 55, hi: int = 79, size: int = 4, center: float = 66.0,
                max_span: int = 19) -> list[int]:
    """Close-ish voicing of `sym` in [lo, hi] with `size` notes, voice-led from `prev` (min total motion)."""
    r, pcs, _ = parse_chord(sym)
    pcs = list(dict.fromkeys(pcs))
    fifth = (r + 7) % 12
    while len(pcs) > size and fifth in pcs:
        pcs.remove(fifth)
    while len(pcs) > size and r in pcs:
        pcs.remove(r)
    pcs = pcs[:size]
    while len(pcs) < size:  # double root, then fifth
        pcs.append(r if pcs.count(r) <= pcs.count(fifth) or fifth not in pcs else fifth)
    options = [[m for m in range(lo, hi + 1) if m % 12 == pc] for pc in pcs]
    best, best_cost = None, 1e9
    for combo in itertools.product(*options):
        s = sorted(combo)
        if len(set(s)) < len(s) or s[-1] - s[0] > max_span:
            continue
        cost = 0.0
        if prev is not None and len(prev) == len(s):
            cost += sum(abs(a - b) for a, b in zip(s, sorted(prev)))
            cost += 0.15 * abs(np.mean(s) - center)
        else:
            cost += abs(np.mean(s) - center) * 2
        for a, b in zip(s, s[1:]):
            if b - a <= 2 and a < 60:
                cost += 4  # mud in the low register
            if b - a == 1:
                cost += 1.5
        if cost < best_cost:
            best, best_cost = s, cost
    return best if best is not None else sorted(m[0] for m in options)


def bass_pitch(sym: str, lo: int = 28) -> int:
    """Bass note (slash bass or root) in the octave [lo, lo+11]."""
    _, _, b = parse_chord(sym)
    return lo + ((b - lo) % 12)


class Timeline:
    """Chord timeline: list of (beat, beats, symbol)."""

    def __init__(self):
        self.events: list[tuple[float, float, str]] = []

    def add_bars(self, bars, start_bar: int | None = None) -> "Timeline":
        """bars: list of 'Am' (whole bar), 'Am|G' (split evenly) or [('Am', 3), ('G', 1)]."""
        b = start_bar * 4 if start_bar is not None else (self.events[-1][0] + self.events[-1][1] if self.events else 0)
        for item in bars:
            if isinstance(item, str) and "|" in item:
                parts = item.split("|")
                item = [(p, 4 / len(parts)) for p in parts]
            if isinstance(item, str):
                item = [(item, 4)]
            for sym, beats in item:
                self.events.append((b, beats, sym))
                b += beats
        return self

    def at(self, beat: float) -> str:
        for b, l, s in self.events:
            if b <= beat + 1e-6 < b + l:
                return s
        return self.events[-1][2]

    def between(self, b0: float, b1: float):
        return [(b, l, s) for b, l, s in self.events if b < b1 - 1e-6 and b + l > b0 + 1e-6]


def motif(m, tonic: int, start: float, vel: float = 0.9, stretch: float = 1.0, legato: float = 0.92,
          transpose: int = 0, mapping=None):
    """Motif [(semitones|None, beats), ...] -> notes starting at `start`. `mapping` remaps intervals
    (e.g. major -> minor). Returns (notes, end_beat)."""
    out, t = [], start
    for iv, beats in m:
        d = beats * stretch
        if iv is not None:
            if mapping:
                iv = mapping(iv)
            out.append((t, tonic + iv + transpose, d * legato, vel))
        t += d
    return out, t


def to_minor(iv: int) -> int:
    o, pc = divmod(iv, 12)
    return o * 12 + {4: 3, 9: 8, 11: 10}.get(pc, pc)


# ======================================================================================
# filters
# ======================================================================================
def _biquad(kind: str, fc, q):
    fc = np.clip(np.asarray(fc, dtype=np.float64), 20.0, SR * 0.45)
    w0 = 2 * np.pi * fc / SR
    c, s = np.cos(w0), np.sin(w0)
    al = s / (2 * q)
    if kind == "lp":
        b = np.stack([(1 - c) / 2, 1 - c, (1 - c) / 2], -1)
    elif kind == "hp":
        b = np.stack([(1 + c) / 2, -(1 + c), (1 + c) / 2], -1)
    elif kind == "bp":
        b = np.stack([al, np.zeros_like(al), -al], -1)
    else:
        raise ValueError(kind)
    a0 = 1 + al
    a = np.stack([np.ones_like(a0), -2 * c / a0, (1 - al) / a0], -1)
    return b / a0[..., None], a


def vcf(x: np.ndarray, cutoff, q: float = 0.707, kind: str = "lp", block: int = 64) -> np.ndarray:
    """Resonant biquad (RBJ) filter; `cutoff` scalar or per-sample array (updated per block)."""
    c = np.asarray(cutoff, dtype=np.float64)
    if c.ndim == 0:
        b, a = _biquad(kind, float(c), q)
        return signal.lfilter(b, a, x, axis=0).astype(np.float32)
    starts = np.arange(0, len(x), block)
    bs, as_ = _biquad(kind, c[np.minimum(starts, len(c) - 1)], q)
    y = np.empty_like(x, dtype=np.float64)
    zi = np.zeros((2,) + x.shape[1:])
    for k, s in enumerate(starts):
        y[s:s + block], zi = signal.lfilter(bs[k], as_[k], x[s:s + block], axis=0, zi=zi)
    return y.astype(np.float32)


def cents(c: float) -> float:
    return 2 ** (c / 1200)


def hz(p) -> np.ndarray:
    return 440.0 * 2 ** ((np.asarray(p, dtype=np.float64) - 69) / 12)


# ======================================================================================
# instruments (cached per argument set)
# ======================================================================================
_CACHES: list[dict] = []


def cached(fn):
    cache: dict = {}
    _CACHES.append(cache)

    def r(v):
        return round(v, 4) if isinstance(v, float) else v

    def wrapper(*a, **k):
        key = tuple(r(v) for v in a) + tuple((kk, r(v)) for kk, v in sorted(k.items()))
        if key not in cache:
            cache[key] = fn(*a, **k)
        return cache[key]

    wrapper.__name__ = fn.__name__
    return wrapper


def clear_caches() -> None:
    for c in _CACHES:
        c.clear()


def _rng(*keys) -> np.random.Generator:
    return np.random.default_rng([int(abs(k) * 1000) % (2 ** 31) for k in keys])


@cached
def pad(pitch: int, secs: float, cutoff: float = 2200.0, attack: float = 0.5, release: float = 1.2,
        detune: float = 14.0, voices: int = 6, warm: float = 0.0, q: float = 0.8, seed: int = 0) -> np.ndarray:
    """Stereo supersaw pad with a slow attack and a low-pass. warm (0..1) blends in a triangle body."""
    L = D.n(secs + release)
    f = D.midi_hz(pitch)
    ch = []
    for c in range(2):
        x = D.supersaw(f * cents(4 if c else -4), L, voices, detune, _rng(seed, pitch, c + 1))
        if warm:
            x = x * (1 - 0.6 * warm) + D.triangle(f, L) * warm
        ch.append(x)
    x = vcf(np.stack(ch, 1), min(cutoff, 18000.0), q)
    env = D.adsr(L, attack, 0.6, 0.85, release, gate=secs)
    return (x * env[:, None] * 0.32).astype(np.float32)


@cached
def pluck(pitch: int, secs: float, cutoff: float = 500.0, env_amt: float = 4000.0, decay: float = 0.15,
          q: float = 1.4, wave: str = "saw", release: float = 0.12, sustain: float = 0.25, detune: float = 9.0) -> np.ndarray:
    """Plucky synth note (arps, stabs): two detuned oscillators through a fast filter envelope."""
    L = D.n(secs + release)
    f = D.midi_hz(pitch)
    if wave == "square":
        x = D.square(f, L, 0.4) + 0.6 * D.square(f * cents(detune), L, 0.5)
    elif wave == "supersaw":
        x = D.supersaw(f, L, 5, 20.0, _rng(pitch, 7)) * 1.4
    else:
        x = D.saw(f, L) + 0.7 * D.saw(f * cents(detune), L, ph=0.3)
    t = D.t_axis(L)
    cut = cutoff + env_amt * np.exp(-t / decay)
    x = vcf(x * 0.5, cut, q)
    env = D.adsr(L, 0.002, decay * 2.5, sustain, release, gate=secs)
    return (x * env).astype(np.float32)


@cached
def bass(pitch: int, secs: float, cutoff: float = 250.0, env_amt: float = 1200.0, decay: float = 0.12,
         q: float = 1.0, sub: float = 0.8, drive: float = 1.5, wave: str = "saw", release: float = 0.05,
         attack: float = 0.003, sustain: float = 0.85) -> np.ndarray:
    """Analog-style bass: saw (or square) through a resonant filter envelope plus a sine sub."""
    L = D.n(secs + release)
    f = D.midi_hz(pitch)
    t = D.t_axis(L)
    if wave == "square":
        osc = D.square(f, L, 0.45)
    elif wave == "dual":
        osc = 0.6 * D.saw(f * cents(-6), L) + 0.6 * D.saw(f * cents(6), L, ph=0.5)
    else:
        osc = D.saw(f, L)
    cut = cutoff + env_amt * np.exp(-t / decay)
    x = vcf(osc * 0.6, cut, q) + sub * D.sine(f, L)
    if drive > 1:
        x = D.drive(x, drive)
    env = D.adsr(L, attack, 0.15, sustain, release, gate=secs)
    return (x * env * 0.8).astype(np.float32)


@cached
def bell(pitch: int, secs: float, ratio: float = 3.5, index: float = 3.0, decay: float = 1.2,
         attack: float = 0.002) -> np.ndarray:
    """FM bell / glass key. ratio 3.5 = bell, 2 = glassy key, 1 = soft key."""
    L = D.n(min(decay * 4.0, secs + decay * 2.0) + 0.05)
    f = D.midi_hz(pitch)
    t = D.t_axis(L)
    idx = index * np.exp(-t / (decay * 0.35)) + 0.25
    x = D.fm(f, L, ratio, idx) * np.exp(-t / decay)
    x += 0.35 * D.sine(f * 2.0, L) * np.exp(-t / (decay * 0.5))
    x *= np.clip(t / attack, 0, 1)
    rel = np.clip(1 - (t - secs - decay) / max(decay, 0.01), 0, 1)  # damp after the note + a ring
    return (x * rel * 0.55).astype(np.float32)


@cached
def epiano(pitch: int, secs: float, vel: float = 0.8, decay: float = 2.4, release: float = 0.5,
           detune: float = 4.0, tine: float = 0.25) -> np.ndarray:
    """FM electric piano (stereo chorus): ratio-1 body with a decaying index plus a ratio-14 tine attack."""
    dec = decay * 2 ** (-(pitch - 60) / 24)
    L = D.n(min(secs, dec * 3.0) + release)
    f = D.midi_hz(pitch)
    t = D.t_axis(L)
    out = []
    for c, dc in ((0, -detune), (1, detune)):
        ff = f * cents(dc)
        body = D.fm(ff, L, 1.0, (0.4 + 1.6 * vel) * np.exp(-t / 0.5) + 0.15)
        tn = D.fm(ff, L, 14.0, 2.0 * vel * np.exp(-t / 0.02)) * np.exp(-t / 0.08)
        out.append(body + tine * tn)
    x = np.stack(out, 1)
    amp = np.exp(-t / dec) * np.clip(t / 0.002, 0, 1)
    off = D.n(min(secs, dec * 3.0))
    if off < L:
        amp[off:] *= np.exp(-np.arange(L - off) / D.n(release / 5))
    return (x * amp[:, None] * 0.5).astype(np.float32)


@cached
def drone(pitch: int, secs: float, cutoff: float = 500.0, attack: float = 3.0, release: float = 3.0,
          seed: int = 0) -> np.ndarray:
    """Dark stereo drone: detuned saws + sine, low-passed, slow swell."""
    L = D.n(secs + release)
    f = D.midi_hz(pitch)
    t = D.t_axis(L)
    ch = []
    for c in range(2):
        x = 0.5 * D.saw(f * cents(-7 + 14 * c), L, ph=0.1 * c) + 0.5 * D.saw(f * 2 * cents(5 - 10 * c), L) \
            + 0.8 * D.sine(f, L)
        lfo = cutoff * (1 + 0.35 * np.sin(2 * np.pi * (0.07 + 0.02 * c) * t + seed))
        ch.append(vcf(x, lfo, 0.9, block=256))
    env = D.adsr(L, attack, 1.0, 1.0, release, gate=secs)
    return (np.stack(ch, 1) * env[:, None] * 0.4).astype(np.float32)


def lead(song: "Song", notes, wave: str = "saw", cutoff: float = 1800.0, env_amt: float = 3000.0,
         env_decay: float = 0.25, q: float = 1.0, glide: float = 0.04, vib_depth: float = 0.15,
         vib_rate: float = 5.3, vib_delay: float = 0.3, attack: float = 0.008, decay: float = 0.3,
         sustain: float = 0.75, release: float = 0.25, detune: float = 8.0, octave_up: float = 0.0,
         sub: float = 0.0, drive: float = 1.0, pw: float = 0.5):
    """Monophonic lead phrase with portamento (legato notes glide), delayed vibrato and a filter envelope.
    Returns (start_beat, mono array) to add to a stem."""
    notes = sorted(notes)
    spb = song.spb
    t0 = notes[0][0]
    end = max(b + l for b, _, l, _ in notes)
    L = D.n((end - t0) * spb + release + 0.1)
    idx = lambda b: min(L, int(round((b - t0) * spb * SR)))  # noqa: E731
    pitch = np.full(L, float(notes[0][1]))
    since = np.full(L, 10.0)
    amp = np.zeros(L, dtype=np.float64)
    velarr = np.zeros(L)
    prev = None
    for i, (b, p, l, v) in enumerate(notes):
        s = idx(b)
        e = idx(notes[i + 1][0]) if i + 1 < len(notes) else L
        k = np.arange(e - s) / SR
        gap = b - (prev[0] + prev[2]) if prev is not None else 1.0
        legato = gap < 0.12  # tied or nearly tied: glide, no new attack (filter re-articulates if not tied)
        if legato and glide > 0:
            pitch[s:e] = p + (pitch[s - 1] - p) * np.exp(-k / glide)
            since[s:e] = since[s - 1] + k if gap < 0.02 else k
        else:
            pitch[s:e] = p
            since[s:e] = k
        velarr[s:e] = v
        gate = l * spb
        ln = min(L - s, D.n(gate + release))
        if legato:
            env = np.full(ln, sustain)
            g = D.n(gate)
            if g < ln:
                env[g:] = sustain * np.exp(-np.arange(ln - g) / D.n(release / 5))
        else:
            env = D.adsr(ln, attack, decay, sustain, release, gate=gate)
        amp[s:s + ln] = np.maximum(amp[s:s + ln], env * v)
        prev = (b, p, l, v)
    t = np.arange(L) / SR
    vib = vib_depth * np.sin(2 * np.pi * vib_rate * t) * np.clip((since - vib_delay) / 0.4, 0, 1)
    f = hz(pitch + vib)
    if wave == "square":
        x = D.square(f, L, pw) + 0.5 * D.square(f * cents(detune), L, 0.5)
    elif wave == "tri":
        x = 1.4 * D.triangle(f, L) + 0.25 * D.saw(f, L)
    elif wave == "supersaw":
        x = D.supersaw(f, L, 5, 16.0, _rng(len(notes), 3)) * 1.3
    else:
        x = D.saw(f, L) + 0.6 * D.saw(f * cents(detune), L, ph=0.4)
    if octave_up:
        x = x + octave_up * D.saw(f * 2, L)
    if sub:
        x = x + sub * D.square(f / 2, L)
    cut = cutoff + env_amt * np.exp(-since / env_decay) * np.maximum(velarr, 0.3)
    x = vcf(x * 0.7, cut, q)
    if drive > 1:
        x = D.drive(x, drive)
    return t0, (x * amp).astype(np.float32)


# --- drums -----------------------------------------------------------------------------
KICKS = {  # f0, f1, pitch decay, amp decay, click, drive
    "synth": (165, 47, 0.045, 0.30, 0.45, 1.8),
    "house": (135, 50, 0.032, 0.30, 0.35, 1.5),
    "dark": (210, 42, 0.05, 0.32, 0.65, 3.2),
    "soft": (115, 55, 0.04, 0.24, 0.12, 1.0),
    "heart": (70, 40, 0.06, 0.16, 0.0, 1.0),
}


@cached
def kick(kind: str = "synth") -> np.ndarray:
    f0, f1, pd, ad, click, dr = KICKS[kind]
    L = D.n(ad * 4)
    t = D.t_axis(L)
    f = f1 + (f0 - f1) * np.exp(-t / pd)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-np.maximum(t - 0.015, 0) / ad)
    ck = D.highpass(D.noise(L, _rng(f0, 1)), 1500) * np.exp(-t / 0.004) * click
    x = body + ck
    if dr > 1:
        x = D.drive(x, dr)
    x *= np.clip(t / 0.0008, 0, 1)
    if kind == "heart":
        x = D.lowpass(x, 300)
    return (x / (np.max(np.abs(x)) + 1e-9)).astype(np.float32)


@cached
def snare(kind: str = "synth") -> np.ndarray:
    tail = {"synth": 0.17, "big": 0.28, "tight": 0.11, "soft": 0.12}[kind]
    L = D.n(tail * 5)
    t = D.t_axis(L)
    rng = _rng(len(kind), 2)
    tone = D.sine(180 + 40 * np.exp(-t / 0.01), L) * np.exp(-t / 0.07) + 0.5 * D.sine(330, L) * np.exp(-t / 0.045)
    nz = D.bandpass(D.noise(L, rng), 900, 9000) * np.exp(-t / tail)
    x = 0.7 * tone + 1.1 * nz
    if kind == "soft":
        x = D.lowpass(x, 3500)
    x = D.drive(x, 1.4)
    return (x / np.max(np.abs(x))).astype(np.float32)


@cached
def clap(seed: int = 0) -> np.ndarray:
    L = D.n(0.45)
    t = D.t_axis(L)
    rng = _rng(seed, 3)
    nz = D.bandpass(D.noise(L, rng), 800, 5000, order=2)
    env = np.zeros(L)
    for k, dt in enumerate((0.0, 0.009, 0.019, 0.031)):
        s = D.n(dt)
        env[s:] += np.exp(-(t[: L - s]) / (0.006 if k < 3 else 0.13)) * (0.9 if k < 3 else 1.0)
    x = nz * env
    return (x / np.max(np.abs(x))).astype(np.float32)


_METAL = (205.3, 304.4, 369.6, 522.7, 540.0, 800.0)


@cached
def hat(decay: float = 0.045, seed: int = 0, tone: float = 1.0) -> np.ndarray:
    L = D.n(decay * 6 + 0.01)
    t = D.t_axis(L)
    metal = sum(D.square(f * 1.6 * tone, L) for f in _METAL) / 6
    x = 0.6 * D.highpass(metal, 7000, 4) + 0.6 * D.highpass(D.noise(L, _rng(seed, decay, 4)), 8000, 2)
    x = x * np.exp(-t / decay)
    return (x / np.max(np.abs(x))).astype(np.float32)


@cached
def cymbal(kind: str = "crash") -> np.ndarray:
    """Crash/ride: inharmonic FM partials + noise."""
    dec = {"crash": 1.6, "ride": 0.9}[kind]
    L = D.n(dec * 4)
    t = D.t_axis(L)
    rng = _rng(len(kind), 5)
    if kind == "crash":
        x = sum(D.fm(f, L, r, 6.0 * np.exp(-t / 0.4) + 2) for f, r in ((311, 3.17), (437, 2.41), (563, 1.73)))
        x = 0.4 * x + 1.2 * D.noise(L, rng)
        x = D.highpass(x, 3000, 2) * (0.6 * np.exp(-t / 0.15) + 0.4 * np.exp(-t / dec))
    else:
        x = D.fm(612, L, 2.71, 3.0 * np.exp(-t / 0.3) + 1) + 0.5 * D.fm(905, L, 1.41, 2.0)
        x = D.highpass(0.6 * x + 0.3 * D.noise(L, rng), 2500, 2) * np.exp(-t / dec) * (1 + 1.5 * np.exp(-t / 0.01))
    x *= np.clip(t / 0.001, 0, 1)
    return (x / np.max(np.abs(x))).astype(np.float32)


@cached
def tom(pitch: int) -> np.ndarray:
    L = D.n(0.6)
    t = D.t_axis(L)
    f = D.midi_hz(pitch) * (1 + 0.6 * np.exp(-t / 0.03))
    x = D.sine(f, L) * np.exp(-t / 0.22) + 0.15 * D.lowpass(D.noise(L, _rng(pitch, 6)), 2500) * np.exp(-t / 0.05)
    return (D.drive(x, 1.5) * np.clip(t / 0.001, 0, 1)).astype(np.float32)


@cached
def shaker(seed: int = 0) -> np.ndarray:
    L = D.n(0.12)
    t = D.t_axis(L)
    x = D.bandpass(D.noise(L, _rng(seed, 8)), 4500, 11000) * np.clip(t / 0.012, 0, 1) * np.exp(-t / 0.03)
    return (x / np.max(np.abs(x))).astype(np.float32)


@cached
def rim() -> np.ndarray:
    L = D.n(0.08)
    t = D.t_axis(L)
    x = D.fm(1700, L, 1.47, 2.0) * np.exp(-t / 0.012) + 0.5 * D.sine(500, L) * np.exp(-t / 0.02)
    return (x / np.max(np.abs(x))).astype(np.float32)


@cached
def riser(secs: float, f0: float = 300.0, f1: float = 9000.0, seed: int = 0, tone: float = 0.0) -> np.ndarray:
    """Stereo white-noise sweep up (optionally with a rising saw), crescendo to the end."""
    L = D.n(secs)
    t = D.t_axis(L) / secs
    cut = f0 * (f1 / f0) ** (t ** 1.5)
    ch = []
    for c in range(2):
        x = D.noise(L, _rng(seed, secs, c + 9))
        if tone:
            x = x + tone * D.saw(cut / 20, L)
        ch.append(vcf(x, cut, 2.5, "bp", block=128))
    amp = (t ** 2) * 1.0
    return (np.stack(ch, 1) * amp[:, None] * 1.5).astype(np.float32)


@cached
def downlifter(secs: float, seed: int = 0) -> np.ndarray:
    L = D.n(secs)
    t = D.t_axis(L) / secs
    cut = 7000 * (250 / 7000) ** t
    x = vcf(D.noise(L, _rng(seed, 11)), cut, 2.0, "bp", block=128) * (1 - t) ** 1.5
    return to2(x * 1.4)


@cached
def impact(secs: float = 3.0) -> np.ndarray:
    """Sub drop + noise burst + dark kick; send it to a big reverb."""
    L = D.n(secs)
    t = D.t_axis(L)
    sub = D.sine(28 + 50 * np.exp(-t / 0.25), L) * np.exp(-t / (secs * 0.4))
    nz = D.lowpass(D.noise(L, _rng(secs, 12)), 900, 2) * np.exp(-t / 0.35)
    x = D.drive(sub * 1.2 + nz * 0.8, 1.6)
    k = kick("dark")
    x[: len(k)] += 0.7 * k
    x *= np.clip(t / 0.001, 0, 1)
    return (x / np.max(np.abs(x))).astype(np.float32)


def to2(x: np.ndarray, pan: float = 0.0) -> np.ndarray:
    return D.to_stereo(x.astype(np.float32), pan) if x.ndim == 1 else x


# ======================================================================================
# sequencer
# ======================================================================================
ROLE_LEVELS = {  # mixing by numbers: active-RMS level of each role relative to the others (dB)
    "kick": -10.0, "snare": -15.0, "clap": -18.0, "hats": -26.0, "ohat": -28.0, "cym": -27.0, "ride": -29.0,
    "toms": -15.0, "perc": -21.0, "shaker": -25.0, "tick": -24.0, "thump": -13.0, "heart": -12.0,
    "bass": -12.0, "sub": -15.0, "pulse": -12.0, "drone": -14.0,
    "pad": -16.0, "keys": -13.0, "piano": -11.0, "stab": -16.0, "stabs": -16.0, "arp": -18.0, "bells": -18.0,
    "lead": -10.0, "fx": -19.0, "ring": -34.0,
}


def active_rms(x: np.ndarray, win: float = 0.1, floor_db: float = -30.0) -> float:
    """RMS over the windows where x is playing (within floor_db of its loudest window)."""
    w = D.n(win)
    k = len(x) // w
    if k == 0:
        return 0.0
    ms = np.mean((x[: k * w].reshape(k, w, -1) ** 2), axis=(1, 2))
    act = ms[ms > ms.max() * 10 ** (floor_db / 10)]
    return float(np.sqrt(act.mean())) if len(act) else 0.0


class Stem:
    def __init__(self, song: "Song", name: str, gain: float = 1.0, rev: float = 0.0, dly: float = 0.0,
                 duck: float = 0.0, duck_release: float = 0.22, pan: float = 0.0, level: float | None = None):
        self.song, self.name = song, name
        # level: target RMS (dB, relative) over the stretches where the stem plays; default by role (ROLE_LEVELS).
        self.level = level if level is not None else ROLE_LEVELS.get(name.rstrip("0123456789"), -16.0)
        self.gain, self.rev, self.dly, self.duck, self.duck_release, self.pan = gain, rev, dly, duck, duck_release, pan
        self.buf = np.zeros((song.N, 2), dtype=np.float32)

    def add(self, x: np.ndarray, beat: float, gain: float = 1.0, pan: float | None = None, jitter: float = 0.0) -> None:
        i = self.song.s(beat)
        if jitter:
            i += int(self.song.rng.normal(0, jitter) * SR)
        i = max(i, 0)
        if i >= self.song.N:
            return
        seg = x[: self.song.N - i]
        if seg.ndim == 1:
            seg = D.to_stereo(seg, self.pan if pan is None else pan)
        self.buf[i: i + len(seg)] += seg * gain

    def notes(self, inst, notes, pan=None, jitter: float = 0.0, **kw) -> None:
        for b, p, l, v in notes:
            self.add(inst(int(p), self.song.sec(l), **kw), b, v, pan=pan, jitter=jitter)

    def lead(self, notes, gain: float = 1.0, **kw) -> None:
        if notes:
            b, x = lead(self.song, notes, **kw)
            self.add(x, b, gain)

    def sweep(self, cutoff_at_beat, q: float = 0.8, kind: str = "lp", b0: float = 0.0, b1: float | None = None) -> None:
        """Time-varying filter over a beat range of this stem; cutoff_at_beat(beat_array) -> Hz."""
        s0 = self.song.s(b0)
        s1 = self.song.N if b1 is None else min(self.song.N, self.song.s(b1))
        beats = np.arange(s0, s1) / SR / self.song.spb
        self.buf[s0:s1] = vcf(self.buf[s0:s1], cutoff_at_beat(beats), q, kind, block=256)


class Song:
    def __init__(self, name: str, bpm: float, bars: int, loop: bool = True, tail: float = 4.0, seed: int = 1):
        self.name, self.bpm, self.bars, self.loop = name, bpm, bars, loop
        self.spb = 60.0 / bpm
        self.length = int(round(bars * 4 * self.spb * SR))
        self.N = self.length + D.n(tail)
        self.stems: dict[str, Stem] = {}
        self.kick_beats: list[float] = []
        self.rng = np.random.default_rng(seed)

    def s(self, beat: float) -> int:
        return int(round(beat * self.spb * SR))

    def sec(self, beats: float) -> float:
        return beats * self.spb

    def stem(self, name: str, **kw) -> Stem:
        if name not in self.stems:
            self.stems[name] = Stem(self, name, **kw)
        return self.stems[name]

    # --- pattern helpers --------------------------------------------------------------
    def drums(self, stem: Stem, sample: np.ndarray, pattern: str, bars, vel: float = 1.0, swing: float = 0.0,
              is_kick: bool = False, pan: float | None = None, humanize: float = 0.06) -> None:
        """pattern: one char per 16th ('X' accent, 'x' normal, 'o' ghost, '.' rest); spaces ignored.
        Patterns longer than 16 steps span several bars."""
        pat = pattern.replace(" ", "")
        steps = 16
        nb = max(1, len(pat) // steps)
        bars = list(bars)
        for j, bar in enumerate(bars):
            seg = pat[(j % nb) * steps:(j % nb + 1) * steps]
            for i, ch in enumerate(seg):
                v = {"X": 1.0, "x": 0.78, "o": 0.42}.get(ch)
                if v is None:
                    continue
                b = bar * 4 + i * 0.25 + (swing * 0.25 if i % 2 else 0.0)
                v *= vel * (1 + self.rng.uniform(-humanize, humanize))
                stem.add(sample, b, v, pan=pan)
                if is_kick:
                    self.kick_beats.append(b)

    def roll(self, stem: Stem, sample: np.ndarray, b0: float, beats: float, rate: float = 0.25,
             v0: float = 0.3, v1: float = 1.0) -> None:
        k = int(round(beats / rate))
        for i in range(k):
            stem.add(sample, b0 + i * rate, v0 + (v1 - v0) * i / max(k - 1, 1))

    def bassline(self, tl: Timeline, bars, pattern, lo: int = 28):
        """pattern: [(step16, len16, interval[, vel])] per bar; root follows the chord timeline."""
        out = []
        for bar in bars:
            for st in pattern:
                step, ln, iv = st[:3]
                v = st[3] if len(st) > 3 else 0.9
                b = bar * 4 + step / 4
                out.append((b, bass_pitch(tl.at(b), lo) + iv, ln / 4, v))
        return out

    def arp(self, tl: Timeline, b0: float, b1: float, rate: float = 0.25, order=(0, 1, 2, 3), lo: int = 60,
            hi: int = 84, size: int = 4, octave: int = 0, gate: float = 0.7, vel: float = 0.8, accent: int = 4):
        """Arpeggiate the chords of `tl` between beats; `order` indexes the (voice-led) chord tones,
        index >= size wraps up an octave. Phase-locked to the global grid."""
        out, prev, voicing, cur = [], None, None, None
        k0 = int(round(b0 / rate))
        k1 = int(round(b1 / rate))
        for k in range(k0, k1):
            b = k * rate
            sym = tl.at(b)
            if sym != cur:
                voicing = voice_chord(sym, prev, lo, hi, size)
                prev, cur = voicing, sym
            o = order[k % len(order)]
            if o is None:
                continue
            p = voicing[o % size] + 12 * (o // size) + 12 * octave
            out.append((b, p, rate * gate, vel * (1.0 if k % accent == 0 else 0.78)))
        return out

    def chords(self, tl: Timeline, b0: float, b1: float, lo: int = 55, hi: int = 79, size: int = 4,
               vel: float = 0.8, legato: float = 1.0, rhythm=None, center: float = 66.0):
        """Voice-led chord notes for each timeline chord in [b0, b1). rhythm: list of (offset, len) beats
        within each bar (stabs); default = sustained for the chord length."""
        out, prev = [], None
        evs = []
        for b, l, sym in tl.between(b0, b1):
            if rhythm is None and evs and evs[-1][2] == sym and abs(evs[-1][0] + evs[-1][1] - b) < 1e-6:
                evs[-1] = (evs[-1][0], evs[-1][1] + l, sym)  # hold repeated chords instead of re-attacking
            else:
                evs.append((b, l, sym))
        for b, l, sym in evs:
            v = voice_chord(sym, prev, lo, hi, size, center=center)
            prev = v
            s, e = max(b, b0), min(b + l, b1)
            if rhythm is None:
                for p in v:
                    out.append((s, p, (e - s) * legato, vel))
            else:
                bar0 = int(s // 4)
                for bar in range(bar0, int(math.ceil(e / 4))):
                    for off, ln in rhythm:
                        t = bar * 4 + off
                        if s - 1e-6 <= t < e - 1e-6:
                            for p in v:
                                out.append((t, p, ln, vel))
        return out


# ======================================================================================
# mixdown / mastering
# ======================================================================================
def duck_env(length: int, trig: list[int], depth: float, release: float, attack: float = 0.004) -> np.ndarray:
    g = np.ones(length, dtype=np.float32)
    rn, an = D.n(release * 4), D.n(attack)
    shape = np.concatenate([1 - depth * np.linspace(0, 1, an, endpoint=False),
                            1 - depth * np.exp(-np.arange(rn) / D.n(release))]).astype(np.float32)
    for i in trig:
        i0 = i - an
        if i0 >= length or i0 + len(shape) <= 0:
            continue
        a, b = max(i0, 0), min(i0 + len(shape), length)
        g[a:b] = np.minimum(g[a:b], shape[a - i0:b - i0])
    return g


def limiter(y: np.ndarray, ceiling_db: float = -1.0, window: float = 0.006) -> np.ndarray:
    """Look-ahead brickwall: min-hold of the required gain, then a moving average (never exceeds)."""
    c = D.db(ceiling_db)
    a = np.max(np.abs(y), axis=1)
    w = D.n(window) | 1
    pk = maximum_filter1d(a, size=w)
    g = np.minimum(1.0, c / (pk + 1e-9))
    g = minimum_filter1d(g, size=w * 3)
    g = uniform_filter1d(g, size=w * 3)
    g = minimum_filter1d(g, size=w)  # guard
    return (y * g[:, None]).astype(np.float32)


def mixdown(song: Song, rev_secs: float = 2.4, rev_damp: float = 6500.0, predelay: float = 0.02,
            delay_beats: float = 0.75, delay_fb: float = 0.38, target_rms: float = -17.0, ceiling: float = -1.2,
            fade_end: float = 0.0, verbose: bool = True) -> np.ndarray:
    N = song.N
    dry = np.zeros((N, 2), np.float32)
    rsend = np.zeros((N, 2), np.float32)
    dsend = np.zeros((N, 2), np.float32)
    trig = sorted(set(song.s(b) for b in song.kick_beats))
    if song.loop:  # kicks of the next pass duck the folded tail
        trig += [t + song.length for t in trig if t < N - song.length]
    stats = []
    for st in song.stems.values():
        x = st.buf
        if st.duck > 0 and trig:
            x = x * duck_env(N, trig, st.duck, st.duck_release)[:, None]
        ar = active_rms(x)
        if ar <= 0:
            continue
        x = x * (D.db(st.level) / ar * st.gain)
        stats.append((st.name, 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)))
        dry += x
        if st.rev:
            rsend += x * st.rev
        if st.dly:
            dsend += x * st.dly
    if np.any(dsend):
        echo = D.delay(dsend, delay_beats * song.spb, delay_fb, wet=1.0, taps=7, damping=4200, pingpong=True) - dsend
        dry += echo
        rsend += echo * 0.3
    ir = D.impulse_response(rev_secs, np.random.default_rng(7), damping=rev_damp, predelay=predelay)
    wet = np.stack([signal.oaconvolve(rsend[:, c], ir[:, c])[:N] for c in range(2)], 1).astype(np.float32)
    out = dry + wet
    if song.loop:
        L = song.length
        y = out[:L].copy()
        for k in range(L, N, L):  # fold the tail back to the top
            seg = out[k:k + L]
            y[: len(seg)] += seg
        out = y
    if verbose:
        print("   stems: " + ", ".join(f"{n} {v:.0f}" for n, v in sorted(stats, key=lambda s: -s[1])))
    return master(out, song.loop, target_rms, ceiling, fade_end)


def master(x: np.ndarray, loop: bool, target_rms: float, ceiling: float, fade_end: float = 0.0) -> np.ndarray:
    pre = min(D.n(2.0), len(x) - 1) if loop else 0
    y = np.concatenate([x[-pre:], x]) if pre else x.copy()
    y = D.highpass(y, 30, 2)
    y = D.lowpass(y, 16000, 2)
    for _ in range(3):  # gain to the target loudness, limit, repeat (limiting lowers RMS a little)
        rms = np.sqrt(np.mean(y.mean(axis=1) ** 2)) + 1e-9
        y = limiter(y * (D.db(target_rms) / rms), ceiling)
    y = y[pre:]
    if fade_end > 0:
        f = D.n(fade_end)
        y[-f:] *= np.linspace(1, 0, f)[:, None] ** 2
    return np.clip(y, -D.db(ceiling), D.db(ceiling)).astype(np.float32)


# ======================================================================================
# visual check
# ======================================================================================
def spectrogram_png(x: np.ndarray, path: str | Path, title: str, bpm: float, bars: int | None = None) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    mono = x.mean(axis=1) if x.ndim == 2 else x
    f, t, S = signal.spectrogram(mono, SR, nperseg=4096, noverlap=4096 - 1024, scaling="spectrum")
    S = 10 * np.log10(S + 1e-12)
    fig, (a0, a1, a2) = plt.subplots(3, 1, figsize=(15, 8.5), gridspec_kw={"height_ratios": [1, 3.2, 1.3]},
                                     constrained_layout=True)
    beat = 60.0 / bpm
    hop = D.n(beat / 4)
    rms = np.sqrt(np.maximum(uniform_filter1d(mono ** 2, hop), 0))[::hop]
    a0.plot(np.arange(len(rms)) * beat / 4, 20 * np.log10(rms + 1e-6), lw=0.7, color="#c04")
    a0.set_ylim(-50, 0)
    a0.set_ylabel("RMS dB (16th)")
    a0.set_title(title)
    a1.pcolormesh(t, f, S, shading="auto", cmap="magma", vmin=S.max() - 90, vmax=S.max())
    a1.set_yscale("symlog", linthresh=200)
    a1.set_ylim(30, 16000)
    a1.set_ylabel("Hz")
    if bars:
        for b in range(0, bars + 1, 4):
            for a in (a0, a1):
                a.axvline(b * 4 * beat, color="w" if a is a1 else "#888", lw=0.4 if b % 8 else 0.9, alpha=0.6)
    for a in (a0, a1):
        a.set_xlim(0, len(mono) / SR)
    # zoom: first 2 bars of low end (kick grid) as a waveform
    z = mono[: D.n(min(8 * beat, len(mono) / SR))]
    a2.plot(np.arange(len(z)) / SR, D.lowpass(z, 200), lw=0.5, color="#036", label="<200 Hz")
    a2.plot(np.arange(len(z)) / SR, D.highpass(z, 4000) - 0.0, lw=0.3, color="#c80", alpha=0.7, label=">4 kHz")
    for k in range(9):
        a2.axvline(k * beat, color="#888", lw=0.5)
    a2.set_xlabel("seconds (bottom: first 8 beats, beat grid)")
    a2.legend(loc="upper right", fontsize=7)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(path), dpi=80)
    plt.close(fig)
