"""Synthesises every SFX, foley sound and ambience bed into assets/audio/sfx/ (spec 18).

Run from the project root:
    audio-python tools/gen_sfx.py                      # everything
    audio-python tools/gen_sfx.py --only pistol,whiz   # just these (fast iteration)
    audio-python tools/gen_sfx.py --list               # names, variant counts, targets

Built on tools/audio_dsp.py. Seeded per sound name and variant (crc32), so every
sound is deterministic and `--only` gives exactly the same bytes as a full run.

Conventions:
- One-shots and short loops are mono 44.1 kHz (3D sources need mono).
- Ambience beds (amb_*) are stereo, 32 kHz, ~30 s.
- Sounds with variants are written ONLY as name_1.wav .. name_N.wav; Sfx.play(name)
  picks one at random. The un-numbered file (and stale extra numbers) are deleted.
- Every loop is built *circularly* (periodic noise made in the frequency domain,
  oscillators with a whole number of cycles, events wrapped around the end, circular
  convolution reverb), so loops are seamless by construction. Loops also get a WAV
  `smpl` chunk, which Godot's importer (loop mode "Detect from WAV") turns into a
  forward loop over the whole file.
- Each sound is levelled to a target RMS (loudness), with a soft ceiling at -1 dBFS.
"""
from __future__ import annotations

import argparse
import math
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio_dsp as D  # noqa: E402
from audio_dsp import SR, db, n, t_axis  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "audio" / "sfx"
BED_SR = 32000
TAU = 2 * math.pi

SOUNDS: dict[str, dict] = {}


def sound(name: str, variants: int = 0, rms: float = -20.0, loop: bool = False, bed: bool = False,
          over: float = 4.0):
    """Register a generator. fn(rng, v) -> float array (v = variant index from 0).
    over = how many dB of peak the soft ceiling may squash to reach the RMS target."""
    def deco(fn):
        SOUNDS[name] = dict(fn=fn, variants=variants, rms=rms, loop=loop, bed=bed, over=over)
        return fn
    return deco


# =====================================================================================
# Small building blocks (one-shots)
# =====================================================================================
class Sig(np.ndarray):
    """1-D float32 signal whose + pads the shorter operand with silence (layering helper)."""

    def _pad2(self, other):
        a = np.asarray(self)
        if isinstance(other, np.ndarray) and other.ndim == 1 and a.ndim == 1 and len(other) != len(a):
            m = max(len(a), len(other))
            return np.pad(a, (0, m - len(a))), np.pad(np.asarray(other), (0, m - len(other)))
        return a, (np.asarray(other) if isinstance(other, np.ndarray) else other)

    def __add__(self, other):
        a, b = self._pad2(other)
        return np.add(a, b).astype(np.float32).view(Sig)

    __radd__ = __add__

    def __iadd__(self, other):
        return self.__add__(other)


def f32(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float32).view(Sig)


def zeros(sec: float) -> np.ndarray:
    return np.zeros(n(sec), dtype=np.float32)


def padto(x: np.ndarray, length: int) -> np.ndarray:
    if len(x) >= length:
        return x[:length]
    pad = np.zeros((length - len(x),) + x.shape[1:], dtype=np.float32)
    return np.concatenate([x, pad])


def put(buf: np.ndarray, x: np.ndarray, sec: float, g: float = 1.0) -> None:
    D.place(buf, f32(x), sec, g)


def wn(rng, length: int) -> np.ndarray:
    return rng.standard_normal(length).astype(np.float32)


def env(length: int, decay: float, attack: float = 0.0) -> np.ndarray:
    return D.exp_env(length, decay, attack)


def burst(rng, sec: float, lo: float, hi: float, decay: float, attack: float = 0.0, order: int = 2):
    """Band-passed noise burst with an exponential envelope."""
    length = n(sec)
    return f32(D.bandpass(wn(rng, length), lo, hi, order) * env(length, decay, attack))


def lp_burst(rng, sec: float, hi: float, decay: float, attack: float = 0.0, order: int = 2):
    length = n(sec)
    return f32(D.lowpass(wn(rng, length), hi, order) * env(length, decay, attack))


def hp_burst(rng, sec: float, lo: float, decay: float, attack: float = 0.0, order: int = 2):
    length = n(sec)
    return f32(D.highpass(wn(rng, length), lo, order) * env(length, decay, attack))


def modal(rng, sec: float, freqs, decays, amps, attack: float = 0.0004) -> np.ndarray:
    """Sum of exponentially decaying sines (struck metal, wood, glass)."""
    length = n(sec)
    t = t_axis(length)
    out = np.zeros(length)
    for f, d, a in zip(freqs, decays, amps):
        if f >= SR * 0.45:
            continue
        out += a * np.sin(TAU * f * t + rng.random() * TAU) * np.exp(-t / d)
    if attack > 0:
        out *= np.clip(t / attack, 0, 1)
    return f32(out)


def drop_sine(sec: float, f0: float, f1: float, tau: float, decay: float, attack: float = 0.0006,
              harm: tuple = ()) -> np.ndarray:
    """Punch/kick body: sine whose pitch falls f0 -> f1 (time constant tau)."""
    length = n(sec)
    t = t_axis(length)
    f = f1 + (f0 - f1) * np.exp(-t / tau)
    ph = TAU * np.cumsum(f) / SR
    y = np.sin(ph)
    for k, a in harm:
        y = y + a * np.sin(k * ph)
    return f32(y) * env(length, decay, attack)


def fm_tone(sec: float, f, ratio: float, index, decay: float, attack: float = 0.001) -> np.ndarray:
    length = n(sec)
    idx = index if np.ndim(index) == 0 else padto(f32(index), length)
    return f32(D.fm(f, length, ratio, idx) * env(length, decay, attack))


def bell(rng, sec: float, f0: float, decay: float, ratios=(1.0, 2.76, 5.40, 8.93),
         amps=(1.0, 0.45, 0.22, 0.1)) -> np.ndarray:
    return modal(rng, sec, [f0 * r for r in ratios], [decay / (1 + i * 1.6) for i in range(len(ratios))], amps)


def room(x: np.ndarray, rng, size: float = 0.4, wet: float = 0.25, damping: float = 6000.0,
         predelay: float = 0.008, tail: float | None = None, send_hp: float = 250.0) -> np.ndarray:
    """Mono convolution reverb with a synthetic IR; pads x so the tail fits."""
    x = padto(x, len(x) + n(tail if tail is not None else size * 0.7))
    ir = D.impulse_response(size, rng, damping=damping, predelay=predelay, stereo=False)
    send = D.highpass(x, send_hp, 2)  # keep the sub out of the reverb (no low-end smear/cancellation)
    return f32(x + D.reverb(send, ir, wet=wet, dry=0.0))


def fade_tail(x: np.ndarray, sec: float) -> np.ndarray:
    k = min(n(sec), len(x))
    y = x.copy()
    y[-k:] *= np.linspace(1, 0, k, dtype=np.float32) ** 2
    return y


def stft_filter(x: np.ndarray, fc, mode: str = "band", bw: float = 0.6, order: float = 2.0,
                nper: int = 512) -> np.ndarray:
    """Time-varying filter via STFT masking (fast). fc: Hz scalar, per-sample array, or callable(t).
    mode 'band' = gaussian band of `bw` octaves around fc; 'low' = Butterworth-shaped low-pass."""
    length = len(x)
    if callable(fc):
        fc = fc(t_axis(length))
    fc = np.broadcast_to(np.asarray(fc, dtype=np.float64), (length,))
    f, tt, Z = signal.stft(x, SR, nperseg=nper, noverlap=nper * 3 // 4)
    fcf = np.interp(tt, t_axis(length), fc)[None, :]
    ff = np.maximum(f, 1.0)[:, None]
    if mode == "band":
        mask = np.exp(-0.5 * (np.log2(ff / fcf) / bw) ** 2)
    else:
        mask = 1.0 / np.sqrt(1.0 + (ff / fcf) ** (2 * order))
    _, y = signal.istft(Z * mask, SR, nperseg=nper, noverlap=nper * 3 // 4)
    return fade_tail(f32(padto(f32(y), length)), min(0.05, length / SR * 0.2))  # no hard cut at the end


def grains(rng, sec: float, count: int, lo: float, hi: float, glen=(0.004, 0.03), spread: float | None = None,
           density_decay: float | None = None) -> np.ndarray:
    """Scatter of short noise grains (rustle, grit, glass crackle)."""
    out = f32(zeros(sec))
    span = spread if spread is not None else sec * 0.8
    for _ in range(count):
        if density_decay:
            at = min(rng.exponential(density_decay), span)
        else:
            at = rng.uniform(0, span)
        gl = rng.uniform(*glen)
        c = math.exp(rng.uniform(math.log(lo), math.log(hi)))
        g = burst(rng, gl, c * 0.7, min(c * 1.4, SR * 0.45), gl / 4, attack=min(0.002, gl / 5))
        put(out, g, at, rng.uniform(0.3, 1.0))
    return out


# =====================================================================================
# Circular building blocks (seamless loops and beds)
# =====================================================================================
def _shape(F: np.ndarray, lo: float, hi: float | None, tilt: float, order: float) -> np.ndarray:
    Fs = np.maximum(F, 1e-3)
    m = np.ones_like(Fs)
    if lo and lo > 0:
        m /= np.sqrt(1 + (lo / Fs) ** (2 * order))
    if hi:
        m /= np.sqrt(1 + (Fs / hi) ** (2 * order))
    if tilt:
        m *= (Fs / 1000.0) ** (tilt / 6.0206)
    return m


def pnoise(L: int, rng, lo: float = 20.0, hi: float | None = None, tilt: float = 0.0, order: float = 2.0) -> np.ndarray:
    """Periodic (perfectly looping) coloured noise of length L, unit RMS. tilt in dB/octave."""
    F = np.fft.rfftfreq(L, 1 / SR)
    Z = (rng.standard_normal(len(F)) + 1j * rng.standard_normal(len(F))) * _shape(F, lo, hi, tilt, order)
    Z[0] = 0
    x = np.fft.irfft(Z, L)
    return f32(x / (np.std(x) + 1e-12))


def pfilter(x: np.ndarray, lo: float = 0.0, hi: float | None = None, tilt: float = 0.0, order: float = 2.0) -> np.ndarray:
    """Zero-phase circular filter (FFT domain), mono or stereo."""
    L = len(x)
    F = np.fft.rfftfreq(L, 1 / SR)
    m = _shape(F, lo, hi, tilt, order)
    if x.ndim == 2:
        m = m[:, None]
    return f32(np.fft.irfft(np.fft.rfft(x, axis=0) * m, L, axis=0))


def penv(L: int, rng, rate: float, depth: float = 1.0) -> np.ndarray:
    """Smooth periodic random envelope around 1 (log-normal wobble up to ~`rate` Hz)."""
    x = pnoise(L, rng, lo=0, hi=rate, order=4)
    e = np.exp(depth * np.tanh(x / 2.5) * 2.5)  # soft-limit the wobble so peaks stay sane
    return f32(e / e.mean())


def pgate(L: int, rng, rate: float, duty: float = 0.5, soft: float = 4.0) -> np.ndarray:
    """Periodic random on/off gate (0..1) with smooth edges; duty ~ fraction of time on."""
    x = pnoise(L, rng, lo=0, hi=rate, order=4)
    thr = np.quantile(x, 1 - duty)
    return f32(1 / (1 + np.exp(-(x - thr) * soft)))


def pfreq(f: float, L: int) -> float:
    """Nearest frequency with a whole number of cycles in L samples."""
    return max(1, round(f * L / SR)) * SR / L


def pphase(L: int, f) -> np.ndarray:
    """Phase (in cycles) for a frequency (scalar or array) scaled so it wraps exactly at L."""
    fa = np.broadcast_to(np.asarray(f, dtype=np.float64), (L,))
    total = fa.sum() / SR
    k = max(1, round(total))
    fa = fa * (k / total)
    return np.concatenate([[0.0], np.cumsum(fa)[:-1]]) / SR


def psine(L: int, f, ph0: float = 0.0) -> np.ndarray:
    return f32(np.sin(TAU * (pphase(L, f) + ph0)))


def psaw(L: int, f) -> np.ndarray:
    ph = pphase(L, f)
    fa = np.broadcast_to(np.asarray(f, dtype=np.float64), (L,))
    dt = np.clip(fa / SR, 1e-9, 0.5)
    p = ph % 1.0
    return f32(2 * p - 1 - D._polyblep(p, dt))


def circ_place(buf: np.ndarray, x: np.ndarray, start: float, g: float = 1.0, pan: float = 0.0) -> None:
    """Add x into buf at `start` seconds, wrapping around the end (loops stay seamless)."""
    L = len(buf)
    x = f32(x) * g
    if buf.ndim == 2 and x.ndim == 1:
        x = D.to_stereo(x, pan)
    i = int(round(start * SR)) % L
    while len(x):
        k = min(len(x), L - i)
        buf[i:i + k] += x[:k]
        x = x[k:]
        i = 0


def circ_reverb(x: np.ndarray, rng, size: float = 1.5, wet: float = 0.3, damping: float = 5000.0,
                predelay: float = 0.015, dry: float = 1.0, send_hp: float = 150.0) -> np.ndarray:
    """Circular convolution reverb (stereo out); the tail wraps into the loop start."""
    L = len(x)
    ir = D.impulse_response(min(size, L / SR * 0.8), rng, damping=damping, predelay=predelay, stereo=True)
    ir = padto(ir, L)
    xs = D.to_stereo(x) if x.ndim == 1 else x
    send = pfilter(xs, send_hp, None)
    w = np.fft.irfft(np.fft.rfft(send, axis=0) * np.fft.rfft(ir, axis=0), L, axis=0)
    return f32(xs * dry + w * wet)


def stereo_noise(L: int, rng, corr: float = 0.5, **kw) -> np.ndarray:
    c = pnoise(L, rng, **kw)
    a, b = math.sqrt(corr), math.sqrt(1 - corr)
    return f32(np.stack([a * c + b * pnoise(L, rng, **kw), a * c + b * pnoise(L, rng, **kw)], axis=1))


def mono(x: np.ndarray) -> np.ndarray:
    return f32(x.mean(axis=1)) if x.ndim == 2 else x


def gauss_win(length: int, sharp: float = 3.0) -> np.ndarray:
    t = np.linspace(-1, 1, length)
    return f32(np.exp(-0.5 * (t * sharp) ** 2))


# =====================================================================================
# Levelling and writing
# =====================================================================================
def soft_ceiling(x: np.ndarray, c: float, knee: float = 0.6) -> np.ndarray:
    k = c * knee
    a = np.abs(x)
    over = a > k
    y = x.copy()
    y[over] = np.sign(x[over]) * (k + (c - k) * np.tanh((a[over] - k) / (c - k)))
    return f32(y)


def fit(x: np.ndarray, rms_db: float, ceiling_db: float = -1.0, over_db: float = 4.0) -> np.ndarray:
    """Scale to a target RMS; never let peaks exceed the ceiling (soft knee, at most over_db of squash)."""
    x = f32(x - x.mean(axis=0))
    r = float(np.sqrt(np.mean(mono(x) ** 2))) + 1e-12
    p = float(np.max(np.abs(x))) + 1e-12
    c = db(ceiling_db) * 0.995
    g = min(db(rms_db) / r, c * db(over_db) / p)
    return soft_ceiling(x * g, c)


def add_smpl_loop(path: Path, frames: int) -> None:
    """Append a RIFF `smpl` chunk with one forward loop over the whole file."""
    data = bytearray(path.read_bytes())
    header = struct.pack("<9I", 0, 0, int(1e9 / sf.info(str(path)).samplerate), 60, 0, 0, 0, 1, 0)
    loop = struct.pack("<6I", 0, 0, 0, frames, 0, 0)  # Godot treats loop_end as exclusive
    chunk = b"smpl" + struct.pack("<I", len(header) + len(loop)) + header + loop
    data += chunk
    struct.pack_into("<I", data, 4, len(data) - 8)
    path.write_bytes(bytes(data))


def write(name: str, x: np.ndarray, spec: dict) -> Path:
    path = OUT / f"{name}.wav"
    if spec["bed"]:
        x = f32(signal.resample(x, int(round(len(x) * BED_SR / SR)), axis=0))  # FFT resample: keeps it periodic
        sr = BED_SR
    else:
        sr = SR
        if not spec["loop"]:
            x = D.highpass(x, 22, 2)
            x = fade_tail(x, 0.01)
            x = np.concatenate([np.zeros(n(0.001), dtype=np.float32), x])  # start at exactly zero
    y = fit(x, spec["rms"], over_db=spec["over"])
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), y, sr, subtype="PCM_16")
    if spec["loop"] or spec["bed"]:
        add_smpl_loop(path, len(y))
    return path


def remove(path: Path) -> None:
    for p in (path, path.with_name(path.name + ".import")):
        if p.exists():
            p.unlink()


# =====================================================================================
# COMBAT
# =====================================================================================
@sound("pistol", variants=3, rms=-16.0, over=5.0)
def pistol(rng, v):
    crack_c = [2500, 3000, 3600][v]
    body_f = [80, 90, 72][v]
    clack_t = [0.046, 0.052, 0.041][v]
    out = zeros(0.75)
    # transient: 0-2 ms broadband click
    click = hp_burst(rng, 0.004, 1500, 0.0007)
    click[0] += 1.2
    put(out, click, 0.0, 1.0)
    # crack: band-passed noise burst, driven
    crack = burst(rng, 0.09, crack_c * 0.55, crack_c * 1.6, 0.011 + 0.002 * v, attack=0.0004, order=2)
    put(out, D.drive(crack * 2.5, 2.0), 0.0003, 0.75)
    hiss = hp_burst(rng, 0.06, 5000, 0.006)
    put(out, hiss, 0.0, 0.35)
    # body: pitch-drop punch with drive
    body = drop_sine(0.22, body_f * 2.6, body_f, 0.012, 0.055, harm=((2, 0.25),))
    put(out, D.drive(body * 1.8, 2.5), 0.0005, 0.95)
    sub = lp_burst(rng, 0.15, 180, 0.04, attack=0.001)
    put(out, sub, 0.0, 0.6)
    # mechanical slide clack
    cl = modal(rng, 0.08, np.array([1850, 3120, 4700, 6250]) * rng.uniform(0.95, 1.05),
               [0.012, 0.009, 0.007, 0.005], [0.6, 0.5, 0.35, 0.25])
    cl += hp_burst(rng, 0.02, 2500, 0.002)
    put(out, cl, clack_t, 0.22)
    put(out, modal(rng, 0.05, [2400, 4100], [0.006, 0.004], [0.5, 0.3]), clack_t + 0.028, 0.12)
    # outdoor slap + small room tail
    put(out, lp_burst(rng, 0.4, 900, 0.09, attack=0.01), 0.06, 0.08)
    return room(out, rng, size=[0.55, 0.5, 0.65][v], wet=0.14, damping=4500, predelay=0.006, tail=0.0)


@sound("enemy_shot", variants=2, rms=-17.0)
def enemy_shot(rng, v):
    length = n(0.55)
    f0, f1, ratio = [(1900, 260, 1.414), (1500, 210, 2.76)][v]
    t = t_axis(length)
    car = f1 + (f0 - f1) * np.exp(-t / 0.045)
    idx = 7.0 * np.exp(-t / 0.06) + 0.6
    zap = D.fm(car, length, ratio, idx) * env(length, 0.09, 0.001)
    sq = D.square(np.maximum(car * 0.5, 40), length, 0.3) * env(length, 0.05, 0.001)
    out = zeros(0.55)
    put(out, zap, 0, 0.8)
    put(out, D.lowpass(sq, 2500), 0, 0.3)
    put(out, burst(rng, 0.12, 600, 4500, 0.018, attack=0.0005), 0, 0.6)
    put(out, drop_sine(0.18, 180, 55, 0.02, 0.05), 0, 0.6)
    put(out, hp_burst(rng, 0.006, 3000, 0.001), 0, 0.6)
    y = D.delay(out, [0.085, 0.07][v], feedback=0.3, wet=0.18, taps=3, damping=3000)
    return room(y, rng, size=0.5, wet=0.15, damping=5000, tail=0.0)


@sound("whiz", variants=3, rms=-21.0)
def whiz(rng, v):
    dur = [0.22, 0.27, 0.31][v]
    fhi, flo = [(5600, 1900), (4600, 1500), (6400, 2300)][v]
    length = n(dur + 0.05)
    t = t_axis(length)
    peak_t = dur * rng.uniform(0.38, 0.48)
    # doppler: pitch falls through the closest approach (tanh S-curve)
    s = 0.5 * (1 - np.tanh((t - peak_t) / (dur * 0.12)))
    fc = flo * (fhi / flo) ** s
    # amplitude: 1/distance-ish bump peaked at closest approach, steeper attack
    d = np.where(t < peak_t, (peak_t - t) / (dur * 0.18), (t - peak_t) / (dur * 0.30))
    amp = f32(1 / (1 + d ** 2))
    band = stft_filter(wn(rng, length), fc, mode="band", bw=0.18, nper=256) * amp
    tone = D.sine(fc * 0.93, length) * amp * 0.35
    hiss = D.highpass(wn(rng, length), 6500, 2) * amp ** 1.5 * 0.4
    y = band * 3.0 + tone + hiss
    return fade_tail(y, 0.04)


@sound("casing", variants=4, rms=-25.0)
def casing(rng, v):
    scale = [1.0, 1.12, 0.93, 1.06][v]
    out = zeros(0.5)
    base = np.array([3150, 4870, 6620, 8450, 9900]) * scale
    t_hit = 0.0
    amp = 1.0
    for k in range(3):
        fr = base * rng.uniform(0.985, 1.015, len(base))
        am = rng.uniform(0.3, 1.0, len(base)) * np.array([1.0, 0.8, 0.6, 0.45, 0.3])
        dec = np.array([0.06, 0.045, 0.035, 0.025, 0.02]) * rng.uniform(0.8, 1.2)
        tink = modal(rng, 0.25, fr, dec, am) + hp_burst(rng, 0.006, 4000, 0.0008) * 0.6
        put(out, tink, t_hit, amp)
        t_hit += rng.uniform(0.08, 0.14) * (0.7 ** k)
        amp *= rng.uniform(0.35, 0.55)
    return room(out, rng, size=0.3, wet=0.12, damping=8000, tail=0.0)


@sound("mag_out", rms=-23.0)
def mag_out(rng, v):
    out = zeros(0.35)
    put(out, hp_burst(rng, 0.01, 2500, 0.0015) + modal(rng, 0.04, [2900, 5100], [0.006, 0.004], [0.5, 0.3]), 0, 0.8)
    slide = burst(rng, 0.11, 900, 4500, 0.05, attack=0.03) * f32(1 + 0.5 * np.sin(TAU * 70 * t_axis(n(0.11))))
    put(out, slide, 0.012, 0.5)
    put(out, modal(rng, 0.15, [1250, 2380, 3900], [0.03, 0.02, 0.012], [0.6, 0.4, 0.25]), 0.11, 0.35)
    put(out, lp_burst(rng, 0.05, 600, 0.01), 0.11, 0.3)
    return room(out, rng, size=0.25, wet=0.1, tail=0.0)


@sound("mag_in", rms=-20.0)
def mag_in(rng, v):
    out = zeros(0.32)
    put(out, burst(rng, 0.06, 1000, 5000, 0.03, attack=0.02), 0, 0.35)
    latch = modal(rng, 0.15, [1180, 2620, 4050, 5600], [0.03, 0.02, 0.012, 0.008], [0.7, 0.55, 0.35, 0.2])
    put(out, latch + hp_burst(rng, 0.01, 2000, 0.0015) * 1.2, 0.055, 0.9)
    put(out, drop_sine(0.1, 420, 210, 0.01, 0.02), 0.055, 0.6)
    put(out, modal(rng, 0.06, [3400, 6100], [0.008, 0.005], [0.5, 0.3]), 0.075, 0.25)
    return room(out, rng, size=0.25, wet=0.1, tail=0.0)


@sound("slide", rms=-19.0)
def slide(rng, v):
    out = zeros(0.35)
    put(out, burst(rng, 0.035, 1500, 6000, 0.015, attack=0.012), 0, 0.3)
    clack = modal(rng, 0.2, [1520, 2930, 4420, 6050, 7700], [0.035, 0.025, 0.016, 0.01, 0.007],
                  [0.7, 0.6, 0.45, 0.3, 0.2])
    put(out, clack + hp_burst(rng, 0.012, 1800, 0.0015) * 1.4, 0.03, 1.0)
    put(out, drop_sine(0.1, 380, 170, 0.008, 0.025), 0.03, 0.6)
    return room(out, rng, size=0.28, wet=0.12, tail=0.0)


@sound("dry_fire", rms=-26.0)
def dry_fire(rng, v):
    out = zeros(0.16)
    put(out, burst(rng, 0.008, 1500, 7000, 0.0012), 0, 1.0)
    put(out, modal(rng, 0.08, [3050, 5480, 7300], [0.012, 0.007, 0.005], [0.6, 0.4, 0.25]), 0, 0.5)
    put(out, drop_sine(0.05, 600, 300, 0.005, 0.01), 0, 0.3)
    return out


@sound("hit", rms=-23.0)
def hit(rng, v):
    out = zeros(0.2)
    put(out, burst(rng, 0.03, 1000, 5500, 0.005), 0, 0.9)
    length = n(0.12)
    t = t_axis(length)
    put(out, D.sine(900 + 600 * np.exp(-t / 0.01), length) * env(length, 0.025, 0.0005), 0, 0.6)
    put(out, drop_sine(0.12, 260, 150, 0.01, 0.03), 0, 0.7)
    put(out, lp_burst(rng, 0.08, 700, 0.02), 0.002, 0.5)
    return out


@sound("headshot", rms=-21.0)
def headshot(rng, v):
    out = zeros(0.75)
    put(out, bell(rng, 0.7, 2960, 0.32, ratios=(1.0, 2.0, 2.76, 5.4), amps=(1.0, 0.25, 0.4, 0.15)), 0.004, 0.8)
    length = n(0.25)
    put(out, fm_tone(0.25, 4440, 1.41, 3.0 * env(length, 0.03), 0.06), 0.004, 0.25)
    put(out, hp_burst(rng, 0.01, 3000, 0.0015), 0, 0.6)
    put(out, drop_sine(0.1, 300, 180, 0.01, 0.025), 0, 0.5)
    return room(out, rng, size=0.6, wet=0.12, damping=9000, tail=0.0)


@sound("kill", variants=2, rms=-18.0)
def kill(rng, v):
    out = zeros(1.4)
    put(out, D.drive(drop_sine(0.3, 140, 42, 0.04, 0.11) * 1.5, 2.0), 0, 0.85)
    put(out, hp_burst(rng, 0.1, [3000, 2400][v], 0.03), 0, 0.7)
    put(out, grains(rng, 0.7, 260, 2500, 12000, glen=(0.001, 0.004), spread=0.6, density_decay=0.12), 0.0, 0.55)
    for _ in range(16):
        f = math.exp(rng.uniform(math.log(2200), math.log(9000)))
        dec = rng.uniform(0.12, 0.55)
        put(out, modal(rng, dec * 4, [f, f * rng.uniform(2.3, 2.9)], [dec, dec * 0.4], [1.0, 0.3]),
            rng.exponential(0.06), rng.uniform(0.08, 0.2))
    put(out, bell(rng, 1.2, [1760, 1975][v], 0.5, ratios=(1.0, 1.5, 2.0, 3.0), amps=(0.6, 0.4, 0.25, 0.15)), 0.01, 0.18)
    return room(out, rng, size=1.3, wet=0.3, damping=9000, predelay=0.012, tail=0.0)


@sound("armor_hit", variants=2, rms=-19.0)
def armor_hit(rng, v):
    base = [1180, 1020][v]
    out = zeros(0.5)
    ratios = np.array([1.0, 2.32, 3.51, 5.0, 6.8])
    put(out, modal(rng, 0.45, base * ratios * rng.uniform(0.98, 1.02, 5), [0.16, 0.1, 0.07, 0.045, 0.03],
                   [1.0, 0.6, 0.4, 0.25, 0.15]), 0.002, 0.7)
    put(out, hp_burst(rng, 0.015, 2500, 0.002), 0, 0.9)
    put(out, drop_sine(0.12, 520, 300, 0.01, 0.03), 0, 0.5)
    put(out, burst(rng, 0.05, 1500, 6000, 0.008), 0, 0.4)
    return room(out, rng, size=0.4, wet=0.15, damping=7000, tail=0.0)


@sound("armor_break", rms=-17.0)
def armor_break(rng, v):
    out = zeros(1.2)
    put(out, modal(rng, 0.8, np.array([380, 905, 1480, 2290, 3410]) * rng.uniform(0.97, 1.03, 5),
                   [0.3, 0.2, 0.13, 0.09, 0.06], [1.0, 0.75, 0.5, 0.35, 0.2]), 0.002, 0.6)
    crunch = D.drive(burst(rng, 0.3, 300, 3500, 0.06) * 3, 2.5)
    crunch *= f32(0.6 + 0.4 * np.abs(np.sin(TAU * 38 * t_axis(len(crunch)))))
    put(out, crunch, 0, 0.6)
    put(out, D.drive(drop_sine(0.3, 150, 50, 0.03, 0.1) * 1.5, 2.0), 0, 0.8)
    put(out, hp_burst(rng, 0.008, 2000, 0.0015), 0, 0.8)
    for k in range(10):
        f = rng.uniform(2800, 7000)
        put(out, modal(rng, 0.15, [f, f * 2.4], [0.035, 0.015], [1.0, 0.3]), 0.06 + k * rng.uniform(0.03, 0.07),
            rng.uniform(0.12, 0.3) * (0.9 ** k))
    return room(out, rng, size=0.9, wet=0.22, damping=6000, tail=0.0)


@sound("telegraph", rms=-22.0)
def telegraph(rng, v):
    dur = 0.72
    length = n(dur)
    t = t_axis(length)
    f = D.glide(320, 1900, length, curve=0.75)
    trem_rate = 9 + 28 * (t / dur) ** 1.5
    trem = 0.65 + 0.35 * np.sin(TAU * np.cumsum(trem_rate) / SR)
    idx = 0.5 + 3.5 * (t / dur) ** 2
    core = D.fm(f, length, 2.0, idx) * 0.6 + D.lowpass(D.saw(f, length), 5000) * 0.25
    hiss = stft_filter(wn(rng, length), f * 2, mode="band", bw=0.4) * 1.5
    amp = (t / dur) ** 0.6
    y = f32((core + hiss * 0.5) * trem * amp)
    y[-n(0.025):] *= np.linspace(1, 0, n(0.025), dtype=np.float32)
    out = zeros(dur + 0.25)
    put(out, y, 0)
    put(out, hp_burst(rng, 0.01, 2000, 0.002), dur - 0.02, 0.3)
    return room(out, rng, size=0.35, wet=0.12, tail=0.0)


@sound("spawn", rms=-22.0)
def spawn(rng, v):
    out = zeros(1.1)
    sw = 0.45
    length = n(sw)
    swell = stft_filter(wn(rng, length), lambda t: 300 * (8000 / 300) ** (t / sw), mode="low", order=2)
    swell *= f32((t_axis(length) / sw) ** 3)
    put(out, swell, 0, 0.6)
    for k in range(18):
        f = rng.uniform(900, 5000)
        put(out, fm_tone(0.06, f, rng.choice([1.5, 2.0, 3.0]), 2.0, 0.015), sw + rng.uniform(-0.05, 0.3), rng.uniform(0.15, 0.35))
    put(out, drop_sine(0.3, 200, 70, 0.03, 0.08), sw, 0.8)
    length2 = n(0.6)
    put(out, D.sine(D.glide(500, 1500, length2, 0.5), length2) * env(length2, 0.15, 0.005), sw, 0.25)
    return room(out, rng, size=0.8, wet=0.25, damping=8000, tail=0.0)


@sound("clear", rms=-20.0)
def clear(rng, v):
    out = zeros(2.6)
    # A-major supersaw swell with an opening filter
    chord = [D.midi_hz(D.note(nm)) for nm in ("A3", "E4", "A4", "C#5", "E5")]
    length = n(2.2)
    pad = sum(D.supersaw(f, length, voices=5, detune_cents=14, rng=rng) for f in chord) / len(chord)
    pad = stft_filter(pad, lambda t: 500 + 5000 * (1 - np.exp(-t / 0.35)), mode="low", order=2, nper=1024)
    pad *= D.adsr(length, a=0.02, d=0.4, s=0.55, r=1.0, gate=0.9)
    put(out, pad, 0, 0.5)
    for i, nm in enumerate(("A5", "C#6", "E6", "A6")):
        put(out, bell(rng, 1.0, D.midi_hz(D.note(nm)), 0.4, ratios=(1.0, 2.0, 3.0, 4.07), amps=(1, 0.3, 0.15, 0.08)),
            0.02 + 0.075 * i, 0.35)
    put(out, drop_sine(0.6, 110, D.midi_hz(D.note("A1")), 0.04, 0.25), 0, 0.6)
    put(out, hp_burst(rng, 0.4, 6000, 0.12, attack=0.002), 0, 0.12)
    y = D.delay(out, 0.242, feedback=0.3, wet=0.2, taps=4, damping=4000)
    return room(y, rng, size=1.4, wet=0.25, damping=7000, tail=0.0)


@sound("hurt", variants=2, rms=-17.0)
def hurt(rng, v):
    out = zeros(0.5)
    put(out, D.drive(drop_sine(0.3, [130, 110][v], [55, 48][v], 0.035, 0.09) * 2, 2.5), 0, 1.0)
    put(out, lp_burst(rng, 0.15, 900, 0.04), 0, 0.7)
    put(out, D.drive(burst(rng, 0.08, 600, 3200, 0.022) * 3, 3.0), 0.003, 0.35)
    length = n(0.12)
    t = t_axis(length)
    zap = D.fm(250 + [900, 1200][v] * np.exp(-t / 0.02), length, 1.5, 4 * np.exp(-t / 0.03)) * env(length, 0.035)
    put(out, zap, 0.01, 0.18)
    return room(out, rng, size=0.3, wet=0.1, tail=0.0)


# =====================================================================================
# MOVEMENT
# =====================================================================================
@sound("dash", rms=-20.0)
def dash(rng, v):
    dur = 0.45
    length = n(dur)
    fc = lambda t: np.where(t < 0.1, 500 * (2800 / 500) ** (t / 0.1), 2800 * (700 / 2800) ** ((t - 0.1) / (dur - 0.1)))
    air = stft_filter(wn(rng, length), fc, mode="band", bw=0.9) * env(length, 0.13, attack=0.03)
    out = zeros(dur + 0.1)
    put(out, air, 0, 1.6)
    put(out, drop_sine(0.15, 110, 45, 0.02, 0.05), 0.01, 0.35)
    l2 = n(0.25)
    put(out, D.fm(D.glide(300, 1200, l2, 0.7), l2, 2.0, 1.5) * env(l2, 0.06, 0.01), 0.0, 0.1)
    return out


@sound("jump", rms=-27.0)
def jump(rng, v):
    out = zeros(0.28)
    put(out, burst(rng, 0.05, 1500, 6000, 0.012), 0, 0.6)
    put(out, drop_sine(0.08, 150, 75, 0.01, 0.025), 0, 0.6)
    put(out, burst(rng, 0.15, 600, 4000, 0.05, attack=0.02), 0.01, 0.4)
    return out


@sound("land", variants=2, rms=-21.0)
def land(rng, v):
    out = zeros(0.5)
    put(out, D.drive(drop_sine(0.25, [115, 100][v], [45, 40][v], 0.03, 0.08) * 1.6, 2.0), 0, 1.0)
    put(out, lp_burst(rng, 0.15, 600, 0.05), 0, 0.6)
    put(out, burst(rng, 0.04, 800, 4000, 0.01), 0, 0.5)
    for _ in range(4):
        f = rng.uniform(3000, 6000)
        put(out, modal(rng, 0.05, [f, f * 2.2], [0.01, 0.005], [1, 0.3]), rng.uniform(0.02, 0.12), rng.uniform(0.05, 0.12))
    put(out, burst(rng, 0.2, 700, 4500, 0.05, attack=0.015), 0.01, 0.25)
    return out


@sound("cloth", rms=-30.0)
def cloth(rng, v):
    out = zeros(0.45)
    put(out, grains(rng, 0.45, 14, 900, 6000, glen=(0.02, 0.08), spread=0.3), 0, 1.0)
    put(out, burst(rng, 0.35, 500, 3000, 0.12, attack=0.06), 0, 0.3)
    return out


def _heel_toe(rng, make, gap):
    out = zeros(0.5)
    put(out, make(rng, 1.0), 0, 1.0)
    put(out, make(rng, 0.6), gap, rng.uniform(0.45, 0.7))
    return out


def _step_concrete(rng, v):
    def hitf(r, s):
        y = lp_burst(r, 0.12, 1000, 0.016, attack=0.0008) + drop_sine(0.08, 130, 75, 0.012, 0.018) * 0.7 * s
        return y + grains(r, 0.1, 10, 2500, 9000, glen=(0.001, 0.004), spread=0.04) * 0.25
    return _heel_toe(rng, hitf, rng.uniform(0.05, 0.075))


def _step_metal(rng, v):
    base = np.array([520, 1340, 2210, 3480, 4900]) * rng.uniform(0.92, 1.08)

    def hitf(r, s):
        ring = modal(r, 0.4, base * r.uniform(0.98, 1.02, 5), [0.11, 0.08, 0.055, 0.04, 0.03],
                     r.uniform(0.3, 1.0, 5) * np.array([1, .7, .5, .35, .2]))
        return ring * 0.45 + burst(r, 0.01, 1000, 5000, 0.0015) * 0.5 + drop_sine(0.08, 260, 200, 0.01, 0.04) * 0.5
    return _heel_toe(rng, hitf, rng.uniform(0.05, 0.07))


def _step_tile(rng, v):
    def hitf(r, s):
        return (burst(r, 0.02, 1200, 5000, 0.003) * 0.5 + modal(r, 0.08, [1250 * r.uniform(.9, 1.1), 2600 * r.uniform(.9, 1.1), 4100],
                                                                 [0.02, 0.015, 0.008], [0.35, 0.3, 0.15])
                + lp_burst(r, 0.05, 500, 0.008) * 0.8)
    return room(_heel_toe(rng, hitf, rng.uniform(0.05, 0.07)), rng, size=0.4, wet=0.3, damping=7000, tail=0.0)


def _step_grass(rng, v):
    def hitf(r, s):
        return grains(r, 0.2, 12, 1000, 7000, glen=(0.008, 0.035), spread=0.1) * 0.8 + lp_burst(r, 0.06, 250, 0.02) * 0.6
    return _heel_toe(rng, hitf, rng.uniform(0.06, 0.09))


def _step_wood(rng, v):
    base = np.array([190, 410, 730, 1150]) * rng.uniform(0.9, 1.1)

    def hitf(r, s):
        knock = modal(r, 0.2, base * r.uniform(0.97, 1.03, 4), [0.05, 0.035, 0.02, 0.015], [1, 0.7, 0.45, 0.3])
        return knock * 0.6 + burst(r, 0.03, 150, 2500, 0.01) * 0.8
    return _heel_toe(rng, hitf, rng.uniform(0.05, 0.075))


for _surf, _fn, _rms in (("concrete", _step_concrete, -27.0), ("metal", _step_metal, -26.0), ("tile", _step_tile, -27.0),
                         ("grass", _step_grass, -29.0), ("wood", _step_wood, -27.0)):
    sound(f"step_{_surf}", variants=4, rms=_rms)(_fn)


# =====================================================================================
# SURGE
# =====================================================================================
@sound("surge_in", rms=-16.0)
def surge_in(rng, v):
    out = zeros(2.5)
    sw = 0.38
    # reverse swell: a reversed reverb of a noise hit, building into the drop
    hit_ = hp_burst(rng, 0.05, 800, 0.01)
    rev = room(hit_, rng, size=sw, wet=1.0, damping=6000, tail=sw)[::-1][: n(sw)]
    rev = padto(f32(rev) * f32(np.linspace(0, 1, n(sw)) ** 2), n(sw))
    put(out, rev, 0, 2.0)
    # sub drop with drive
    length = n(1.3)
    t = t_axis(length)
    f = 35 + 190 * np.exp(-t / 0.18)
    sub = D.drive(D.sine(f, length) * env(length, 0.45, 0.004) * 1.6, 2.0)
    put(out, sub, sw, 1.0)
    # downward whoosh
    l2 = n(1.2)
    whoosh = stft_filter(wn(rng, l2), lambda tt: 3500 * (180 / 3500) ** np.clip(tt / 0.9, 0, 1), mode="band", bw=1.0)
    put(out, whoosh * env(l2, 0.35, 0.01), sw - 0.02, 1.0)
    # tape-stop chord
    l3 = n(1.0)
    ch = sum(D.supersaw(D.midi_hz(D.note(nm)) * (0.35 + 0.65 * np.exp(-t_axis(l3) / 0.25)), l3, voices=5, rng=rng)
             for nm in ("A2", "E3", "A3"))
    put(out, D.lowpass(ch, 1800) * env(l3, 0.3, 0.002), sw, 0.12)
    put(out, hp_burst(rng, 0.01, 1000, 0.002), sw, 0.4)
    return room(out, rng, size=1.0, wet=0.2, damping=4000, tail=0.0)


@sound("surge_loop", rms=-22.0, loop=True)
def surge_loop(rng, v):
    L = int(round(2 * 60 / 70 * SR))  # two heartbeats at 70 BPM
    buf = np.zeros(L, dtype=np.float32)
    for k in range(2):
        start = k * L / 2 / SR
        lub = drop_sine(0.3, 95, 40, 0.03, 0.075) + lp_burst(rng, 0.1, 180, 0.03) * 0.5
        dub = drop_sine(0.3, 105, 46, 0.025, 0.06) + lp_burst(rng, 0.1, 220, 0.025) * 0.4
        circ_place(buf, lub, start, 1.0)
        circ_place(buf, dub, start + 0.29, 0.65)
    beat = np.zeros(L, dtype=np.float32)
    for k in range(2):
        circ_place(beat, env(n(0.6), 0.18, 0.03), k * L / 2 / SR)
    drone = (psine(L, pfreq(55, L)) + 0.35 * psine(L, pfreq(110, L)) + 0.15 * psaw(L, pfreq(27.5, L))) * 0.18
    drone = pfilter(drone, 0, 300) * f32(0.75 + 0.25 * beat)
    rush = pnoise(L, rng, 30, 220, order=3) * 0.12 * f32(0.6 + 0.8 * beat)
    return D.drive(buf + drone + rush, 1.2)


@sound("surge_out", rms=-19.0)
def surge_out(rng, v):
    out = zeros(1.0)
    l1 = n(0.7)
    whoosh = stft_filter(wn(rng, l1), lambda t: 200 * (5000 / 200) ** np.clip(t / 0.45, 0, 1), mode="band", bw=0.9)
    put(out, whoosh * env(l1, 0.2, attack=0.08), 0, 1.2)
    length = n(0.6)
    t = t_axis(length)
    put(out, D.sine(D.glide(60, 420, length, 1.3), length) * f32(np.sin(np.pi * t / 0.6) ** 1.5), 0, 0.5)
    put(out, bell(rng, 0.6, 1320, 0.2, ratios=(1.0, 2.0, 3.0), amps=(1, .3, .15)), 0.42, 0.12)
    return room(out, rng, size=0.7, wet=0.2, damping=7000, tail=0.0)


# =====================================================================================
# WORLD
# =====================================================================================
@sound("door", rms=-20.0)
def door(rng, v):
    out = zeros(1.25)
    put(out, burst(rng, 0.25, 2500, 9000, 0.08, attack=0.005), 0, 0.35)  # pneumatic release
    put(out, drop_sine(0.08, 300, 160, 0.01, 0.02), 0, 0.4)
    mlen = n(0.75)
    t = t_axis(mlen)
    f = 170 + 90 * (1 - np.exp(-t / 0.12)) - 40 * np.clip((t - 0.55) / 0.2, 0, 1)
    motor = D.lowpass(D.saw(f, mlen) + 0.5 * D.square(f * 2, mlen, 0.3), 1600)
    motor *= f32(np.clip(t / 0.05, 0, 1) * np.clip((0.75 - t) / 0.08, 0, 1))
    put(out, motor, 0.05, 0.35)
    put(out, burst(rng, 0.75, 400, 2500, 10.0) * f32(np.clip(t / 0.05, 0, 1) * np.clip((0.75 - t) / 0.08, 0, 1)), 0.05, 0.25)
    put(out, drop_sine(0.25, 160, 65, 0.02, 0.07) + modal(rng, 0.3, [480, 1130, 1990], [0.08, 0.05, 0.03], [.5, .35, .2]),
        0.8, 0.9)
    put(out, hp_burst(rng, 0.01, 1500, 0.002), 0.8, 0.5)
    return room(out, rng, size=0.5, wet=0.15, tail=0.0)


@sound("swing_creak", rms=-24.0)
def swing_creak(rng, v):
    dur = 0.9
    length = n(dur)
    t = t_axis(length)
    rate = 55 + 75 * np.sin(np.pi * t / dur) ** 0.7  # stick-slip rate rises then falls
    rate = rate * (1 + 0.08 * D.lowpass(wn(rng, length), 30))
    ph = np.cumsum(rate) / SR
    pulses = np.zeros(length, dtype=np.float32)
    idx = np.nonzero(np.diff(np.floor(ph)) > 0)[0]
    pulses[idx] = rng.uniform(0.6, 1.0, len(idx))
    body = (D.bandpass(pulses, 450, 800, 2) * 1.0 + D.bandpass(pulses, 1200, 1700, 2) * 0.6
            + D.bandpass(pulses, 2600, 3200, 2) * 0.25)
    amp = f32(np.sin(np.pi * t / dur) ** 0.8)
    return room(body * amp, rng, size=0.4, wet=0.15, tail=0.0)


@sound("buzz_neon", rms=-27.0, loop=True)
def buzz_neon(rng, v):
    L = 2 * SR
    t = t_axis(L)
    hum = psaw(L, 120.0) * 0.35 + psine(L, 120.0) * 0.5 + psine(L, 240.0) * 0.25 + psine(L, 60.0) * 0.15
    hum = pfilter(hum, 80, 2500)
    arc = pfilter(pnoise(L, rng, 3000, 9000) * f32(np.abs(np.sin(TAU * 60 * t)) ** 10), 2000, None) * 0.07
    buf = f32(hum + arc)
    for _ in range(3):
        at = rng.uniform(0, 2)
        sp = burst(rng, 0.08, 1500, 8000, 0.015) * f32(rng.random(n(0.08)) < 0.3)
        circ_place(buf, sp, at, 0.15)
    return buf * penv(L, rng, 3.0, 0.1)


@sound("elevator_ding", rms=-22.0)
def elevator_ding(rng, v):
    """Soft two-tone arrival chime (high then low), glassy bells in a small lobby room."""
    out = zeros(2.2)
    put(out, bell(rng, 1.6, 1318.5, 0.9), 0.0, 0.7)   # E6
    put(out, bell(rng, 1.8, 1046.5, 1.1), 0.32, 0.8)  # C6
    put(out, fm_tone(1.4, 523.25, 2.0, 0.6, 0.7), 0.32, 0.12)
    return room(out, rng, size=0.8, wet=0.25, tail=0.0)


@sound("elevator_hum", rms=-24.0, loop=True)
def elevator_hum(rng, v):
    """Seamless 4 s loop: motor whirr (periodic tones) + cable/air rush + soft wind."""
    L = 4 * SR
    motor = 0.5 * psine(L, 96) + 0.25 * psine(L, 192) + 0.12 * psine(L, 288)
    motor = motor * (1 + 0.08 * penv(L, rng, 1.0, 1.0))
    whine = 0.08 * psine(L, 1440) * (0.6 + 0.4 * penv(L, rng, 0.5, 1.0))
    rush = pnoise(L, rng, 150, 2200, tilt=-2) * 0.35 * (0.7 + 0.3 * penv(L, rng, 0.75, 1.0))
    wind = pnoise(L, rng, 300, 4000, tilt=-1) * 0.18 * penv(L, rng, 0.5, 1.0)
    return f32(motor + whine + rush + wind)


@sound("radio_squelch", variants=3, rms=-24.0)
def radio_squelch(rng, v):
    """Push-to-talk click + band-limited static burst (plays before radio chatter lines)."""
    out = zeros(0.35)
    put(out, hp_burst(rng, 0.008, 2000, 0.002), 0.0, 0.6)
    static = burst(rng, 0.22, 900 + 120 * v, 3200 - 200 * v, 0.06, attack=0.004)
    put(out, D.drive(static, 3.0), 0.01, 0.55)
    put(out, drop_sine(0.05, 1800 + 150 * v, 1200, 0.01, 0.02), 0.0, 0.25)
    put(out, hp_burst(rng, 0.006, 2500, 0.002), 0.24 + 0.02 * v, 0.4)
    return out


@sound("train_rumble", rms=-20.0, loop=True)
def train_rumble(rng, v):
    L = 4 * SR
    buf = pnoise(L, rng, 25, 320, tilt=-3) * 0.5 * penv(L, rng, 2.0, 0.3)
    for bog in (0.0, 2.0):
        for k in range(2):
            clack = burst(rng, 0.15, 80, 1500, 0.03) + modal(rng, 0.2, [180, 420, 1150], [0.05, 0.04, 0.02], [1, .6, .3])
            circ_place(buf, clack, bog + 0.13 * k + rng.uniform(0, 0.01), 0.6)
    rattle = pnoise(L, rng, 1000, 4000) * penv(L, rng, 8.0, 0.8) * 0.06
    squeal = psine(L, pfreq(2900, L)) * pgate(L, rng, 0.8, 0.3) * 0.03
    motor = (psine(L, pfreq(110, L)) + 0.4 * psine(L, pfreq(220, L)) + 0.2 * psine(L, pfreq(330, L))) * 0.08
    return f32(buf + rattle + squeal + motor)


@sound("water_lap", rms=-25.0, loop=True)
def water_lap(rng, v):
    L = 6 * SR
    buf = pnoise(L, rng, 100, 900) * 0.15 * penv(L, rng, 0.6, 0.5)
    at = 0.0
    while at < 6.0:
        slap = burst(rng, 0.4, rng.uniform(150, 300), rng.uniform(700, 1500), rng.uniform(0.07, 0.18), attack=rng.uniform(0.01, 0.04))
        circ_place(buf, slap, at, rng.uniform(0.4, 1.0))
        if rng.random() < 0.5:
            bl = n(rng.uniform(0.03, 0.06))
            bloop = D.sine(D.glide(rng.uniform(250, 400), rng.uniform(600, 900), bl), bl) * f32(np.sin(np.pi * np.linspace(0, 1, bl)))
            circ_place(buf, bloop, at + rng.uniform(0.05, 0.2), rng.uniform(0.1, 0.25))
        at += rng.uniform(0.3, 0.9)
    return mono(circ_reverb(buf, rng, size=0.6, wet=0.2, damping=3000))


# =====================================================================================
# ARSENAL (spec 19): rifle, shotgun, blade, grenades
# =====================================================================================
@sound("rifle", variants=3, rms=-16.5, over=5.0)
def rifle(rng, v):
    """Tighter and snappier than the pistol: a hard crack, short punch, quick bolt tick."""
    crack_c = [3400, 3900, 3100][v]
    body_f = [105, 118, 98][v]
    out = zeros(0.5)
    click = hp_burst(rng, 0.003, 2500, 0.0005)
    click[0] += 1.4
    put(out, click, 0.0, 1.0)
    crack = burst(rng, 0.05, crack_c * 0.5, crack_c * 1.9, 0.006 + 0.001 * v, attack=0.0003, order=2)
    put(out, D.drive(crack * 3.0, 2.5), 0.0002, 0.9)
    put(out, hp_burst(rng, 0.035, 6000, 0.004), 0.0, 0.4)
    body = drop_sine(0.12, body_f * 3.0, body_f, 0.007, 0.03, harm=((2, 0.3),))
    put(out, D.drive(body * 2.0, 2.8), 0.0004, 0.85)
    put(out, lp_burst(rng, 0.08, 220, 0.022, attack=0.0008), 0.0, 0.55)
    tick_t = [0.028, 0.032, 0.025][v]
    tk = modal(rng, 0.05, np.array([2600, 4300, 6900]) * rng.uniform(0.96, 1.04), [0.007, 0.005, 0.003], [0.6, 0.4, 0.25])
    put(out, tk + hp_burst(rng, 0.01, 3000, 0.0012), tick_t, 0.18)
    put(out, lp_burst(rng, 0.25, 1100, 0.05, attack=0.006), 0.03, 0.07)
    return room(out, rng, size=[0.45, 0.4, 0.5][v], wet=0.12, damping=5000, predelay=0.005, tail=0.0)


@sound("shotgun", variants=2, rms=-14.0, over=6.0)
def shotgun(rng, v):
    """Huge boom: wide blast, deep driven punch, a long slap off the walls."""
    out = zeros(1.4)
    click = hp_burst(rng, 0.005, 1200, 0.001)
    click[0] += 1.5
    put(out, click, 0.0, 1.0)
    blast = burst(rng, 0.25, 200, 3200, 0.035, attack=0.0005, order=2)
    put(out, D.lowpass(D.drive(blast * 3.0, 3.0), 4500), 0.0, 0.9)
    put(out, hp_burst(rng, 0.08, 4000, 0.01), 0.0, 0.25)
    body = drop_sine(0.6, [190, 170][v], [44, 40][v], 0.025, 0.14, harm=((2, 0.35), (3, 0.12)))
    put(out, D.drive(body * 2.2, 3.0), 0.0005, 1.4)
    put(out, lp_burst(rng, 0.5, 140, 0.11, attack=0.002), 0.0, 1.3)
    put(out, burst(rng, 0.7, 250, 1800, 0.16, attack=0.02), 0.04, 0.22)
    put(out, lp_burst(rng, 0.9, 700, 0.22, attack=0.03), 0.09, 0.12)
    return room(out, rng, size=[1.0, 1.15][v], wet=0.24, damping=3800, predelay=0.012, tail=0.0)


def _clack(rng, base, scale=1.0, dec=1.0):
    fr = np.array(base) * scale * rng.uniform(0.97, 1.03)
    return modal(rng, 0.2, fr, [0.03 * dec, 0.022 * dec, 0.014 * dec, 0.009 * dec][:len(fr)],
                 [0.8, 0.6, 0.4, 0.25][:len(fr)]) + hp_burst(rng, 0.012, 1600, 0.0015) * 1.3


@sound("shotgun_pump", rms=-17.0)
def shotgun_pump(rng, v):
    out = zeros(0.5)
    # Back: rattle of the forend on the tube, then a heavy stop.
    put(out, burst(rng, 0.12, 700, 4200, 0.05, attack=0.03) * f32(1 + 0.6 * np.sin(TAU * 55 * t_axis(n(0.12)))), 0.0, 0.5)
    put(out, _clack(rng, [980, 1890, 3100, 4600]), 0.1, 0.9)
    put(out, drop_sine(0.1, 300, 140, 0.01, 0.03), 0.1, 0.6)
    # Forward: slide and the bolt slamming home.
    put(out, burst(rng, 0.09, 900, 5000, 0.04, attack=0.02), 0.17, 0.4)
    put(out, _clack(rng, [1250, 2380, 3650, 5200], dec=1.2), 0.25, 1.0)
    put(out, drop_sine(0.12, 360, 160, 0.01, 0.035), 0.25, 0.7)
    return room(out, rng, size=0.3, wet=0.12, tail=0.0)


@sound("shotgun_shell", rms=-22.0)
def shotgun_shell(rng, v):
    out = zeros(0.25)
    put(out, burst(rng, 0.05, 600, 3000, 0.02, attack=0.015), 0.0, 0.4)
    put(out, modal(rng, 0.1, [720, 1530, 2900], [0.02, 0.012, 0.008], [0.7, 0.4, 0.2]), 0.04, 0.7)
    put(out, _clack(rng, [2100, 3700, 5600], dec=0.5), 0.05, 0.5)
    return room(out, rng, size=0.22, wet=0.08, tail=0.0)


@sound("rifle_mag_out", rms=-22.0)
def rifle_mag_out(rng, v):
    out = zeros(0.4)
    put(out, _clack(rng, [2300, 3900, 5600], dec=0.4), 0.0, 0.7)
    slide_ = burst(rng, 0.14, 700, 3800, 0.06, attack=0.04) * f32(1 + 0.5 * np.sin(TAU * 48 * t_axis(n(0.14))))
    put(out, slide_, 0.015, 0.5)
    put(out, modal(rng, 0.15, [880, 1720, 2950], [0.03, 0.02, 0.012], [0.6, 0.4, 0.25]), 0.14, 0.35)
    return room(out, rng, size=0.25, wet=0.1, tail=0.0)


@sound("rifle_mag_in", rms=-19.0)
def rifle_mag_in(rng, v):
    out = zeros(0.36)
    put(out, burst(rng, 0.07, 800, 4500, 0.035, attack=0.025), 0, 0.35)
    put(out, _clack(rng, [940, 2110, 3340, 4800], dec=1.1), 0.065, 1.0)
    put(out, drop_sine(0.12, 360, 170, 0.01, 0.025), 0.065, 0.7)
    return room(out, rng, size=0.25, wet=0.1, tail=0.0)


@sound("rifle_bolt", rms=-19.0)
def rifle_bolt(rng, v):
    out = zeros(0.45)
    put(out, burst(rng, 0.1, 1200, 6000, 0.04, attack=0.05), 0.0, 0.35)
    put(out, _clack(rng, [1700, 3050, 4700], dec=0.6), 0.08, 0.6)
    put(out, _clack(rng, [1320, 2550, 3900, 5650], dec=1.1), 0.2, 1.0)
    put(out, drop_sine(0.1, 330, 150, 0.008, 0.025), 0.2, 0.6)
    return room(out, rng, size=0.28, wet=0.12, tail=0.0)


@sound("weapon_switch", rms=-25.0)
def weapon_switch(rng, v):
    out = zeros(0.3)
    put(out, grains(rng, 0.2, 8, 900, 5000, glen=(0.02, 0.06), spread=0.12), 0, 0.6)
    put(out, _clack(rng, [2600, 4400, 6300], dec=0.35), 0.06, 0.6)
    put(out, _clack(rng, [1900, 3300], dec=0.5), 0.13, 0.4)
    return out


@sound("melee_swing", rms=-18.0)
def melee_swing(rng, v):
    """Blade snaps out of the forearm (rising metallic schwing) and slices the air."""
    dur = 0.5
    out = zeros(dur)
    put(out, _clack(rng, [3100, 5200, 7400], dec=0.5), 0.0, 0.5)
    ln = n(0.3)
    t = t_axis(ln)
    ring = D.sine(D.glide(2400, 4800, ln, 0.5), ln) * env(ln, 0.12, 0.004)
    ring += 0.4 * D.sine(D.glide(3700, 7300, ln, 0.5), ln) * env(ln, 0.08, 0.004)
    put(out, ring, 0.0, 0.18)
    put(out, hp_burst(rng, 0.08, 5000, 0.02, attack=0.01) * f32(np.ones(n(0.08))), 0.0, 0.3)
    length = n(0.36)
    fc = lambda tt: 600 * (5200 / 600) ** np.clip(tt / 0.14, 0, 1) * np.where(tt > 0.14, (900 / 5200) ** ((tt - 0.14) / 0.22), 1)
    air = stft_filter(wn(rng, length), fc, mode="band", bw=0.8) * env(length, 0.09, attack=0.05)
    put(out, air, 0.03, 1.8)
    l2 = n(0.2)
    put(out, D.fm(D.glide(900, 260, l2, 0.6), l2, 1.5, 2.0) * env(l2, 0.05, 0.005), 0.06, 0.1)
    _ = t
    return out


@sound("melee_hit", rms=-15.0, over=5.0)
def melee_hit(rng, v):
    """Heavy blade impact: a thick punch, a glassy crunch and an electric zap."""
    out = zeros(0.7)
    put(out, D.drive(drop_sine(0.3, 220, 55, 0.02, 0.08, harm=((2, 0.3),)) * 2.0, 2.5), 0.0, 1.0)
    put(out, D.drive(burst(rng, 0.15, 400, 5000, 0.03) * 2.5, 2.0), 0.0, 0.8)
    put(out, grains(rng, 0.3, 90, 3000, 12000, glen=(0.001, 0.004), spread=0.18, density_decay=0.05), 0.0, 0.45)
    ln = n(0.25)
    zap = D.fm(D.glide(2200, 300, ln, 0.4), ln, 2.76, 6.0 * env(ln, 0.04) + 0.5) * env(ln, 0.07, 0.001)
    put(out, zap, 0.005, 0.35)
    put(out, bell(rng, 0.5, 3300, 0.18, ratios=(1.0, 2.4, 3.9), amps=(0.6, 0.3, 0.15)), 0.0, 0.15)
    return room(out, rng, size=0.5, wet=0.15, damping=6000, tail=0.0)


@sound("grenade_throw", rms=-22.0)
def grenade_throw(rng, v):
    out = zeros(0.5)
    put(out, modal(rng, 0.1, [3900, 6200, 8100], [0.012, 0.008, 0.005], [0.7, 0.4, 0.2]), 0.0, 0.5)  # pin
    put(out, modal(rng, 0.15, [1450, 2900], [0.03, 0.015], [0.5, 0.25]), 0.05, 0.35)  # spoon
    length = n(0.32)
    fc = lambda tt: 500 * (3000 / 500) ** np.clip(tt / 0.12, 0, 1) * np.where(tt > 0.12, (700 / 3000) ** ((tt - 0.12) / 0.2), 1)
    put(out, stft_filter(wn(rng, length), fc, mode="band", bw=0.9) * env(length, 0.1, attack=0.05), 0.08, 1.4)
    return out


@sound("grenade_bounce", variants=3, rms=-21.0)
def grenade_bounce(rng, v):
    base = [620, 700, 560][v]
    out = zeros(0.35)
    put(out, modal(rng, 0.3, np.array([base, base * 2.31, base * 3.9, base * 5.6]),
                   [0.05, 0.03, 0.018, 0.01], [0.8, 0.5, 0.3, 0.15]), 0.0, 0.8)
    put(out, burst(rng, 0.03, 300, 3500, 0.006), 0.0, 0.7)
    put(out, drop_sine(0.08, 260, 120, 0.008, 0.02), 0.0, 0.5)
    return room(out, rng, size=0.3, wet=0.1, tail=0.0)


@sound("grenade_explode", variants=2, rms=-13.0, over=7.0)
def grenade_explode(rng, v):
    """Big neon boom: blast and a driven punch, a sub drop, a downward synth zap, and
    a long sparkly tail of glassy grains and chimes."""
    out = zeros(3.2)
    click = hp_burst(rng, 0.006, 900, 0.0012)
    click[0] += 1.6
    put(out, click, 0.0, 1.0)
    put(out, D.lowpass(D.drive(burst(rng, 0.5, 120, 3500, 0.07, attack=0.0008) * 3.0, 3.0), 5000), 0.0, 0.85)
    put(out, D.drive(drop_sine(0.9, [150, 135][v], 32, 0.04, 0.3, harm=((2, 0.3),)) * 2.4, 2.5), 0.0, 1.4)
    # Sub drop: a long low sine sliding down.
    ls = n(1.6)
    sub = D.sine(D.glide(78, 26, ls, 0.6), ls) * env(ls, 0.55, 0.01)
    put(out, sub, 0.0, 1.3)
    put(out, lp_burst(rng, 1.4, 260, 0.35, attack=0.01), 0.0, 1.0)
    # Neon zap: FM sweep downward with a little delay.
    lz = n(0.7)
    zap = D.fm(D.glide([3200, 2600][v], 110, lz, 0.35), lz, [1.414, 2.0][v], 7.0 * env(lz, 0.2) + 0.8) * env(lz, 0.2, 0.002)
    put(out, D.delay(f32(zap), 0.09, feedback=0.35, wet=0.3, taps=4, damping=4000), 0.004, 0.32)
    put(out, burst(rng, 1.4, 300, 2500, 0.35, attack=0.04), 0.03, 0.25)
    # Sparkly tail.
    put(out, grains(rng, 2.6, 420, 3000, 14000, glen=(0.001, 0.005), spread=2.2, density_decay=0.55), 0.03, 0.28)
    for _ in range(18):
        f = math.exp(rng.uniform(math.log(2400), math.log(8500)))
        dec = rng.uniform(0.15, 0.6)
        put(out, modal(rng, dec * 4, [f, f * rng.uniform(2.3, 2.9)], [dec, dec * 0.4], [1.0, 0.3]),
            0.05 + rng.exponential(0.35), rng.uniform(0.05, 0.13))
    return room(out, rng, size=2.0, wet=0.3, damping=4500, predelay=0.02, tail=0.0)


# =====================================================================================
# STORY
# =====================================================================================
@sound("crash", rms=-14.0, over=6.0)
def crash(rng, v):
    out = zeros(4.0)
    put(out, D.drive(drop_sine(2.0, 85, 24, 0.25, 0.8, attack=0.002) * 2, 2.0), 0, 1.0)
    put(out, lp_burst(rng, 0.8, 2200, 0.15), 0, 0.9)
    for at in (0.0, 0.05, 0.16, 0.42):
        fr = np.sort(np.exp(rng.uniform(math.log(180), math.log(3200), 7)))
        put(out, modal(rng, 1.4, fr, rng.uniform(0.15, 0.7, 7), rng.uniform(0.3, 1.0, 7)), at, 0.35 if at else 0.5)
    crunch = D.drive(burst(rng, 1.0, 250, 3500, 0.25) * 3, 2.5)
    crunch *= f32(0.5 + 0.5 * np.abs(D.lowpass(wn(rng, len(crunch)), 50)) * 3)
    put(out, crunch, 0.01, 0.6)
    put(out, hp_burst(rng, 0.2, 3000, 0.05), 0.02, 0.6)
    put(out, grains(rng, 2.0, 500, 2500, 12000, glen=(0.001, 0.005), spread=1.8, density_decay=0.35), 0.02, 0.5)
    for _ in range(28):
        f = math.exp(rng.uniform(math.log(2500), math.log(9000)))
        dec = rng.uniform(0.08, 0.4)
        put(out, modal(rng, dec * 4, [f, f * 2.6], [dec, dec * .4], [1, .3]), rng.exponential(0.25), rng.uniform(0.05, 0.15))
    for _ in range(14):  # debris
        put(out, burst(rng, 0.1, 200, 3000, 0.02) + modal(rng, 0.1, [rng.uniform(600, 2500)], [0.03], [0.6]),
            rng.uniform(0.4, 2.4), rng.uniform(0.1, 0.35))
    return room(out, rng, size=1.8, wet=0.3, damping=5000, predelay=0.02, tail=0.0)


@sound("thump", rms=-16.0)
def thump(rng, v):
    out = zeros(0.65)
    put(out, D.drive(drop_sine(0.4, 105, 42, 0.04, 0.14) * 1.8, 2.0), 0, 1.0)
    put(out, lp_burst(rng, 0.2, 500, 0.08), 0, 0.7)
    put(out, modal(rng, 0.12, [220, 530], [0.03, 0.015], [1, .4]), 0, 0.4)
    return out


@sound("ringing", rms=-25.0)
def ringing(rng, v):
    dur = 8.5
    length = n(dur)
    t = t_axis(length)
    e = f32(np.clip(t / 0.25, 0, 1) * np.exp(-t / 2.8))
    tone = D.sine(6200, length) + D.sine(6207, length) * 0.8 + D.sine(3100, length) * 0.06
    hiss = D.bandpass(wn(rng, length), 5000, 8000) * 0.03
    return f32((tone + hiss) * e)


@sound("rev", rms=-16.0)
def rev(rng, v):
    dur = 1.7
    length = n(dur)
    t = t_axis(length)
    f = np.where(t < 0.35, 28 + 67 * np.sin(np.pi / 2 * np.clip(t / 0.35, 0, 1)) ** 1.5,
                 np.where(t < 0.6, 95, 36 + 59 * np.exp(-(t - 0.6) / 0.3)))
    f = f * (1 + 0.02 * D.lowpass(wn(rng, length), 20))
    pulse = D.saw(f, length) + 0.6 * D.square(f * 0.5, length, 0.25)
    body = stft_filter(D.drive(pulse * 2.0, 2.5), 300 + f * 14, mode="low", order=2, nper=1024)
    intake = stft_filter(wn(rng, length), 600 + f * 20, mode="band", bw=0.8, nper=1024) * 0.25
    y = f32((body + intake) * np.clip(t / 0.02, 0, 1) * np.clip((dur - t) / 0.25, 0, 1))
    out = zeros(dur + 0.2)
    put(out, y, 0)
    for _ in range(3):  # decel exhaust pops
        put(out, burst(rng, 0.05, 200, 3000, 0.01), rng.uniform(0.9, 1.5), 0.6)
    return room(out, rng, size=0.4, wet=0.12, tail=0.0)


@sound("tyre_screech", rms=-17.0, over=5.0)
def tyre_screech(rng, v):
    """Hard left at speed: stick-slip squeal cluster (1.5-3.5 kHz) over scrubbing hiss/road rumble."""
    dur = 1.65
    length = n(dur)
    t = t_axis(length)
    # quick attack, wavering sustain, ~0.3 s tail-off
    shape = f32(np.clip(t / 0.04, 0, 1) * np.clip((dur - t) / 0.3, 0, 1) ** 1.5)
    waver = f32(1 + 0.35 * D.lowpass(wn(rng, length), 6) * 8)
    chatter = f32(0.65 + 0.35 * np.tanh(D.lowpass(wn(rng, length), 70) * 25))
    # pitch: slight rise into the turn, sag as grip returns, plus fast irregular wobble
    base = 2100 + 250 * np.sin(np.pi * np.clip(t / dur, 0, 1)) - 200 * np.clip((t - 1.2) / 0.45, 0, 1)
    wob = 1 + 0.025 * D.lowpass(wn(rng, length), 25) * 6 + 0.008 * np.sin(TAU * 31 * t)
    squeal = np.zeros(length, dtype=np.float32)
    for ratio, amp in ((0.78, 0.35), (1.0, 1.0), (1.03, 0.55), (1.31, 0.4), (1.62, 0.3)):
        jit = 1 + 0.01 * D.lowpass(wn(rng, length), 15) * 5
        squeal += amp * D.sine(base * ratio * wob * jit, length, ph=rng.random() * TAU)
    squeal += 0.12 * D.sine(base * 2 * wob, length)  # bright upper edge
    squeal = D.drive(squeal * 0.8, 1.5) * chatter * np.clip(waver, 0.3, 1.6)
    hiss = D.bandpass(wn(rng, length), 1200, 7000) * 0.35 * chatter
    scrub = D.bandpass(wn(rng, length), 250, 1500) * 0.3
    rumble = D.lowpass(wn(rng, length), 160, order=4) * 0.6
    y = f32((squeal * 0.7 + hiss + scrub + rumble) * shape)
    out = zeros(dur + 0.15)
    put(out, y, 0)
    return room(out, rng, size=0.5, wet=0.12, tail=0.0)


@sound("engine_loop", rms=-18.0, loop=True)
def engine_loop(rng, v):
    L = 2 * SR
    f = pfreq(42, L)
    jitter = 1 + 0.01 * pnoise(L, rng, 0, 4, order=4)
    ph = pphase(L, f * jitter)
    y = np.zeros(L)
    for k in range(1, 13):
        y += (1 / k ** 0.8) * np.sin(TAU * k * ph + rng.random() * TAU)
    y += 0.5 * np.sin(TAU * 0.5 * ph)  # half-order roughness (84 cycles per loop, so 0.5*ph still wraps)
    firing = f32(((np.sin(TAU * ph) + 1) / 2) ** 4)
    roar = pnoise(L, rng, 100, 1800) * firing * 0.5
    road = pnoise(L, rng, 30, 400, tilt=-3) * 0.3
    return pfilter(f32(y * 0.3) + roar + road, 25, 2200)


@sound("rotor_loop", rms=-18.0, loop=True)
def rotor_loop(rng, v):
    L = int(1.2 * SR)
    buf = np.zeros(L, dtype=np.float32)
    for k in range(6):
        whop = lp_burst(rng, 0.18, 900, 0.04, attack=0.004) + drop_sine(0.15, 90, 60, 0.02, 0.04) * 0.8
        circ_place(buf, whop, k * 0.2, 1.0)
    whine = (psine(L, pfreq(2300, L)) + 0.4 * psine(L, pfreq(4600, L))) * 0.025
    tail = pfilter(psaw(L, pfreq(28, L)), 200, 1200) * 0.08
    wash = pnoise(L, rng, 80, 2500, tilt=-3) * 0.1
    return f32(buf + whine + tail + wash)


@sound("siren_loop", rms=-24.0, loop=True)
def siren_loop(rng, v):
    L = 4 * SR
    t = t_axis(L)
    f = 700 + 650 * (0.5 - 0.5 * np.cos(TAU * t / 4.0))
    y = psaw(L, f) * 0.5 + psine(L, f) * 0.5
    y = pfilter(y, 300, 2500)
    return mono(pfilter(circ_reverb(y, rng, size=1.6, wet=0.6, damping=3000, dry=0.6), 0, 3000))


def _kick():
    return drop_sine(0.35, 160, 48, 0.03, 0.2) + D.highpass(drop_sine(0.01, 3000, 2000, 0.01, 0.002), 1500) * 0.2


def _beat_loop(rng, bpm: float, bars: int):
    beat = 60.0 / bpm
    L = int(round(bars * 4 * beat * SR))
    return L, beat


@sound("club_loop", rms=-16.0, loop=True)
def club_loop(rng, v):
    L, beat = _beat_loop(rng, 124, 4)
    drums = np.zeros(L, dtype=np.float32)
    music = np.zeros(L, dtype=np.float32)
    kicks = []
    bass_notes = ["A1", "A1", "C2", "G1"]
    for b in range(16):
        t0 = b * beat
        kicks.append(t0)
        circ_place(drums, _kick(), t0, 1.0)
        circ_place(drums, hp_burst(rng, 0.2, 7000, 0.05), t0 + beat / 2, 0.07)
        for s in range(4):
            circ_place(drums, hp_burst(rng, 0.03, 9000, 0.008), t0 + s * beat / 4, 0.025 + 0.015 * (s == 2))
        if b % 2 == 1:
            clap = sum(burst(rng, 0.2, 900, 3000, 0.04 if k == 2 else 0.006) for k in range(3))
            circ_place(drums, clap, t0, 0.4)
        f = D.midi_hz(D.note(bass_notes[b // 4]))
        bl = n(beat * 0.45)
        bass = D.lowpass(D.saw(f, bl) + 0.5 * D.square(f * 0.5, bl), 700) * D.adsr(bl, 0.003, 0.08, 0.6, 0.05)
        circ_place(music, bass, t0 + beat / 2, 0.55)
    for bar in range(4):
        sl = n(0.3)
        stab = sum(D.supersaw(D.midi_hz(D.note(nm)), sl, voices=5, rng=rng) for nm in ("A3", "C4", "E4"))
        circ_place(music, D.lowpass(stab, 2200) * env(sl, 0.08, 0.003), bar * 4 * beat + 2.5 * beat, 0.18)
    music = mono(circ_reverb(music, rng, size=0.8, wet=0.15))
    g = np.ones(L, dtype=np.float32)
    rel = 1 - 0.5 * env(n(beat), 0.09)
    for k in kicks:
        tmp = np.zeros(L, dtype=np.float32)
        circ_place(tmp, rel - 1, k)
        g += tmp
    return D.drive(drums + music * g, 1.3)


@sound("radio_loop", rms=-18.0, loop=True)
def radio_loop(rng, v):
    L, beat = _beat_loop(rng, 96, 4)
    buf = np.zeros(L, dtype=np.float32)
    chords = [("C4", "E4", "G4"), ("A3", "C4", "E4"), ("F3", "A3", "C4"), ("G3", "B3", "D4")]
    mel = [[7, 4, 7, 12], [4, 0, 4, 9], [5, 9, 12, 9], [7, 11, 14, 11]]
    for bar, ch in enumerate(chords):
        pl = n(beat * 4)
        pad = sum(D.supersaw(D.midi_hz(D.note(nm)), pl, voices=5, detune_cents=10, rng=rng) for nm in ch)
        pad = D.lowpass(pad, 1400) * D.adsr(pl, 0.08, 0.5, 0.7, 0.3)
        circ_place(buf, pad, bar * 4 * beat, 0.12)
        root = D.midi_hz(D.note(ch[0]) - 24)
        for b in range(4):
            t0 = (bar * 4 + b) * beat
            circ_place(buf, drop_sine(0.25, 120, 50, 0.02, 0.1), t0, 0.6)
            circ_place(buf, hp_burst(rng, 0.04, 7000, 0.01), t0 + beat / 2, 0.15)
            if b % 2 == 1:
                circ_place(buf, burst(rng, 0.15, 800, 5000, 0.04) + drop_sine(0.1, 250, 180, 0.01, 0.03) * 0.5, t0, 0.35)
            bl = n(beat * 0.9)
            circ_place(buf, D.lowpass(D.saw(root, bl), 500) * D.adsr(bl, 0.005, 0.1, 0.5, 0.1), t0, 0.25)
            base = D.note(chords[0][0]) + 12
            circ_place(buf, bell(rng, beat * 0.9, D.midi_hz(base + mel[bar][b]), 0.35, ratios=(1, 2, 3.5), amps=(1, .3, .1)), t0, 0.22)
    buf = mono(circ_reverb(buf, rng, size=0.9, wet=0.15))
    return D.drive(pfilter(buf, 140, 6500), 1.5)  # small car-radio band and a touch of grit


# Legacy name still played by door.gd/pistol.gd until the systems branch lands: mag out + mag in + slide.
@sound("reload", rms=-20.0)
def reload_(rng, v):
    out = zeros(1.0)
    put(out, mag_out(np.random.default_rng(1), 0), 0)
    put(out, mag_in(np.random.default_rng(2), 0), 0.35)
    put(out, slide(np.random.default_rng(3), 0), 0.65)
    return out


# =====================================================================================
# AMBIENCE BEDS (stereo, circular)
# =====================================================================================
BED_LEN = 32.0


def _L(sec: float = BED_LEN) -> int:
    return int(round(sec * SR))


def _city_drone(L, rng, level=1.0):
    drone = stereo_noise(L, rng, corr=0.6, lo=20, hi=220, tilt=-4) * 0.5
    drone *= penv(L, rng, 0.06, 0.3)[:, None]
    hum = (psine(L, pfreq(60, L)) * 0.04 + psine(L, pfreq(120, L)) * 0.025)
    return f32((drone + D.to_stereo(hum)) * level)


def _traffic(L, rng, count, level=1.0, hi=1500):
    buf = np.zeros((L, 2), dtype=np.float32)
    for _ in range(count):
        dur = rng.uniform(4, 9)
        length = n(dur)
        car = D.bandpass(wn(rng, length), rng.uniform(70, 140), rng.uniform(hi * 0.6, hi), 2) * gauss_win(length, 2.8)
        p0, p1 = rng.uniform(-1, 1), rng.uniform(-1, 1)
        pans = np.linspace(p0, p1, length)
        a = (pans + 1) * math.pi / 4
        st = np.stack([car * np.cos(a), car * np.sin(a)], axis=1)
        circ_place(buf, f32(st), rng.uniform(0, L / SR), rng.uniform(0.3, 1.0) * level)
    return buf


def _wind(L, rng, lo=200, hi=2200, gust_rate=0.08, depth=0.6, level=1.0, whistle=False):
    w = stereo_noise(L, rng, corr=0.3, lo=lo, hi=hi, tilt=-2)
    g = penv(L, rng, gust_rate, depth)
    out = w * g[:, None] * 0.3
    if whistle:
        wh = D.to_stereo(pfilter(pnoise(L, rng, 700, 1100, order=6), 0, None) * g ** 2 * 0.05, 0.2)
        out = out + wh
    return f32(out * level)


def _horn(rng, f=(350, 440), dur=0.6):
    length = n(dur)
    y = sum(D.saw(fi, length) for fi in f)
    return D.lowpass(y, 1200) * D.adsr(length, 0.02, 0.05, 0.9, 0.1)


def _siren(rng, dur=6.0):
    length = n(dur)
    t = t_axis(length)
    f = 750 + 550 * (0.5 - 0.5 * np.cos(TAU * t / 2.0))
    y = D.saw(f, length) * 0.5 + D.sine(f, length)
    return D.bandpass(y, 400, 2000) * gauss_win(length, 2.2)


def _voice(L, rng, pitch, rate=4.5, talk=0.5, breath=0.3, fbright=1.0):
    """Murmur voice: buzzy source + formant bands, syllable-rate AM and phrase gating."""
    intonation = np.exp(0.12 * pnoise(L, rng, 0, 2.5, order=3))
    src = psaw(L, pitch * intonation) + breath * pnoise(L, rng, 300, 5000)
    f1 = pfilter(src, 350 * fbright, 900 * fbright, order=3)
    f2 = pfilter(src, 1000 * fbright, 2600 * fbright, order=3)
    syl1 = np.maximum(pnoise(L, rng, rate * 0.5, rate * 1.5, order=3), 0) ** 1.2
    syl2 = np.maximum(pnoise(L, rng, rate * 0.5, rate * 1.5, order=3), 0) ** 1.2
    phrase = pgate(L, rng, 0.25, talk, soft=3.0)
    return f32((f1 * syl1 + 0.6 * f2 * syl2) * phrase)


def _crowd(L, rng, voices, level=1.0, hi=3000, pitches=(95, 230), rate=(3.5, 6.0), talk=0.5):
    buf = np.zeros((L, 2), dtype=np.float32)
    for _ in range(voices):
        v = _voice(L, rng, rng.uniform(*pitches), rate=rng.uniform(*rate), talk=talk)
        buf += D.to_stereo(v * rng.uniform(0.4, 1.0), rng.uniform(-0.9, 0.9))
    buf = pfilter(buf, 120, hi)
    return f32(buf / math.sqrt(voices) * level)


def _clink(rng):
    f = rng.uniform(2200, 5200)
    return modal(rng, 0.25, [f, f * rng.uniform(2.2, 2.9), f * rng.uniform(4.0, 5.5)], [0.05, 0.03, 0.015], [1, .5, .2])


def _scatter(L, rng, count, make, level, pan=(-0.9, 0.9), at=None):
    buf = np.zeros((L, 2), dtype=np.float32)
    for i in range(count):
        t0 = at[i] if at is not None else rng.uniform(0, L / SR)
        circ_place(buf, make(rng), t0, level * rng.uniform(0.4, 1.0), rng.uniform(*pan))
    return buf


def _bird(rng):
    kind = rng.integers(0, 4)
    out = zeros(1.2)
    if kind == 0:  # repeated rising whistle
        f0 = rng.uniform(2200, 3200)
        for k in range(rng.integers(3, 6)):
            dl = n(0.1)
            put(out, D.sine(D.glide(f0, f0 * 1.5, dl, 0.6), dl) * f32(np.sin(np.pi * np.linspace(0, 1, dl)) ** 2), k * 0.14)
    elif kind == 1:  # trill
        dl = n(0.45)
        t = t_axis(dl)
        f = rng.uniform(4200, 5600) * (1 + 0.04 * np.sin(TAU * 28 * t))
        put(out, D.sine(f, dl) * f32((0.5 + 0.5 * np.sin(TAU * 28 * t)) ** 2 * np.sin(np.pi * t / 0.45)), 0)
    elif kind == 2:  # two-note call
        a, b = rng.uniform(2800, 3600), rng.uniform(2200, 2700)
        for k, f in enumerate((a, b)):
            dl = n(0.18)
            put(out, D.fm(D.glide(f * 1.05, f, dl), dl, 2.0, 0.3) * f32(np.sin(np.pi * np.linspace(0, 1, dl)) ** 1.5), k * 0.22)
    else:  # chirpy FM warble descending
        dl = n(0.3)
        f = D.glide(rng.uniform(5000, 6500), rng.uniform(2500, 3500), dl, 1.2)
        put(out, D.fm(f, dl, 0.5, 1.5) * f32(np.sin(np.pi * np.linspace(0, 1, dl))), 0)
    return out


def _metal_clank(rng):
    fr = np.exp(rng.uniform(math.log(250), math.log(2500), 5))
    return modal(rng, 1.2, fr, rng.uniform(0.1, 0.5, 5), rng.uniform(0.3, 1.0, 5)) + lp_burst(rng, 0.1, 1500, 0.01)


def _creak(rng):
    dur = rng.uniform(0.5, 1.1)
    length = n(dur)
    t = t_axis(length)
    rate = rng.uniform(30, 60) + rng.uniform(20, 50) * np.sin(np.pi * t / dur)
    ph = np.cumsum(rate) / SR
    p = np.zeros(length, dtype=np.float32)
    idx = np.nonzero(np.diff(np.floor(ph)) > 0)[0]
    p[idx] = rng.uniform(0.5, 1.0, len(idx))
    body = D.bandpass(p, 300, 600, 2) + 0.5 * D.bandpass(p, 900, 1300, 2)
    return body * f32(np.sin(np.pi * t / dur))


def _fin(x):
    return f32(x - x.mean(axis=0))


@sound("amb_city", rms=-28.0, bed=True)
def amb_city(rng, v):
    L = _L()
    mix = _city_drone(L, rng)
    mix += _traffic(L, rng, 11, 0.5)
    mix += _wind(L, rng, level=0.3)
    far = np.zeros((L, 2), dtype=np.float32)
    for _ in range(3):
        circ_place(far, _horn(rng, (rng.uniform(320, 380), rng.uniform(410, 470)), rng.uniform(0.3, 0.8)),
                   rng.uniform(0, BED_LEN), 0.12, rng.uniform(-0.8, 0.8))
    circ_place(far, _siren(rng, 7.0), rng.uniform(0, BED_LEN), 0.05, rng.uniform(-0.6, 0.6))
    mix += pfilter(circ_reverb(far, rng, size=2.5, wet=0.8, damping=2500, dry=0.3), 0, 2500)
    return _fin(mix)


@sound("amb_market", rms=-27.0, bed=True)
def amb_market(rng, v):
    L = _L()
    mix = _city_drone(L, rng, 0.5)
    mix += _crowd(L, rng, 22, 1.0, hi=3200)
    mix += _scatter(L, rng, 45, _clink, 0.08)
    sizzle_src = pnoise(L, rng, 3000, 11000)
    pops = np.zeros(L, dtype=np.float32)
    idx = rng.integers(0, L, 900)
    pops[idx] = rng.uniform(0.3, 1.0, len(idx))
    pops = pfilter(pops, 2000, 9000)
    sizzle = (sizzle_src * 0.05 * penv(L, rng, 0.3, 0.4) + pops * 0.4) * 0.5
    mix += D.to_stereo(sizzle, 0.55)
    mix += _scatter(L, rng, 8, lambda r: burst(r, 0.12, 300, 2500, 0.03) + modal(r, 0.12, [r.uniform(500, 1200)], [0.04], [0.5]), 0.1)
    return _fin(circ_reverb(mix, rng, size=1.0, wet=0.12, damping=4000))


def _club_thump(L, rng, bpm=124.0):
    beat = 60.0 / bpm
    beats = int(round(L / SR / beat))
    beat = L / SR / beats  # exact fit in the loop
    buf = np.zeros(L, dtype=np.float32)
    notes = ["A1", "A1", "C2", "G1"]
    for b in range(beats):
        t0 = b * beat
        circ_place(buf, drop_sine(0.35, 140, 46, 0.03, 0.18), t0, 1.0)
        f = D.midi_hz(D.note(notes[(b // 4) % 4]))
        bl = n(beat * 0.45)
        circ_place(buf, D.lowpass(D.saw(f, bl), 300) * D.adsr(bl, 0.004, 0.08, 0.6, 0.05), t0 + beat / 2, 0.5)
        circ_place(buf, hp_burst(rng, 0.1, 5000, 0.03), t0 + beat / 2, 0.06)
    return buf, beat


@sound("amb_club_ext", rms=-27.0, bed=True)
def amb_club_ext(rng, v):
    beat = 60 / 124.0
    L = _L(round(BED_LEN / (beat * 4)) * beat * 4)  # whole bars
    thump, _ = _club_thump(L, rng)
    thump = pfilter(thump, 30, 220, order=3)  # through the walls
    leak = pfilter(thump, 0, 1500) * 0.0
    mix = D.to_stereo(thump + leak, -0.2) * 1.0
    mix = mix + _city_drone(L, rng, 0.6) + _traffic(L, rng, 6, 0.35)
    mix += _crowd(L, rng, 5, 0.35, hi=2500, talk=0.4)
    mix += _scatter(L, rng, 2, lambda r: burst(r, 1.5, 200, 2500, 0.4, attack=0.3), 0.08)  # door opening crowd swell
    return _fin(circ_reverb(mix, rng, size=1.2, wet=0.1))


@sound("amb_hotel", rms=-30.0, bed=True)
def amb_hotel(rng, v):
    L = _L()
    mix = stereo_noise(L, rng, corr=0.5, lo=80, hi=2500, tilt=-4) * 0.3 * penv(L, rng, 0.05, 0.15)[:, None]
    mix += D.to_stereo(psine(L, pfreq(50, L)) * 0.02)
    mix += _crowd(L, rng, 5, 0.3, hi=2000, talk=0.35)
    lounge = np.zeros(L, dtype=np.float32)
    prog = [("D3", "F3", "A3", "C4"), ("G2", "B2", "D3", "F3"), ("C3", "E3", "G3", "B3"), ("A2", "C3", "E3", "G3")]
    step = BED_LEN / 8
    for i in range(8):
        for nm in prog[i % 4]:
            circ_place(lounge, fm_tone(step * 1.2, D.midi_hz(D.note(nm)), 1.0, 1.2 * env(n(step * 1.2), 0.5), 1.6, attack=0.005),
                       i * step + rng.uniform(0, 0.03), 0.08)
    mix += pfilter(circ_reverb(lounge, rng, size=2.0, wet=0.5, damping=3000), 0, 3000) * 0.6
    ding = lambda r: bell(r, 1.5, 1318.5, 0.6, ratios=(1, 2, 3), amps=(1, .2, .08)) + padto(
        np.concatenate([zeros(0.35), bell(r, 1.2, 1046.5, 0.6, ratios=(1, 2, 3), amps=(1, .2, .08))]), n(1.5))
    mix += _scatter(L, rng, 2, ding, 0.06)
    return _fin(circ_reverb(mix, rng, size=1.5, wet=0.15, damping=4000))


@sound("amb_railyard", rms=-28.0, bed=True)
def amb_railyard(rng, v):
    L = _L()
    mix = _wind(L, rng, 150, 2500, gust_rate=0.08, depth=0.8, level=1.0, whistle=True)
    mix += _city_drone(L, rng, 0.4)
    far = _scatter(L, rng, 10, _metal_clank, 0.12)
    far += _scatter(L, rng, 2, lambda r: drop_sine(0.6, 120, 50, 0.03, 0.2) + _metal_clank(r), 0.25)
    pass_len = n(12)
    rumble = D.lowpass(wn(rng, pass_len), 300, 2) * gauss_win(pass_len, 2.5)
    circ_place(far, f32(np.stack([rumble, rumble * 0.7], axis=1)), rng.uniform(0, BED_LEN), 0.25)
    circ_place(far, _horn(rng, (311, 370, 466), 2.0), rng.uniform(0, BED_LEN), 0.08, -0.5)
    mix += pfilter(circ_reverb(far, rng, size=2.5, wet=0.7, damping=3000, dry=0.4), 0, 4000)
    mix += D.to_stereo(psine(L, pfreq(50, L)) * 0.008 + psine(L, pfreq(150, L)) * 0.004)
    return _fin(mix)


@sound("amb_docks", rms=-28.0, bed=True)
def amb_docks(rng, v):
    L = _L()
    mix = _wind(L, rng, 150, 1500, gust_rate=0.06, depth=0.5, level=0.6)
    laps = np.zeros((L, 2), dtype=np.float32)
    at = 0.0
    while at < BED_LEN:
        slap = burst(rng, 0.5, rng.uniform(120, 260), rng.uniform(600, 1400), rng.uniform(0.08, 0.2), attack=rng.uniform(0.01, 0.05))
        circ_place(laps, slap, at, rng.uniform(0.3, 1.0), rng.uniform(-0.8, 0.8))
        if rng.random() < 0.4:
            bl = n(rng.uniform(0.03, 0.06))
            bloop = D.sine(D.glide(rng.uniform(250, 400), rng.uniform(600, 900), bl), bl) * f32(np.sin(np.pi * np.linspace(0, 1, bl)))
            circ_place(laps, bloop, at + rng.uniform(0.05, 0.2), 0.15, rng.uniform(-0.8, 0.8))
        at += rng.uniform(0.25, 0.8)
    mix += laps * 0.5 + stereo_noise(L, rng, 0.3, lo=100, hi=800) * 0.05
    mix += _scatter(L, rng, 6, _creak, 0.12)
    far = np.zeros((L, 2), dtype=np.float32)
    circ_place(far, _horn(rng, (110, 165), 3.0) * 1.5, rng.uniform(0, BED_LEN), 0.25, 0.4)
    for _ in range(2):
        circ_place(far, bell(rng, 3.0, 520, 1.2), rng.uniform(0, BED_LEN), 0.1, -0.5)
    far += _scatter(L, rng, 4, _metal_clank, 0.06)
    mix += pfilter(circ_reverb(far, rng, size=3.0, wet=0.7, damping=2500, dry=0.4), 0, 3000)
    mix += _city_drone(L, rng, 0.35)
    return _fin(mix)


@sound("amb_complex", rms=-30.0, bed=True)
def amb_complex(rng, v):
    L = _L()
    hum = sum(psine(L, pfreq(60 * k, L)) * a for k, a in ((1, 0.08), (2, 0.05), (3, 0.025), (4, 0.012)))
    fan = stereo_noise(L, rng, corr=0.6, lo=80, hi=1500, tilt=-3) * 0.35
    blade = 1 + 0.08 * np.sin(TAU * pphase(L, 13.0))
    duct = stereo_noise(L, rng, corr=0.7, lo=25, hi=150) * 0.3 * penv(L, rng, 0.1, 0.3)[:, None]
    mix = D.to_stereo(f32(hum)) + fan * blade[:, None] + duct
    far = _scatter(L, rng, 9, lambda r: modal(r, 0.4, [r.uniform(1500, 4000)], [r.uniform(0.02, 0.08)], [1]) + hp_burst(r, 0.01, 2000, 0.002), 0.03)
    far += _scatter(L, rng, 2, lambda r: drop_sine(0.5, 110, 50, 0.03, 0.15) + _metal_clank(r) * 0.4, 0.08)
    mix += circ_reverb(far, rng, size=2.0, wet=0.6, damping=3500, dry=0.4)
    return _fin(mix)


@sound("amb_servers", rms=-27.0, bed=True)
def amb_servers(rng, v):
    L = _L()
    fan = stereo_noise(L, rng, corr=0.4, lo=150, hi=6500, tilt=-4) * 0.4
    tones = sum(psine(L, pfreq(f, L) * (1 + 0.0004 * k), rng.random()) * a
                for k, (f, a) in enumerate(((118, 0.06), (237, 0.05), (312, 0.035), (474, 0.03), (628, 0.015), (948, 0.01))))
    beating = 1 + 0.15 * np.sin(TAU * pphase(L, 0.7))
    whine = (psine(L, pfreq(9400, L)) * 0.006 + psine(L, pfreq(11200, L)) * 0.004)
    mix = fan + D.to_stereo(f32(tones * beating + whine))
    hdd = np.zeros((L, 2), dtype=np.float32)
    t0 = 0.0
    while t0 < BED_LEN:
        pan = rng.uniform(-0.9, 0.9)
        for k in range(rng.integers(2, 9)):
            circ_place(hdd, burst(rng, 0.008, 2000, 6000, 0.0015) + modal(rng, 0.02, [rng.uniform(2500, 4000)], [0.004], [0.5]),
                       t0 + k * rng.uniform(0.012, 0.05), rng.uniform(0.2, 0.5), pan)
        t0 += rng.exponential(1.2)
    mix += hdd * 0.25
    return _fin(circ_reverb(mix, rng, size=0.8, wet=0.12, damping=6000))


@sound("amb_office", rms=-31.0, bed=True)
def amb_office(rng, v):
    L = _L()
    mix = stereo_noise(L, rng, corr=0.5, lo=80, hi=2000, tilt=-4) * 0.3
    buzz = pfilter(psaw(L, pfreq(120, L)) * 0.03 + psine(L, pfreq(120, L)) * 0.03, 100, 3000)
    mix += D.to_stereo(buzz, 0.3)
    far = _scatter(L, rng, 20, lambda r: hp_burst(r, 0.015, 1500, 0.003), 0.05, at=None)
    for _ in range(3):  # bursts of distant typing
        start = rng.uniform(0, BED_LEN)
        pan = rng.uniform(-0.8, 0.8)
        for k in range(rng.integers(12, 30)):
            circ_place(far, burst(rng, 0.02, 1500, 5000, 0.004) + lp_burst(rng, 0.02, 600, 0.005), start + k * rng.uniform(0.08, 0.2),
                       rng.uniform(0.04, 0.08), pan)
    ring = zeros(2.2)
    for k in range(2):
        rl = n(0.8)
        put(ring, D.fm(1400, rl, 1.5, 0.8) * f32(0.5 + 0.5 * np.sign(np.sin(TAU * 20 * t_axis(rl)))) * D.adsr(rl, 0.01, 0.1, 0.9, 0.05), k * 1.2)
    circ_place(far, ring, rng.uniform(0, BED_LEN), 0.03, rng.uniform(-0.7, 0.7))
    bl = n(0.6)
    circ_place(far, D.sine(D.glide(180, 420, bl, 0.6), bl) * env(bl, 0.12, 0.02), rng.uniform(0, BED_LEN), 0.05, 0.6)  # water cooler
    mix += pfilter(circ_reverb(far, rng, size=1.5, wet=0.6, damping=3500, dry=0.4), 0, 5000)
    return _fin(mix)


@sound("amb_park", rms=-28.0, bed=True)
def amb_park(rng, v):
    L = _L()
    gust = penv(L, rng, 0.08, 0.6)
    breeze = stereo_noise(L, rng, corr=0.3, lo=250, hi=3500, tilt=-2) * 0.22 * gust[:, None]
    leaves = stereo_noise(L, rng, corr=0.1, lo=2500, hi=9000) * 0.06 * (gust ** 2 * penv(L, rng, 12, 0.4))[:, None]
    birds = np.zeros((L, 2), dtype=np.float32)
    for _ in range(42):
        circ_place(birds, _bird(rng), rng.uniform(0, BED_LEN), rng.uniform(0.015, 0.05), rng.uniform(-0.95, 0.95))
    birds = circ_reverb(birds, rng, size=1.2, wet=0.25, damping=6000)
    kids = _crowd(L, rng, 5, 0.25, hi=1800, pitches=(260, 380), rate=(5.0, 7.0), talk=0.35)
    kids = circ_reverb(kids, rng, size=2.0, wet=0.5, damping=3000, dry=0.5)
    city = _city_drone(L, rng, 0.3)
    return _fin(breeze + leaves + birds + kids + city)


@sound("amb_wreck", rms=-29.0, bed=True)
def amb_wreck(rng, v):
    L = _L()
    mix = _city_drone(L, rng, 0.7) + _traffic(L, rng, 6, 0.25, hi=900)
    mix += _wind(L, rng, 180, 2600, gust_rate=0.1, depth=0.9, level=1.2, whistle=True)
    ticks = _scatter(L, rng, 26, lambda r: modal(r, 0.1, [r.uniform(2000, 5000)], [r.uniform(0.006, 0.02)], [1]), 0.04)
    sparks = _scatter(L, rng, 4, lambda r: grains(r, 0.4, 30, 3000, 10000, glen=(0.001, 0.004), spread=0.3), 0.08)
    far = np.zeros((L, 2), dtype=np.float32)
    circ_place(far, _siren(rng, 8.0), rng.uniform(0, BED_LEN), 0.04, rng.uniform(-0.7, 0.7))
    mix += ticks + sparks + pfilter(circ_reverb(far, rng, size=2.5, wet=0.8, damping=2500, dry=0.3), 0, 2500)
    return _fin(mix)


# =====================================================================================
# Driver
# =====================================================================================
def seed_for(name: str, variant: int) -> np.random.Generator:
    return np.random.default_rng([zlib.crc32(name.encode()), variant])


def render(name: str) -> list[Path]:
    spec = SOUNDS[name]
    written = []
    if spec["variants"]:
        for i in range(1, spec["variants"] + 1):
            written.append(write(f"{name}_{i}", spec["fn"](seed_for(name, i), i - 1), spec))
        remove(OUT / f"{name}.wav")
        k = spec["variants"] + 1
        while (OUT / f"{name}_{k}.wav").exists():
            remove(OUT / f"{name}_{k}.wav")
            k += 1
    else:
        written.append(write(name, spec["fn"](seed_for(name, 0), 0), spec))
        k = 1
        while (OUT / f"{name}_{k}.wav").exists():
            remove(OUT / f"{name}_{k}.wav")
            k += 1
    return written


# =====================================================================================
# THE ALLEY (spec 21): traffic, executions, pickups
# =====================================================================================
@sound("car_pass", variants=3, rms=-17.0, over=5.0)
def car_pass(rng, v):
    """A car tearing past: a rising roar of tyres and wind that peaks and drops away,
    with the engine note falling through the Doppler shift."""
    dur = 2.4
    length = n(dur)
    t = t_axis(length)
    peak = [0.95, 0.85, 1.05][v]
    width = [0.32, 0.26, 0.38][v]
    approach = np.exp(-((t - peak) / (width * np.where(t < peak, 1.6, 1.0))) ** 2)
    # Tyre/wind roar: band noise whose centre sweeps high on approach, low after.
    fc = lambda tt: 1600 * np.where(tt < peak, 1.0, (420 / 1600) ** np.clip((tt - peak) / 0.6, 0, 1))
    roar = stft_filter(wn(rng, length), fc, mode="band", bw=1.4) * approach
    rumble = D.lowpass(wn(rng, length), 180) * approach * 1.4
    # Engine: a buzzy tone that drops by a Doppler ratio across the peak.
    f0 = [118.0, 96.0, 140.0][v]
    ratio = 1.18
    sm = np.clip((t - peak) / 0.12, -1, 1)
    fcurve = f0 * ratio ** (-sm)
    eng = D.drive(f32(D.sine(fcurve, length) + 0.5 * D.sine(fcurve * 2.0, length) + 0.25 * D.sine(fcurve * 3.01, length)) * 1.5, 1.8)
    eng = D.lowpass(eng, 1400) * approach
    out = f32(roar * 1.0 + rumble * 0.6 + eng * 0.35)
    put(out, hp_burst(rng, 0.25, 4000, 0.08, attack=0.06), peak - 0.12, 0.25)  # air slap
    return fade_tail(out, 0.2)


@sound("horn", variants=2, rms=-17.0)
def horn(rng, v):
    """A car horn leaned on: two detuned buzzy tones, a little uneven."""
    dur = [0.75, 0.45][v]
    length = n(dur)
    t = t_axis(length)
    e = f32(np.clip(t / 0.015, 0, 1) * np.clip((dur - t) / 0.05, 0, 1))
    tone = np.zeros(length)
    for f, a in ((392.0, 1.0), (494.0, 0.8)):
        ph = TAU * f * t + 0.3 * np.sin(TAU * 5.5 * t)
        tone += a * np.tanh(3.0 * np.sin(ph))
    tone = D.bandpass(f32(tone), 300, 3200)
    return f32(tone * e)


@sound("execute_stab", rms=-14.0, over=6.0)
def execute_stab(rng, v):
    """The claw driven through a glass body: a deep punch, a crunch that splinters,
    the blade's metallic ring and an electric crackle where it sits."""
    out = zeros(1.4)
    put(out, D.drive(drop_sine(0.45, 160, 38, 0.03, 0.16, harm=((2, 0.35),)) * 2.4, 2.8), 0.0, 1.0)
    put(out, D.drive(burst(rng, 0.2, 500, 6000, 0.04) * 2.5, 2.2), 0.0, 0.8)
    put(out, grains(rng, 0.45, 160, 2500, 13000, glen=(0.001, 0.005), spread=0.3, density_decay=0.12), 0.01, 0.55)
    put(out, bell(rng, 1.2, 1750, 0.4, ratios=(1.0, 2.31, 3.7, 5.2), amps=(0.6, 0.35, 0.2, 0.1)), 0.0, 0.18)
    ln = n(0.9)
    crackle = grains(rng, 0.9, 120, 4000, 11000, glen=(0.0005, 0.002), spread=0.85, density_decay=0.6)
    hum = D.fm(f32(np.full(ln, 120.0)), ln, 3.0, 2.0) * env(ln, 0.5, 0.02)
    put(out, crackle, 0.08, 0.3)
    put(out, hum, 0.05, 0.08)
    return room(out, rng, size=0.6, wet=0.18, damping=6000, tail=0.0)


@sound("execute_shatter", rms=-17.0, over=6.0)
def execute_shatter(rng, v):
    """The body cracking apart around the blade: creaks and ticks that spread, a slow
    cascade of glassy pieces letting go, then the tinkle of them hitting the ground."""
    dur = 3.0
    out = zeros(dur)
    # Spreading cracks: ticks that thicken over the first second.
    for i in range(60):
        at = 1.25 * (i / 60) ** 0.7 + rng.uniform(0, 0.05)
        f = math.exp(rng.uniform(math.log(2000), math.log(7000)))
        put(out, modal(rng, 0.06, [f, f * 1.9], [0.012, 0.006], [1.0, 0.4]), at, rng.uniform(0.08, 0.2))
    # Facets letting go: glassy chimes, densest in the middle.
    for _ in range(48):
        at = rng.uniform(0.15, 1.5)
        f = math.exp(rng.uniform(math.log(1800), math.log(7500)))
        dec = rng.uniform(0.1, 0.35)
        put(out, modal(rng, dec * 4, [f, f * rng.uniform(2.2, 2.8)], [dec, dec * 0.35], [1.0, 0.3]), at, rng.uniform(0.05, 0.12))
    # Pieces hitting the ground below: brighter, shorter, later.
    put(out, grains(rng, 1.8, 260, 3000, 13000, glen=(0.001, 0.004), spread=1.6, density_decay=0.9), 0.55, 0.35)
    for _ in range(26):
        at = rng.uniform(0.6, 2.4)
        f = math.exp(rng.uniform(math.log(3500), math.log(9500)))
        put(out, modal(rng, 0.2, [f, f * 2.5], [0.04, 0.015], [1.0, 0.3]), at, rng.uniform(0.04, 0.1))
    # A low groan under it all as the shape gives way.
    ln = n(1.4)
    groan = D.lowpass(D.fm(D.glide(95, 55, ln, 0.8), ln, 1.5, 1.2), 600) * env(ln, 0.6, 0.15)
    put(out, groan, 0.1, 0.25)
    return room(out, rng, size=0.9, wet=0.22, damping=5500, tail=0.0)


@sound("pickup", rms=-19.0)
def pickup(rng, v):
    """Grabbing a pistol off the ground: a cloth brush, the grip slapping the palm, a slide check."""
    out = zeros(0.8)
    put(out, grains(rng, 0.15, 14, 600, 4000, glen=(0.02, 0.05), spread=0.1), 0.0, 0.5)
    put(out, modal(rng, 0.1, [380, 900], [0.03, 0.015], [1.0, 0.4]) + lp_burst(rng, 0.05, 1200, 0.012), 0.08, 0.8)
    put(out, _clack(rng, [2100, 3600, 5200], dec=0.5), 0.3, 0.6)
    put(out, _clack(rng, [2600, 4300], dec=0.4), 0.42, 0.55)
    return out


@sound("alarm_loop", rms=-20.0, loop=True)
def alarm_loop(rng, v):
    """Building alarm for the prologue lobby (spec 09): a two-tone electronic klaxon on the
    beat of Terminal Breach (150 BPM: 0.4 s per tone), square-ish and nasal, in a big
    stone hall. Seamless 3.2 s loop (two bars)."""
    L = int(3.2 * SR)
    t = t_axis(L)
    step = (np.floor(t / 0.4) % 2).astype(np.float32)
    f = np.where(step < 0.5, 988.0, 740.0)  # B5 / F#5
    tone = np.tanh(2.5 * psine(L, f)) * 0.7 + psaw(L, f * 2.0) * 0.12
    ph = (t % 0.4) / 0.4
    gate = np.clip(ph / 0.02, 0, 1) * np.clip((0.97 - ph) / 0.03, 0, 1)
    y = pfilter(tone * gate, 400, 5000)
    return mono(circ_reverb(y, rng, size=2.2, wet=0.5, damping=4000, dry=0.75))


@sound("alarm_button", rms=-18.0)
def alarm_button(rng, v):
    """The clerk slaps the panic button: a plastic clack and a short confirmation beep."""
    out = zeros(0.6)
    put(out, _clack(rng, [1800, 3100, 4700], dec=0.5), 0.0, 0.9)
    put(out, lp_burst(rng, 0.06, 900, 0.015), 0.0, 0.4)
    put(out, fm_tone(0.22, 1760.0, 1.0, 0.2, 0.12), 0.07, 0.25)
    return room(out, rng, size=0.6, wet=0.2, tail=0.0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated sound names (e.g. pistol,step_metal,amb_city)")
    ap.add_argument("--list", action="store_true", help="list sound names and exit")
    args = ap.parse_args()
    if args.list:
        for k, s in SOUNDS.items():
            kind = "bed" if s["bed"] else ("loop" if s["loop"] else "one-shot")
            print(f"{k:16} x{max(s['variants'], 1)}  {kind:8} rms {s['rms']}")
        return
    names = list(SOUNDS)
    if args.only:
        names = [s.strip() for s in args.only.split(",") if s.strip()]
        bad = [s for s in names if s not in SOUNDS]
        if bad:
            sys.exit(f"unknown sound(s): {', '.join(bad)}")
    total = 0
    for name in names:
        files = render(name)
        total += len(files)
        print(f"{name:16} -> {', '.join(p.name for p in files)}")
    print(f"wrote {total} files to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
