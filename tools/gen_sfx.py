"""Synthesises placeholder SFX into assets/audio/sfx/ (spec 07).

Run from the project root:  python3 tools/gen_sfx.py
Pure Python, seeded, so output is deterministic.
"""
import math
import random
import struct
import wave
from pathlib import Path

RATE = 22050
OUT = Path("assets/audio/sfx")
rng = random.Random(1234)


def env_exp(t, rate):
    return math.exp(-t * rate)


def lowpass(samples, alpha):
    out, y = [], 0.0
    for x in samples:
        y += alpha * (x - y)
        out.append(y)
    return out


def highpass(samples, alpha):
    lp = lowpass(samples, alpha)
    return [x - l for x, l in zip(samples, lp)]


def noise(n):
    return [rng.uniform(-1, 1) for _ in range(n)]


def sweep(n, f0, f1, curve=1.0):
    out, phase = [], 0.0
    for i in range(n):
        t = i / max(n - 1, 1)
        f = f0 + (f1 - f0) * (t ** curve)
        phase += 2 * math.pi * f / RATE
        out.append(math.sin(phase))
    return out


def tone(n, f):
    return [math.sin(2 * math.pi * f * i / RATE) for i in range(n)]


def mix(*tracks):
    n = max(len(t) for t in tracks)
    return [sum(t[i] if i < len(t) else 0.0 for t in tracks) for i in range(n)]


def gain(s, g):
    return [x * g for x in s]


def shape(s, fn):
    return [x * fn(i / RATE) for i, x in enumerate(s)]


def pad(s, start_s):
    return [0.0] * int(start_s * RATE) + s


def write(name, samples, peak=0.85):
    m = max(1e-9, max(abs(x) for x in samples))
    data = b"".join(struct.pack("<h", int(max(-1, min(1, x / m * peak)) * 32767)) for x in samples)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)


def n(sec):
    return int(sec * RATE)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # Pistol: sharp click + filtered noise crack + low thump.
    crack = shape(lowpass(noise(n(0.35)), 0.35), lambda t: env_exp(t, 22))
    thump = shape(tone(n(0.3), 70), lambda t: env_exp(t, 14))
    click = shape(tone(n(0.02), 2400), lambda t: env_exp(t, 200))
    write("pistol", mix(gain(crack, 1.0), gain(thump, 0.8), gain(click, 0.4)))
    # Reload: two mechanical clicks.
    c1 = shape(highpass(noise(n(0.04)), 0.2), lambda t: env_exp(t, 120))
    write("reload", mix(c1, pad(gain(c1, 0.8), 0.18), pad(shape(tone(n(0.05), 900), lambda t: env_exp(t, 80)), 0.18)))
    write("dry_fire", shape(highpass(noise(n(0.05)), 0.3), lambda t: env_exp(t, 150)), peak=0.5)
    # Hit confirm: bright tick.
    write("hit", shape(tone(n(0.07), 3200), lambda t: env_exp(t, 60)), peak=0.5)
    # Kill: glassy shatter (high noise burst + random pings).
    burst = shape(highpass(noise(n(0.5)), 0.08), lambda t: env_exp(t, 9))
    pings = []
    for _ in range(10):
        f = rng.uniform(2200, 6500)
        start = rng.uniform(0.0, 0.25)
        pings.append(pad(shape(tone(n(0.6), f), lambda t, r=rng.uniform(8, 18): env_exp(t, r)), start))
    write("kill", mix(gain(burst, 0.7), *[gain(p, 0.25) for p in pings]))
    # Enemy shot: descending zap.
    zap = shape(sweep(n(0.3), 1500, 260, 0.6), lambda t: env_exp(t, 10))
    write("enemy_shot", mix(zap, gain(shape(lowpass(noise(n(0.2)), 0.25), lambda t: env_exp(t, 25)), 0.5)), peak=0.7)
    # Telegraph: short rising whine.
    write("telegraph", shape(sweep(n(0.5), 500, 1400, 1.5), lambda t: min(1.0, t * 6) * env_exp(t, 2.5)), peak=0.35)
    # Hurt: low thud.
    write("hurt", mix(shape(tone(n(0.3), 85), lambda t: env_exp(t, 12)),
                      gain(shape(lowpass(noise(n(0.25)), 0.08), lambda t: env_exp(t, 18)), 0.7)))
    # Surge in: downward whoosh with sub drop.
    whoosh = shape(lowpass(noise(n(0.7)), 0.06), lambda t: math.sin(math.pi * min(t / 0.7, 1.0)))
    drop = shape(sweep(n(0.7), 600, 55, 0.5), lambda t: env_exp(t, 3))
    write("surge_in", mix(gain(whoosh, 0.8), drop))
    # Surge out: quick upward sweep.
    write("surge_out", mix(shape(sweep(n(0.4), 80, 700, 1.4), lambda t: env_exp(t, 6)),
                           gain(shape(lowpass(noise(n(0.4)), 0.1), lambda t: math.sin(math.pi * min(t / 0.4, 1.0))), 0.6)), peak=0.6)
    # Spawn: rising shimmer.
    write("spawn", mix(*[pad(shape(tone(n(0.4), 600 * k), lambda t: min(1.0, t * 10) * env_exp(t, 6)), 0.04 * k) for k in range(1, 5)]), peak=0.4)
    # Room clear: rising major arpeggio.
    notes = [523.25, 659.25, 783.99, 1046.5]
    write("clear", mix(*[pad(shape(tone(n(0.7), f), lambda t: env_exp(t, 4)), 0.12 * i) for i, f in enumerate(notes)]), peak=0.5)
    # Club loop: 124 BPM, 4 bars of 4/4 (kick, offbeat hat, clap, bassline, pad stab).
    bpm = 124
    beat = 60.0 / bpm
    total = n(beat * 16)
    track = [0.0] * total
    bass_notes = [55.0, 55.0, 65.41, 49.0]  # A1, A1, C2, G1 per bar

    def add(sig, start_s, g):
        o = int(start_s * RATE)
        for i, x in enumerate(sig):
            if o + i < total:
                track[o + i] += x * g

    kick = mix(shape(sweep(n(0.3), 150, 45, 0.4), lambda t: env_exp(t, 11)),
               gain(shape(tone(n(0.01), 1800), lambda t: env_exp(t, 300)), 0.3))
    hat = shape(highpass(noise(n(0.06)), 0.4), lambda t: env_exp(t, 70))
    clap = shape(lowpass(highpass(noise(n(0.15)), 0.15), 0.6), lambda t: env_exp(t, 25))
    for b in range(16):
        t0 = b * beat
        add(kick, t0, 1.0)
        add(hat, t0 + beat / 2, 0.35)
        if b % 2 == 1:
            add(clap, t0, 0.45)
        f = bass_notes[b // 4]
        bass = shape(tone(n(beat * 0.45), f * 2), lambda t: min(1.0, t * 80) * env_exp(t, 7))
        add(bass, t0 + beat / 2, 0.5)
    for bar in range(4):
        stab = mix(*[shape(tone(n(0.35), f), lambda t: env_exp(t, 9)) for f in (440.0, 523.25, 659.25)])
        add(stab, bar * beat * 4 + beat * 2.5, 0.12)
    write("club_loop", track, peak=0.8)

    # Engine loop (2 s): low harmonic hum with a little rumble; pitch is set at runtime.
    eng = [0.0] * n(2.0)
    for h, g in [(1, 1.0), (2, 0.5), (3, 0.3), (4, 0.15)]:
        for i in range(len(eng)):
            eng[i] += math.sin(2 * math.pi * 50 * h * i / RATE) * g
    rumble = lowpass(noise(n(2.0)), 0.02)
    write("engine_loop", mix(eng, gain(rumble, 2.5)), peak=0.6)
    # Radio loop: soft 96 BPM pop (pads + gentle beat), 4 bars.
    rb = 60.0 / 96
    rt = [0.0] * n(rb * 16)

    def radd(sig, start_s, g):
        o = int(start_s * RATE)
        for i, x in enumerate(sig):
            if o + i < len(rt):
                rt[o + i] += x * g

    chords = [(261.6, 329.6, 392.0), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (196.0, 246.9, 293.7)]
    for bar, ch in enumerate(chords):
        chord_pad = mix(*[shape(tone(n(rb * 4), f), lambda t: min(1.0, t * 4) * env_exp(t, 0.6)) for f in ch])
        radd(chord_pad, bar * rb * 4, 0.25)
        for b in range(4):
            radd(shape(sweep(n(0.2), 110, 50, 0.5), lambda t: env_exp(t, 14)), bar * rb * 4 + b * rb, 0.6)
            radd(shape(highpass(noise(n(0.04)), 0.4), lambda t: env_exp(t, 80)), bar * rb * 4 + b * rb + rb / 2, 0.2)
        melody = [ch[2] * 2, ch[1] * 2, ch[2] * 2, ch[0] * 2]
        for k, f in enumerate(melody):
            radd(shape(tone(n(rb * 0.9), f), lambda t: min(1.0, t * 30) * env_exp(t, 4)), bar * rb * 4 + k * rb, 0.12)
    write("radio_loop", rt, peak=0.7)
    # Crash: huge low impact + metal crunch + glass.
    boom = shape(sweep(n(1.2), 90, 30, 0.3), lambda t: env_exp(t, 3.5))
    crunch = shape(lowpass(noise(n(0.9)), 0.25), lambda t: env_exp(t, 5))
    glass = mix(*[pad(shape(tone(n(0.5), rng.uniform(2500, 7000)), lambda t, r=rng.uniform(8, 20): env_exp(t, r)), rng.uniform(0, 0.3)) for _ in range(12)])
    write("crash", mix(gain(boom, 1.0), gain(crunch, 0.8), gain(glass, 0.2)))
    # Head hit: dull thump.
    write("thump", mix(shape(tone(n(0.35), 60), lambda t: env_exp(t, 10)), gain(shape(lowpass(noise(n(0.2)), 0.05), lambda t: env_exp(t, 20)), 0.6)))
    # Ringing ears: 6.4 kHz tone fading over 7 s.
    write("ringing", shape(tone(n(7.0), 6400), lambda t: min(1.0, t * 3) * math.exp(-t * 0.35)), peak=0.35)
    # Helicopter rotor loop: 0.5 s pulses of low noise.
    rotor = [0.0] * n(1.0)
    for k in range(4):
        thump_k = shape(lowpass(noise(n(0.12)), 0.08), lambda t: env_exp(t, 30))
        o = int(k * 0.25 * RATE)
        for i, x in enumerate(thump_k):
            rotor[o + i] += x
    write("rotor_loop", rotor, peak=0.7)
    # Distant siren loop (two-tone sweep, 2 s).
    siren = mix(shape(sweep(n(1.0), 650, 950, 1.0), lambda t: 1.0), pad(shape(sweep(n(1.0), 950, 650, 1.0), lambda t: 1.0), 1.0))
    write("siren_loop", lowpass(siren, 0.3), peak=0.4)
    # Motorcycle rev.
    write("rev", mix(shape(sweep(n(1.2), 120, 320, 0.7), lambda t: min(1.0, t * 8) * env_exp(t, 1.5)),
                     gain(shape(lowpass(noise(n(1.2)), 0.3), lambda t: env_exp(t, 2)), 0.4)), peak=0.7)
    # Armour hit: short metallic ping (inharmonic partials) over a click (spec 13).
    arng = random.Random(4321)
    ping = mix(*[gain(shape(tone(n(0.35), f), lambda t, r=r: env_exp(t, r)), g)
                 for f, r, g in ((1180, 16, 1.0), (2710, 22, 0.6), (4130, 30, 0.35), (5900, 40, 0.2))])
    click = shape([arng.uniform(-1, 1) for _ in range(n(0.03))], lambda t: env_exp(t, 160))
    write("armor_hit", mix(ping, gain(highpass(click, 0.3), 0.7)), peak=0.6)
    # Armour break: heavy clank + crunch + falling tinkles.
    clank = mix(*[gain(shape(tone(n(0.6), f), lambda t, r=r: env_exp(t, r)), g)
                  for f, r, g in ((520, 9, 1.0), (1370, 12, 0.7), (2260, 16, 0.45), (3480, 22, 0.3))])
    crunch = shape(lowpass([arng.uniform(-1, 1) for _ in range(n(0.25))], 0.35), lambda t: env_exp(t, 18))
    tinks = mix(*[pad(shape(tone(n(0.15), arng.uniform(3000, 6500)), lambda t: env_exp(t, 35)), arng.uniform(0.06, 0.4))
                  for _ in range(7)])
    write("armor_break", mix(gain(clank, 0.9), gain(crunch, 0.8), gain(tinks, 0.25)), peak=0.8)
    print("wrote", len(list(OUT.glob("*.wav"))), "sounds to", OUT)


if __name__ == "__main__":
    main()
