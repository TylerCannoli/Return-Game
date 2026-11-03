"""Composes and renders the game's music (spec 18) into assets/audio/music/<slot>.ogg.

  audio-python tools/gen_music.py                     # all ten tracks (+ spectrogram PNGs)
  audio-python tools/gen_music.py --only park,chase   # some tracks
  audio-python tools/gen_music.py --check             # verify the files: exact bar lengths, peaks
  audio-python tools/gen_music.py --no-png            # skip the spectrograms
  audio-python tools/gen_music.py --patch-imports     # after `godot --headless --path . --import`: set
                                                      # loop/bpm/beat_count on the loop tracks' .import files

Seeded and deterministic. Each track is data (key, BPM, chord timeline, sections) plus per-section
instrument parts, rendered by tools/music_lib.py. Loop tracks are an exact number of bars: one extra
tail is rendered and folded back onto the start, so reverb and delay tails wrap across the seam.

Motifs (written once, reused):
  MAIN_THEME  minor, 8 bars. Head cell: tonic, up a fifth, step down twice (A E D C in A minor).
              title (A minor), prologue_combat B sections (A minor over the Phrygian set), chase (C minor,
              fast), aftermath reprise (D minor, slow), district (C minor, re-rhythmed), prism_club hook.
  HER_MOTIF   major, 4 bars, childlike (do do re mi SOL mi): park (D), radio_song verse/chorus (G),
              aftermath (D minor, broken: the leap to SOL never arrives).
"""
from __future__ import annotations

import argparse
import gc
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio_dsp as D  # noqa: E402
import music_lib as M  # noqa: E402
from music_lib import Song, Timeline, motif  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/audio/music"
SHOTS = ROOT / "docs/screenshots"
SHOT_DATE = "2026-11-02"

# ======================================================================================
# motifs
# ======================================================================================
MAIN_THEME = [  # (semitones from the minor tonic, beats); A minor: A E D C | D C B G | A E D C | F E D | ...
    (0, 1), (7, 1.5), (5, .5), (3, 1),
    (5, .5), (3, .5), (2, 1), (-2, 2),
    (0, 1), (7, 1.5), (5, .5), (3, 1),
    (8, 1.5), (7, .5), (5, 2),
    (3, 1), (5, .5), (7, 1.5), (0, 1),
    (2, 1), (3, .5), (2, .5), (-2, 2),
    (-4, 1), (0, 1), (3, 1), (7, 1),
    (5, 1.5), (2, .5), (7, 2),
]
THEME_CHORDS = ["Am", "G", "Am", "Dm", "F", "G", "Fmaj7", [("E7sus4", 2), ("E7", 2)]]  # in A minor

# District variation: same contour, syncopated (pickups on the & of 1, pushed long notes).
THEME_VARIATION = [
    (None, .5), (0, .5), (7, 1), (5, .5), (3, 1.5),
    (5, .5), (3, .5), (2, .5), (-2, 2.5),
    (None, .5), (0, .5), (7, 1), (5, .5), (3, .75), (2, .25), (3, .5),
    (8, 1.5), (7, .5), (5, 1), (3, 1),
    (3, .5), (5, .5), (7, 1.5), (12, 1.5),
    (10, 1), (8, .5), (7, .5), (5, 2),
    (3, 1), (7, 1), (8, 1), (12, 1),
    (10, 1.5), (7, .5), (11, 2),
]

HER_MOTIF = [  # (semitones from the major tonic, beats): C C D E G E | D E D C | C C D E A G | E D C
    (0, .5), (0, .5), (2, .5), (4, .5), (7, 1.5), (4, .5),
    (2, 1), (4, .5), (2, .5), (0, 2),
    (0, .5), (0, .5), (2, .5), (4, .5), (9, 1.5), (7, .5),
    (4, 1), (2, 1), (0, 2),
]


def tr(chords, semis: int):
    """Transpose a chord list (symbols, 'A|B' splits and [(sym, beats)] bars)."""
    names = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]

    def one(sym: str) -> str:
        r = sym[:2] if len(sym) > 1 and sym[1] in "#b" else sym[:1]
        rest = sym[len(r):]
        out = names[(M.PC[r] + semis) % 12]
        if "/" in rest and not rest.startswith("6/9"):
            q, b = rest.split("/")
            return out + q + "/" + names[(M.PC[b] + semis) % 12]
        return out + rest

    res = []
    for c in chords:
        if isinstance(c, str):
            res.append("|".join(one(p) for p in c.split("|")))
        else:
            res.append([(one(s), b) for s, b in c])
    return res


def tl_sections(sections):
    """[(name, bars_list), ...] -> (Timeline, {name: (start_bar, end_bar)}) (names unique)."""
    tl, where, bar = Timeline(), {}, 0
    for name, bars in sections:
        tl.add_bars(bars, start_bar=bar)
        where[name] = (bar, bar + len(bars))
        bar += len(bars)
    return tl, where


def rng_bars(*spans):
    out = []
    for a, b in spans:
        out += list(range(a, b))
    return out


# ======================================================================================
# title — A minor, 90 BPM, 25 bars + ring-out. The MAIN THEME.
# ======================================================================================
def title():
    S = Song("title", 90, 25, loop=False, tail=6.5, seed=11)
    intro = ["Am", "G", "Fmaj7", [("Esus4", 2), ("E", 2)]]
    outro = ["Fmaj7", "G", [("Esus4", 2), ("E", 2)], "Am", "Am"]
    tl, W = tl_sections([("intro", intro), ("A", THEME_CHORDS), ("B", THEME_CHORDS), ("outro", outro)])
    end = 100

    pad = S.stem("pad", level=-15, rev=0.35, duck=0.3)
    pad.notes(M.pad, S.chords(tl, 0, end, lo=52, hi=74), cutoff=2000.0, attack=0.9, release=2.5)
    pad.sweep(lambda b: 350 * (20 ** np.clip(b / 16, 0, 1)), q=0.9, b0=0, b1=17)

    arp = S.stem("arp", rev=0.25, dly=0.22, duck=0.45)
    arp.notes(M.pluck, S.arp(tl, 0, 80, order=(0, 1, 2, 3, 4, 3, 2, 1), lo=57, hi=76), cutoff=500.0,
              env_amt=2600.0, decay=0.11)
    arp.sweep(lambda b: 300 * (25 ** np.clip(b / 16, 0, 1)), q=1.2, b0=0, b1=17)
    arp.sweep(lambda b: 7000 * (0.12 ** np.clip((b - 72) / 8, 0, 1)), q=0.9, b0=72, b1=82)

    bs = S.stem("bass", duck=0.35)
    eighths = [(i * 2, 1.6, 0, 0.95 if i % 2 == 0 else 0.7) for i in range(8)]
    octs = [(i * 2, 1.6, 12 if i % 4 == 3 else 0, 0.95 if i % 2 == 0 else 0.72) for i in range(8)]
    bs.notes(M.bass, S.bassline(tl, range(4, 12), eighths, lo=33), cutoff=240.0, env_amt=900.0, decay=0.1)
    bs.notes(M.bass, S.bassline(tl, range(12, 20), octs, lo=33), cutoff=300.0, env_amt=1300.0, decay=0.1)
    bs.notes(M.bass, S.bassline(tl, range(20, 23), [(0, 15, 0, 0.9)], lo=33), cutoff=200.0, env_amt=400.0,
             decay=0.3)
    bs.notes(M.bass, [(92, 33, 7.5, 0.9)], cutoff=200.0, env_amt=300.0, decay=0.5, release=1.5)

    kd = S.stem("kick", level=-10)
    sn = S.stem("snare", rev=0.55)
    hh = S.stem("hats", pan=0.2, rev=0.1)
    cy = S.stem("cym", rev=0.3, pan=-0.2)
    fx = S.stem("fx", rev=0.5)
    S.drums(kd, M.kick("synth"), "X.......X.....x.", range(4, 12), is_kick=True)
    S.drums(sn, M.snare("big"), "........X.......", range(4, 12))
    S.drums(hh, M.hat(0.04), "x.x.x.x.x.o.x.x.", range(4, 12))
    S.drums(kd, M.kick("synth"), "X.....x.X.......", range(12, 20), is_kick=True)
    S.drums(sn, M.snare("big"), "....X.......X...", range(12, 19))
    S.drums(sn, M.snare("big"), "....X.......X.xx", [19])
    S.drums(hh, M.hat(0.04), "xoxoxoxXxoxoxoxo", range(12, 20))
    S.drums(hh, M.hat(0.25), "......x.......x.", range(12, 20), vel=0.6)
    S.roll(sn, M.snare("tight"), 47, 1, 0.25, 0.2, 0.6)
    for t, p in ((78, 45), (78.5, 43), (79, 40), (79.5, 36)):
        kd.add(M.tom(p), t, 0.7)
    for b in (16, 48, 92):
        cy.add(M.cymbal("crash"), b, 0.9)
    fx.add(M.riser(S.sec(8)), 8)
    rev_crash = M.cymbal("crash")[::-1].copy()
    fx.add(rev_crash, 16 - len(rev_crash) / D.SR / S.spb, 0.4)
    fx.add(M.impact(4.0), 92, 0.9)

    ld = S.stem("lead", rev=0.3, dly=0.28)
    a, _ = motif(MAIN_THEME, 69, 16)
    b, _ = motif(MAIN_THEME, 69, 48)
    ld.lead(a, cutoff=1400.0, env_amt=2200.0, vib_depth=0.18)
    ld.lead(b, wave="supersaw", cutoff=1800.0, env_amt=2500.0, octave_up=0.35, vib_depth=0.2)
    coda = [(80, 69, 2), (82, 72, 2), (84, 74, 1.5), (85.5, 71, .5), (86, 67, 2), (88, 71, 2), (90, 68, 2),
            (92, 69, 7)]
    ld.lead([(t, p, l * 0.95, 0.85) for t, p, l in coda], cutoff=1300.0, env_amt=1500.0, release=1.5,
            vib_depth=0.22)
    bl = S.stem("bells", level=-20, rev=0.4, dly=0.3, pan=-0.25)
    bl.notes(M.bell, [(4, 81, 1, 0.7), (5, 88, 1.5, 0.6), (6.5, 86, .5, 0.5), (7, 84, 1, 0.6),
                      (12, 81, 1, 0.5), (13, 88, 3, 0.45)])
    bl.notes(M.bell, [n for n in motif(MAIN_THEME, 81, 48, vel=0.6)[0] if n[2] >= 0.9])
    return S, M.mixdown(S, rev_secs=2.8, target_rms=-17.0, fade_end=2.0)


# ======================================================================================
# prologue — E Phrygian, 105 BPM, 48 bars. explore + combat share the chord timeline.
# ======================================================================================
P_A = ["Em", "Em", "F/E", "Em", "Cmaj7", "Dm", "Fmaj7#11", "Em"]
P_B = ["Am7", "G", "Fmaj7", "Em", "Am7", "G", "Dm7", "F/E"]
PRO_SECTIONS = [("A1", P_A), ("A2", P_A), ("B1", P_B), ("A3", P_A), ("B2", P_B), ("A4", P_A)]


def prologue(kind: str):
    S = Song(f"prologue_{kind}", 105, 48, loop=True, tail=5.0, seed=21 if kind == "explore" else 22)
    tl, W = tl_sections(PRO_SECTIONS)
    pad = S.stem("pad", level=-15 if kind == "explore" else -19, rev=0.5, duck=0.0 if kind == "explore" else 0.5)
    pad.notes(M.pad, S.chords(tl, 0, 192, lo=59, hi=81), cutoff=1300.0, attack=1.6, release=2.0, detune=9.0,
              voices=5)
    if kind == "explore":
        _prologue_explore(S, tl, W)
        return S, M.mixdown(S, rev_secs=3.2, rev_damp=5000, target_rms=-18.5)
    _prologue_combat(S, tl, W)
    return S, M.mixdown(S, rev_secs=2.0, target_rms=-15.5)


def _prologue_explore(S: Song, tl: Timeline, W):
    dr = S.stem("drone", level=-14, rev=0.3)
    for name, (a, b) in W.items():
        root = M.bass_pitch(tl.at(a * 4), 28)
        dr.add(M.drone(root, S.sec((b - a) * 4) - 1.0, cutoff=380.0, attack=2.5, release=3.0), a * 4)
    pulse = S.stem("pulse", level=-12, dly=0.12, pan=0.0)
    p8 = [(i * 2, 1.2, 0, 0.9 if i % 4 == 0 else 0.55) for i in range(8)]
    p16 = [(i, 0.7, 12 if i in (6, 14) else 0, 0.9 if i % 4 == 0 else (0.6 if i % 2 == 0 else 0.4)) for i in range(16)]
    calm = rng_bars(W["A1"], W["A4"])
    tense = rng_bars(W["A2"], W["B1"], W["A3"], W["B2"])
    kw = dict(cutoff=170.0, env_amt=700.0, decay=0.06, q=1.8, sub=0.25, sustain=0.3, drive=1.2)
    pulse.notes(M.bass, S.bassline(tl, calm, p8, lo=40), **kw)
    pulse.notes(M.bass, S.bassline(tl, tense, p16, lo=40), **kw)
    tick = S.stem("tick", level=-26, pan=0.3, rev=0.15)
    S.drums(tick, M.hat(0.02), "x.o.x.oox.o.x.o.", tense)
    S.drums(tick, M.rim(), "......x.........", rng_bars(W["B1"], W["B2"]), vel=0.5, pan=-0.4)
    thump = S.stem("thump", level=-16, rev=0.2)
    S.drums(thump, M.kick("soft"), "X.........x.....", rng_bars(W["B1"], W["A3"], W["B2"]), is_kick=True)
    bl = S.stem("bells", rev=0.45, dly=0.35, pan=-0.3)
    cell = [(0, 1.5), (7, 1.5), (5, .5), (3, 4.5)]
    for sec in ("A2", "A3"):
        a, b = W[sec]
        for bar in range(a, b, 4):
            bl.notes(M.bell, motif(cell, 76, bar * 4, vel=0.7)[0], ratio=3.5, decay=1.6)
    for sec in ("B1", "B2"):
        a, b = W[sec]
        for bar in (a + 1, a + 5):
            bl.notes(M.bell, motif([(0, 1), (-2, 1), (-4, 1), (-5, 5)], 81, bar * 4, vel=0.55)[0], decay=1.4)
    fx = S.stem("fx", rev=0.5)
    for sec in ("B1", "B2"):
        fx.add(M.riser(S.sec(8), f0=200.0, f1=5000.0), (W[sec][1] - 2) * 4)


def _prologue_combat(S: Song, tl: Timeline, W):
    kd = S.stem("kick")
    sn = S.stem("snare", rev=0.3)
    cl = S.stem("clap", rev=0.3)
    hh = S.stem("hats", pan=0.25)
    oh = S.stem("ohat", pan=-0.2)
    cy = S.stem("cym", rev=0.3)
    toms = S.stem("toms", rev=0.2)
    A = rng_bars(W["A1"], W["A2"], W["A3"], W["A4"])
    B = rng_bars(W["B1"], W["B2"])
    fills = [7, 15, 23, 31, 39, 47]
    nofill = [b for b in range(48) if b not in fills]
    S.drums(kd, M.kick("dark"), "X...X...X...X...", [b for b in A if b not in fills], is_kick=True)
    S.drums(kd, M.kick("dark"), "X...X...X..xX..x", [b for b in B if b not in fills], is_kick=True)
    S.drums(kd, M.kick("dark"), "X...X...X.......", fills, is_kick=True)
    S.drums(sn, M.snare("synth"), "....X.......X...", nofill)
    S.drums(cl, M.clap(), "....X.......X...", rng_bars(W["A2"], W["B1"], W["A3"], W["B2"]))
    S.drums(hh, M.hat(0.035), "xoxxxoxxxoxxxoxx", range(48))
    S.drums(oh, M.hat(0.22), "..x...x...x...x.", B)
    for f in fills:
        S.roll(toms, M.tom(47), f * 4 + 2, 0.5, 0.125, 0.5, 0.7)
        S.roll(toms, M.tom(43), f * 4 + 2.5, 0.5, 0.125, 0.6, 0.8)
        S.roll(toms, M.tom(38), f * 4 + 3, 1.0, 0.125, 0.7, 1.0)
        sn.add(M.snare("synth"), f * 4 + 1, 0.8)
    for b in range(0, 48, 8):
        cy.add(M.cymbal("crash"), b * 4, 0.9)
    bs = S.stem("bass", duck=0.5)
    riff = [0, 0, 12, 0, 0, 0, 12, 1, 0, 0, 12, 0, 0, 10, 12, 1]
    pat = [(i, 0.85, iv, 1.0 if i % 4 == 0 else 0.75) for i, iv in enumerate(riff)]
    bs.notes(M.bass, S.bassline(tl, A, pat, lo=28), cutoff=280.0, env_amt=2200.0, decay=0.09, q=2.2, drive=2.6,
             sub=0.6, sustain=0.6)
    bs.notes(M.bass, S.bassline(tl, B, pat, lo=28), cutoff=260.0, env_amt=3200.0, decay=0.1, q=4.5, drive=3.0,
             sub=0.6, sustain=0.55)
    st = S.stem("stab", rev=0.2, dly=0.15, duck=0.4, pan=0.15)
    cellriff = [(0, .5), (None, .25), (0, .25), (7, .5), (None, .25), (5, .5), (None, .25), (3, .75), (None, 1)]
    for sec in ("A2", "A3"):
        a, b = W[sec]
        for bar in range(a, b):
            if bar % 2 == 0:
                st.notes(M.pluck, motif(cellriff, 52, bar * 4, vel=0.85)[0], wave="saw", cutoff=900.0,
                         env_amt=3500.0, decay=0.1, q=2.0)
    ld = S.stem("lead", rev=0.25, dly=0.25)
    for sec in ("B1", "B2"):
        notes, _ = motif(MAIN_THEME, 69, W[sec][0] * 4, vel=0.95)
        ld.lead(notes, wave="saw", cutoff=1600.0, env_amt=3000.0, drive=2.0, octave_up=0.3, vib_depth=0.12)
    fx = S.stem("fx", rev=0.4)
    for sec in ("B1", "B2"):
        fx.add(M.riser(S.sec(8)), (W[sec][0] - 2) * 4)


# ======================================================================================
# park — D major (Lydian colour), 108 BPM, 40 bars. Introduces the HER MOTIF.
# ======================================================================================
def park():
    S = Song("park", 108, 40, loop=True, tail=4.5, seed=31)
    PA = ["Dmaj7", "E/D", "Bm7", "Gmaj9"]
    PB = ["Em7", "F#m7", "Gmaj7", [("A7sus4", 2), ("A7", 2)]]
    tl, W = tl_sections([("intro", PA), ("A1", PA + PA), ("B", PB + PB), ("A2", PA + PA), ("brk", PB),
                         ("A3", PA), ("outro", PA)])
    D5 = 74
    ep = S.stem("keys", level=-12, rev=0.3, dly=0.08, duck=0.15)
    ep.notes(M.epiano, S.chords(tl, 0, 160, lo=54, hi=74, rhythm=[(0, 1.4), (1.5, 2.4)], vel=0.7), vel=0.55)
    pad = S.stem("pad", level=-17, rev=0.45, duck=0.25)
    pad.notes(M.pad, S.chords(tl, W["A1"][0] * 4, W["A3"][1] * 4, lo=57, hi=79, size=3), cutoff=1500.0,
              attack=1.2, release=1.8, warm=0.7, detune=10.0, voices=5)
    groove = rng_bars(W["A1"], W["B"], W["A2"], W["A3"])
    bs = S.stem("bass", level=-12, duck=0.3)
    bpat = [(0, 5, 0, 0.9), (6, 2, 0, 0.65), (8, 4, 0, 0.85), (12, 2, 7, 0.65), (14, 2, 12, 0.6)]
    bs.notes(M.bass, S.bassline(tl, groove, bpat, lo=38), cutoff=320.0, env_amt=600.0, decay=0.18, q=0.8,
             drive=1.0, sub=0.7, wave="square")
    kd = S.stem("kick", level=-13)
    pr = S.stem("perc", level=-20, rev=0.25, pan=-0.15)
    sh = S.stem("shaker", level=-29, pan=0.3)
    hh = S.stem("hats", pan=0.2)
    S.drums(kd, M.kick("soft"), "X.....x.X.......", groove, is_kick=True)
    S.drums(pr, M.rim(), "....x.......x...", rng_bars(W["A1"], W["B"], W["A3"]), vel=0.7)
    S.drums(pr, M.clap(1), "....x.......x...", rng_bars(W["A2"]), vel=0.8)
    S.drums(sh, M.shaker(), "x.o.x.o.x.o.x.oo", range(40), swing=0.12)
    S.drums(hh, M.hat(0.03), "..x...x...x...x.", rng_bars(W["A2"]))
    S.roll(pr, M.rim(), W["A2"][0] * 4 - 1, 1, 0.25, 0.3, 0.7)
    ld = S.stem("lead", rev=0.35, dly=0.22)
    kw = dict(wave="tri", cutoff=2600.0, env_amt=900.0, vib_depth=0.12, vib_rate=4.8, glide=0.03,
              attack=0.02, release=0.35)
    for sec, octv in (("A1", 0), ("A2", 0), ("A3", 0)):
        a, b = W[sec]
        for bar in range(a, b, 4):
            ld.lead(motif(HER_MOTIF, D5 + octv, bar * 4, vel=0.85)[0], **kw)
    answer = [(2, 1), (4, .5), (7, 1.5), (4, 1), (4, 1), (7, 1), (11, 1.5), (9, .5),
              (7, 2), (4, 1), (2, 1), (2, 1), (0, 1), (-1, 1), (None, 1)]
    ld.lead(motif(answer, D5, W["B"][0] * 4, vel=0.8)[0], **kw)
    bl = S.stem("bells", rev=0.4, dly=0.3, pan=-0.3)
    bl.notes(M.bell, S.arp(tl, W["B"][0] * 4, W["B"][1] * 4, rate=0.5, order=(0, 2, 1, 3, 2, 4, 3, 1), lo=69,
                           hi=88, size=4, vel=0.6), ratio=2.0, index=1.6, decay=0.9)
    bl.notes(M.bell, motif(HER_MOTIF, D5 + 12, (W["B"][0] + 4) * 4, vel=0.75)[0], ratio=3.5, decay=1.4)
    bl.notes(M.bell, motif(HER_MOTIF, D5 + 12, W["A2"][0] * 4, vel=0.55)[0], ratio=3.5, decay=1.2)
    bl.notes(M.bell, motif(HER_MOTIF[:6], D5 + 12, W["brk"][0] * 4, stretch=2.0, vel=0.7)[0], ratio=3.5,
             decay=2.0)
    return S, M.mixdown(S, rev_secs=2.2, target_rms=-18.0)


# ======================================================================================
# radio_song — G major, 120 BPM, 32 bars. Her song: the HER MOTIF as a pop melody.
# ======================================================================================
def radio_song():
    S = Song("radio_song", 120, 32, loop=True, tail=4.0, seed=41)
    G4 = 67
    V = ["G", "D/F#", "Em7", "Cmaj7"]
    tl, W = tl_sections([("intro", V), ("verse", V + V), ("pre", ["Am7", "Bm7", "Cmaj7", "D"]),
                         ("chorus", ["C", "D", "Bm7", "Em7", "C", "D", "G", [("Dsus4", 2), ("D", 2)]]),
                         ("post", ["C", "D", "G", "G"]), ("bridge", ["Em7", "C", "G/B", "D"])])
    verse_end = [(4, .5), (2, .5), (4, .5), (7, .5), (9, 2)]
    verse = HER_MOTIF + HER_MOTIF[:15] + verse_end
    pre = [(2, 1), (5, 1), (9, 2), (4, 1), (7, 1), (11, 2), (5, 1), (9, 1), (12, 2), (11, 1), (9, .5), (11, .5), (14, 2)]
    chorus = [(9, .5), (9, .5), (7, .5), (9, .5), (12, 1.5), (9, .5),
              (11, 1), (9, .5), (7, .5), (2, 2),
              (7, .5), (7, .5), (9, .5), (11, .5), (16, 1.5), (14, .5),
              (12, 1), (11, .5), (9, .5), (7, 1), (4, 1),
              (9, .5), (9, .5), (7, .5), (9, .5), (12, 1.5), (14, .5),
              (16, 1), (14, .5), (12, .5), (11, 2),
              (12, .5), (12, .5), (14, .5), (16, .5), (19, 1.5), (16, .5),
              (14, 1), (16, .5), (14, .5), (12, 2)]
    bridge = [(4, 4), (5, 2), (9, 2), (7, 4), (11, 2), (14, 2)]
    ld = S.stem("lead", rev=0.25, dly=0.2)
    kw = dict(wave="square", pw=0.35, cutoff=2400.0, env_amt=2500.0, vib_depth=0.14, vib_rate=5.6, glide=0.035,
              attack=0.006, release=0.2)
    ld.lead(motif(verse, G4, W["verse"][0] * 4)[0], **kw)
    ld.lead(motif(pre, G4, W["pre"][0] * 4)[0], **kw)
    ld.lead(motif(chorus, G4, W["chorus"][0] * 4, vel=1.0)[0], **kw)
    ld.lead(motif(bridge, G4, W["bridge"][0] * 4, vel=0.8)[0], **dict(kw, release=0.6))
    l2 = S.stem("lead2", level=-18, rev=0.2, pan=0.2)  # chorus octave-down double
    l2.lead(motif(chorus, G4 - 12, W["chorus"][0] * 4, vel=0.9)[0], wave="saw", cutoff=1500.0, env_amt=1500.0,
            vib_depth=0.1)
    bl = S.stem("bells", rev=0.35, dly=0.25, pan=-0.3)
    bl.notes(M.bell, motif(HER_MOTIF, G4 + 12, 0, vel=0.8)[0], ratio=3.5, decay=1.0)
    bl.notes(M.bell, motif(HER_MOTIF, G4 + 12, W["post"][0] * 4, vel=0.85)[0], ratio=3.5, decay=1.0)
    bl.notes(M.bell, S.arp(tl, W["chorus"][0] * 4, W["chorus"][1] * 4, rate=0.25, order=(0, 1, 2, 3, 4, 3, 2, 1),
                           lo=72, hi=91, vel=0.45), ratio=2.0, index=1.2, decay=0.4)
    keys = S.stem("keys", rev=0.2, duck=0.2)
    comp = [(0, .9), (1.5, .9), (2.5, .4), (3, .9)]
    keys.notes(M.epiano, S.chords(tl, 0, W["pre"][1] * 4, lo=55, hi=74, rhythm=comp, vel=0.7), vel=0.6)
    keys.notes(M.epiano, S.chords(tl, W["bridge"][0] * 4, 128, lo=55, hi=74, vel=0.6), vel=0.5)
    st = S.stem("stabs", level=-17, rev=0.2, duck=0.5, pan=0.1)
    st.notes(M.pluck, S.chords(tl, W["chorus"][0] * 4, W["post"][1] * 4, lo=60, hi=79,
                               rhythm=[(0, .3), (.5, .3), (1.5, .3), (2, .3), (3, .3), (3.5, .3)], vel=0.8),
             wave="supersaw", cutoff=1800.0, env_amt=4000.0, decay=0.12, q=0.9)
    pad = S.stem("pad", rev=0.4, duck=0.45)
    pad.notes(M.pad, S.chords(tl, W["pre"][0] * 4, W["post"][1] * 4, lo=55, hi=76), cutoff=3000.0, attack=0.4)
    bs = S.stem("bass", duck=0.35)
    vpat = [(0, 3, 0), (3, 1, 0), (6, 2, 0), (8, 3, 0), (11, 1, 0), (14, 2, 12, 0.7)]
    cpat = [(i * 2, 1.5, 12 if i % 2 else 0, 0.95 if i % 2 == 0 else 0.75) for i in range(8)]
    kw = dict(cutoff=420.0, env_amt=1800.0, decay=0.1, q=1.3, drive=1.4, sub=0.7)
    bs.notes(M.bass, S.bassline(tl, rng_bars(W["verse"], W["pre"]), vpat, lo=31), **kw)
    bs.notes(M.bass, S.bassline(tl, rng_bars(W["chorus"], W["post"]), cpat, lo=31), **kw)
    bs.notes(M.bass, S.bassline(tl, rng_bars(W["intro"], W["bridge"]), [(0, 7, 0, 0.8), (8, 7, 0, 0.7)], lo=31), **kw)
    kd = S.stem("kick")
    cl = S.stem("clap", rev=0.3)
    hh = S.stem("hats", pan=0.25)
    oh = S.stem("ohat", pan=-0.25)
    cy = S.stem("cym", rev=0.3)
    S.drums(kd, M.kick("synth"), "X.......X.x.....", rng_bars(W["verse"], W["pre"]), is_kick=True)
    S.drums(kd, M.kick("synth"), "X...X...X...X...", rng_bars(W["chorus"], W["post"]), is_kick=True)
    S.drums(kd, M.kick("synth"), "X...............", rng_bars(W["intro"], (28, 31)), is_kick=True)
    S.drums(cl, M.clap(2), "....X.......X...", rng_bars(W["verse"], W["pre"], W["chorus"], W["post"]))
    S.drums(hh, M.hat(0.03), "x.x.x.x.x.x.x.x.", rng_bars(W["intro"], W["verse"], W["pre"]))
    S.drums(hh, M.hat(0.03), "xoxoxoxoxoxoxoxo", rng_bars(W["chorus"], W["post"]))
    S.drums(oh, M.hat(0.2), "..x...x...x...x.", rng_bars(W["chorus"], W["post"]))
    S.roll(cl, M.clap(3), W["chorus"][0] * 4 - 2, 2, 0.25, 0.3, 0.9)
    S.roll(cl, M.snare("tight"), 124, 4, 0.25, 0.2, 0.8)
    for b in (W["chorus"][0], W["post"][0]):
        cy.add(M.cymbal("crash"), b * 4, 0.8)
    return S, M.mixdown(S, rev_secs=1.8, target_rms=-16.5)


# ======================================================================================
# chase — C minor, 168 BPM, 43 bars + final hit. Builds every 4-8 bars; theme at 20 and 36.
# ======================================================================================
def chase():
    S = Song("chase", 168, 43, loop=False, tail=3.5, seed=51)
    PR = ["Cm", "Cm", "Ab", "Bb", "Cm", "Cm", "Fm", "G"]
    TH = tr(THEME_CHORDS, 3)
    tl, W = tl_sections([("s1", PR), ("s2", PR), ("s3", PR[:4]), ("theme", TH), ("acid", PR),
                         ("peak", TH[:7]), ("end", ["Cm"])])
    end = 172
    kd = S.stem("kick")
    sn = S.stem("snare", rev=0.3)
    hh = S.stem("hats", pan=0.25)
    rd = S.stem("ride", pan=-0.3)
    cy = S.stem("cym", rev=0.3)
    toms = S.stem("toms", rev=0.2)
    S.drums(kd, M.kick("dark"), "X...X...X...X...", range(0, 43), is_kick=True)
    S.drums(sn, M.snare("synth"), "....X.......X...", [b for b in range(4, 43) if b not in (19, 35)])
    S.drums(hh, M.hat(0.03), "x.x.x.x.x.x.x.x.", range(0, 4))
    S.drums(hh, M.hat(0.03), "xoxXxoxXxoxXxoxX", range(4, 43))
    S.drums(rd, M.cymbal("ride"), "x.x.x.x.x.x.x.x.", range(28, 43))
    for f in (11, 19, 27, 35):
        S.roll(toms, M.tom(50), f * 4 + 2, 0.5, 0.125, 0.5, 0.8)
        S.roll(toms, M.tom(45), f * 4 + 2.5, 0.5, 0.125, 0.6, 0.9)
        S.roll(toms, M.tom(40), f * 4 + 3, 1.0, 0.125, 0.8, 1.0)
    S.roll(sn, M.snare("tight"), 19 * 4, 2, 0.25, 0.3, 0.7)
    S.roll(sn, M.snare("tight"), 35 * 4, 2, 0.125, 0.3, 0.9)
    for b in range(4, 43, 4):
        cy.add(M.cymbal("crash"), b * 4, 0.9 if b % 8 == 4 else 0.5)
    bs = S.stem("bass", duck=0.45)
    p16 = [(i, 0.8, 12 if i % 8 == 6 else 0, 1.0 if i % 4 == 0 else 0.72) for i in range(16)]
    bs.notes(M.bass, S.bassline(tl, range(0, 28), p16, lo=36), cutoff=300.0, env_amt=1800.0, decay=0.07, q=1.6,
             drive=2.0, sub=0.5, sustain=0.5)
    bs.notes(M.bass, S.bassline(tl, range(28, 36), p16, lo=36), cutoff=280.0, env_amt=3800.0, decay=0.08, q=5.0,
             drive=2.6, sub=0.5, sustain=0.5)
    bs.notes(M.bass, S.bassline(tl, range(36, 43), p16, lo=36), cutoff=400.0, env_amt=2500.0, decay=0.07, q=2.0,
             drive=2.4, sub=0.5, sustain=0.5)
    bs.sweep(lambda b: 250 * (30 ** np.clip(b / 16, 0, 1)), q=1.0, b0=0, b1=17)
    sub = S.stem("sub", duck=0.6)
    sub.notes(M.bass, S.bassline(tl, range(0, 43), [(0, 15, 0, 0.9)], lo=24), cutoff=120.0, env_amt=0.0, sub=1.0,
              drive=1.0, attack=0.02)
    st = S.stem("stabs", rev=0.2, duck=0.5, pan=-0.1)
    st.notes(M.pluck, S.chords(tl, 16, end, lo=60, hi=79, rhythm=[(1.5, .3), (2.5, .2), (3.5, .3)], vel=0.8),
             wave="supersaw", cutoff=1500.0, env_amt=3500.0, decay=0.1)
    pad = S.stem("pad", rev=0.4, duck=0.6)
    pad.notes(M.pad, S.chords(tl, 80, end, lo=55, hi=76), cutoff=2500.0, attack=0.3)
    arp = S.stem("arp", dly=0.2, duck=0.4, pan=0.2)
    arp.notes(M.pluck, S.arp(tl, 48, end, rate=0.25, order=(0, 1, 2, 3, 4, 3, 2, 1), lo=60, hi=80), cutoff=700.0,
              env_amt=3000.0, decay=0.08, wave="square")
    ld = S.stem("lead", rev=0.25, dly=0.22)
    ld.lead(motif(MAIN_THEME, 72, W["theme"][0] * 4)[0], cutoff=1800.0, env_amt=3000.0, drive=1.8, vib_depth=0.15)
    peak = [n for n in motif(MAIN_THEME, 72, W["peak"][0] * 4)[0] if n[0] < W["peak"][1] * 4]
    peak.append((W["end"][0] * 4, 72, 3.5, 1.0))
    ld.lead(peak, wave="supersaw", cutoff=2200.0, env_amt=3000.0, octave_up=0.4, drive=1.5, release=1.0)
    fx = S.stem("fx", rev=0.45)
    fx.add(M.riser(S.sec(8)), 8)
    fx.add(M.riser(S.sec(16), tone=0.3), 64)
    fx.add(M.riser(S.sec(16)), 128)
    fx.add(M.impact(3.5), end, 1.0)
    cy.add(M.cymbal("crash"), end, 1.0)
    return S, M.mixdown(S, rev_secs=1.6, target_rms=-15.5, fade_end=1.5)


# ======================================================================================
# aftermath — D minor, 70 BPM, 25 bars + ring-out. Grief; HER MOTIF broken; MAIN THEME reprise.
# ======================================================================================
def aftermath():
    S = Song("aftermath", 70, 25, loop=False, tail=7.0, seed=61)
    BR = ["Dm", "Bbmaj7", "Gm7", [("Asus4", 2), ("A", 2)]]
    TH = tr(THEME_CHORDS, -7)
    tl, W = tl_sections([("wake", ["Dmadd9"] * 6), ("broken", BR + BR), ("theme", TH),
                         ("reveal", ["Dmadd9", "Bbmaj7", "Dmadd9"])])
    end = 100
    dr = S.stem("drone", level=-15, rev=0.4)
    dr.add(M.drone(38, S.sec(end) - 2.0, cutoff=260.0, attack=7.0, release=6.0), 0)
    ring = S.stem("ring", rev=0.3)
    L = D.n(16)
    t = D.t_axis(L)
    tone = (D.sine(3150, L) + 0.6 * D.sine(3163, L)) * np.exp(-t / 5.0) * np.clip(t / 0.3, 0, 1)
    ring.add(tone, 0)
    hb = S.stem("heart", level=-14, rev=0.15)
    for beat in list(range(0, 24)) + list(range(24, 56, 2)):  # every beat, then slowing, then gone
        v = 0.9 - 0.5 * beat / 56
        hb.add(M.kick("heart"), beat, v)
        hb.add(M.kick("heart"), beat + 0.32, v * 0.6)
    hb.add(M.kick("heart"), 97, 0.4)
    hb.add(M.kick("heart"), 97.32, 0.25)
    pad = S.stem("pad", level=-15, rev=0.55)
    pad.notes(M.pad, S.chords(tl, 8, 88, lo=50, hi=72, size=4), cutoff=900.0, attack=3.0, release=3.0, warm=0.6,
              detune=8.0, voices=5)
    pad.notes(M.pad, S.chords(tl, 88, end, lo=50, hi=76, size=5), cutoff=2400.0, attack=1.5, release=6.0,
              detune=14.0)
    ep = S.stem("piano", level=-10, rev=0.5, dly=0.25)
    D5 = 74
    b0 = W["broken"][0] * 4
    broken = [  # the her motif in D minor, falling apart: the leap up never arrives
        (b0 + 0, 0, .5), (b0 + .5, 0, .5), (b0 + 1, 2, .5), (b0 + 1.5, 3, 2.5),
        (b0 + 8, 0, .5), (b0 + 8.5, 0, .5), (b0 + 9, 2, .5), (b0 + 9.5, 3, .5), (b0 + 11.25, 7, 2.5),
        (b0 + 16, 2, 1), (b0 + 17, 3, .5), (b0 + 17.5, 2, .5), (b0 + 19, 0, 3),
        (b0 + 24, 0, .5), (b0 + 24.5, 0, .5), (b0 + 25.25, 2, 1.0),
        (b0 + 28.5, -12, 3.5),
    ]
    ep.notes(M.epiano, [(b, D5 + iv, l, 0.75 - 0.1 * (i % 3)) for i, (b, iv, l) in enumerate(broken)], vel=0.5,
             decay=3.0)
    ep.notes(M.epiano, S.chords(tl, b0, b0 + 32, lo=50, hi=65, size=3, rhythm=[(0, 3.5)], vel=0.4), vel=0.35)
    th, _ = motif(MAIN_THEME, 62, W["theme"][0] * 4, vel=0.8, legato=1.0)
    ep.notes(M.epiano, th, vel=0.6, decay=3.0)
    ep.notes(M.epiano, S.chords(tl, W["theme"][0] * 4, W["theme"][1] * 4, lo=48, hi=62, size=3,
                                rhythm=[(0, 2), (2, 2)], vel=0.35), vel=0.35)
    bl = S.stem("bells", level=-22, rev=0.6, dly=0.4, pan=0.3)
    bl.notes(M.bell, [(b + 0.02, D5 + 12 + iv, l, 0.5) for b, iv, l in broken[::3]], ratio=3.5, decay=2.0)
    bs = S.stem("bass", level=-16)
    bs.notes(M.bass, S.bassline(tl, range(W["theme"][0], 22), [(0, 15, 0, 0.8)], lo=26), wave="square",
             cutoff=180.0, env_amt=150.0, decay=0.3, drive=1.0, sub=0.9, attack=0.05, release=0.5)
    ld = S.stem("lead", level=-13, rev=0.55, dly=0.3)
    ld.lead([n for n in th if n[0] >= (W["theme"][0] + 4) * 4], wave="tri", cutoff=2000.0, env_amt=400.0,
            attack=0.08, release=0.6, vib_depth=0.1, vib_rate=4.5)
    reveal = [(88, 74, 1.9, 0.8), (90, 81, 1.9, 0.85), (92, 79, 1.9, 0.8), (94, 77, 1.9, 0.75), (96, 74, 4, 0.7)]
    ld.lead(reveal, wave="supersaw", cutoff=1800.0, env_amt=800.0, attack=0.05, release=3.0, vib_depth=0.15)
    fx = S.stem("fx", level=-14, rev=0.7)
    fx.add(M.impact(5.0), 88, 1.0)
    fx.add(M.riser(S.sec(4), f0=150.0, f1=3000.0), 84, 0.5)
    return S, M.mixdown(S, rev_secs=4.2, rev_damp=4500, predelay=0.04, delay_beats=1.0, delay_fb=0.45,
                        target_rms=-20.0, fade_end=3.0)


# ======================================================================================
# district — C minor, 100 BPM, 80 bars (3:12). explore + combat share the timeline.
# ======================================================================================
D_V = ["Cm9", "Abmaj7", "Fm9", [("Gsus4", 2), ("G", 2)]]
D_A = tr(THEME_CHORDS, 3)
D_D = ["Fm9", "Dbmaj7", "Abmaj7", [("Gsus4", 2), ("G7", 2)]]
DIST_SECTIONS = [("intro", D_V + D_V), ("A", D_V + D_V), ("B", D_A), ("C", D_V + D_V), ("brk", D_D + D_D),
                 ("A2", D_V + D_V), ("B2", D_A), ("D", D_D + D_D), ("C2", D_V + D_V), ("outro", D_V + D_V)]
BRIDGE_LINE = [(8, 2), (7, 1), (3, 1), (5, 2), (8, 1), (12, 1), (7, 3), (3, 1), (5, 2), (2, 1), (-1, 1)]


def district(kind: str):
    S = Song(f"district_{kind}", 100, 80, loop=True, tail=5.0, seed=71 if kind == "explore" else 72)
    tl, W = tl_sections(DIST_SECTIONS)
    pad = S.stem("pad", level=-15 if kind == "explore" else -19, rev=0.45, duck=0.3 if kind == "explore" else 0.55)
    pad.notes(M.pad, S.chords(tl, 0, 320, lo=55, hi=77), cutoff=1700.0, attack=1.2, release=2.0)
    if kind == "explore":
        _district_explore(S, tl, W)
        return S, M.mixdown(S, rev_secs=2.8, delay_beats=0.75, target_rms=-18.0)
    _district_combat(S, tl, W)
    return S, M.mixdown(S, rev_secs=2.0, target_rms=-15.5)


def _district_explore(S: Song, tl: Timeline, W):
    C5 = 72
    arp = S.stem("arp", rev=0.25, dly=0.25, duck=0.35, pan=0.15)
    spans = [W[s] for s in ("intro", "A", "B", "C", "A2", "B2", "D", "C2", "outro")]
    for a, b in spans:
        arp.notes(M.pluck, S.arp(tl, a * 4, b * 4, rate=0.25, order=(0, 2, 1, 3, 2, 4, 3, 1), lo=60, hi=80),
                  cutoff=450.0, env_amt=2600.0, decay=0.13)
    arp.sweep(lambda b: 300 * (20 ** np.clip(b / 32, 0, 1)), q=1.1, b0=0, b1=33)
    arp.sweep(lambda b: 6000 * (0.05 ** np.clip((b - 288) / 32, 0, 1)), q=1.1, b0=288, b1=330)
    groove = rng_bars(W["A"], W["B"], W["C"], W["A2"], W["B2"], W["D"], W["C2"])
    bs = S.stem("bass", duck=0.35)
    pat = [(i * 2, 1.6, 12 if i in (2, 6) else 0, 0.9 if i % 2 == 0 else 0.7) for i in range(8)]
    bs.notes(M.bass, S.bassline(tl, groove, pat, lo=36), cutoff=220.0, env_amt=800.0, decay=0.12, q=1.2, drive=1.2)
    kd = S.stem("kick", level=-12)
    sn = S.stem("snare", level=-16, rev=0.5)
    hh = S.stem("hats", pan=0.25)
    S.drums(kd, M.kick("synth"), "X.........x.....", groove, is_kick=True)
    S.drums(sn, M.snare("big"), "........X.......", [b for b in groove if b >= W["B"][0]])
    S.drums(hh, M.hat(0.035), "x.o.x.o.x.o.x.oo", groove + rng_bars(W["outro"])[:4])
    for b in (W["B"][0] - 1, W["B2"][0] - 1, W["D"][0] - 1):
        S.roll(sn, M.snare("tight"), b * 4 + 2, 2, 0.25, 0.2, 0.6)
    ld = S.stem("lead", rev=0.3, dly=0.3)
    ld.lead(motif(THEME_VARIATION, C5, W["B"][0] * 4)[0], cutoff=1300.0, env_amt=2000.0, vib_depth=0.2, glide=0.06)
    ld.lead(motif(THEME_VARIATION, C5 + 12, W["B2"][0] * 4)[0], wave="supersaw", cutoff=1600.0, env_amt=2400.0,
            vib_depth=0.2, glide=0.06)
    ld.lead(motif(BRIDGE_LINE, C5, W["D"][0] * 4, vel=0.85)[0] + motif(BRIDGE_LINE, C5 + 12, W["D"][0] * 4 + 16,
                                                                    vel=0.75)[0],
            wave="square", pw=0.3, cutoff=1500.0, env_amt=1500.0, vib_depth=0.15)
    bl = S.stem("bells", rev=0.45, dly=0.35, pan=-0.3)
    cell = [(0, 1), (7, 1.5), (5, .5), (3, 5)]
    for sec in ("C", "C2", "brk"):
        a, b = W[sec]
        for bar in range(a, b, 2):
            bl.notes(M.bell, motif(cell, C5 + 12 if sec != "brk" else C5, bar * 4 + 0.5, vel=0.6)[0], decay=1.5)
    keys = S.stem("keys", rev=0.4, dly=0.1)
    keys.notes(M.epiano, S.chords(tl, W["brk"][0] * 4, W["brk"][1] * 4, lo=53, hi=72, rhythm=[(0, 2.5), (2.5, 1.5)],
                                  vel=0.6), vel=0.5)
    fx = S.stem("fx", rev=0.5)
    for sec in ("B", "B2"):
        fx.add(M.riser(S.sec(8)), (W[sec][0] - 2) * 4)
    fx.add(M.riser(S.sec(16)), (W["brk"][1] - 4) * 4)


def _district_combat(S: Song, tl: Timeline, W):
    C5 = 72
    kd = S.stem("kick")
    sn = S.stem("snare", rev=0.3)
    cl = S.stem("clap", rev=0.3)
    hh = S.stem("hats", pan=0.25)
    oh = S.stem("ohat", pan=-0.25)
    cy = S.stem("cym", rev=0.3)
    toms = S.stem("toms", rev=0.25)
    brk_a, brk_b = W["brk"]
    fills = [b * 8 + 7 for b in range(10)]
    main = [b for b in range(80) if not (brk_a <= b < brk_a + 4)]
    big = rng_bars(W["B"], W["B2"], W["D"])
    S.drums(kd, M.kick("dark"), "X...X...X...X...", [b for b in main if b not in fills and b not in big], is_kick=True)
    S.drums(kd, M.kick("dark"), "X...X..xX...X.x.", [b for b in big if b not in fills], is_kick=True)
    S.drums(kd, M.kick("dark"), "X...X...X.......", fills, is_kick=True)
    S.drums(sn, M.snare("synth"), "....X.......X...", [b for b in main if b not in fills])
    S.drums(cl, M.clap(), "....X.......X...", big + rng_bars(W["C"], W["C2"]))
    S.drums(hh, M.hat(0.035), "xoxxxoxxxoxxxoxx", range(80))
    S.drums(oh, M.hat(0.22), "..x...x...x...x.", big)
    S.drums(toms, M.tom(38), "X..x..X...X..x.x", range(brk_a, brk_a + 4), vel=0.8)
    S.drums(toms, M.tom(45), "......x.x.....x.", range(brk_a, brk_a + 4), vel=0.6)
    S.roll(sn, M.snare("tight"), (brk_b - 2) * 4, 8, 0.25, 0.15, 0.9)
    for f in fills:
        S.roll(toms, M.tom(47), f * 4 + 2, 0.5, 0.125, 0.5, 0.7)
        S.roll(toms, M.tom(42), f * 4 + 2.5, 0.5, 0.125, 0.6, 0.8)
        S.roll(toms, M.tom(37), f * 4 + 3, 1.0, 0.125, 0.7, 1.0)
    for b in range(0, 80, 8):
        cy.add(M.cymbal("crash"), b * 4, 0.9)
    bs = S.stem("bass", duck=0.5)
    riff = [0, 0, 12, 0, 0, 0, 12, 0, 0, 0, 12, 0, 0, 12, 0, 12]
    pat = [(i, 0.85, iv, 1.0 if i % 4 == 0 else 0.72) for i, iv in enumerate(riff)]
    acid = rng_bars(W["D"], W["brk"])
    bs.notes(M.bass, S.bassline(tl, [b for b in range(80) if b not in acid], pat, lo=24), wave="dual", cutoff=300.0,
             env_amt=2200.0, decay=0.09, q=1.8, drive=3.0, sub=0.6, sustain=0.6)
    bs.notes(M.bass, S.bassline(tl, acid, pat, lo=24), cutoff=260.0, env_amt=3500.0, decay=0.1, q=5.0, drive=2.8,
             sub=0.6, sustain=0.5)
    st = S.stem("stab", rev=0.2, dly=0.18, duck=0.4, pan=0.15)
    cellriff = [(0, .5), (None, .25), (0, .25), (7, .5), (None, .25), (5, .5), (None, .25), (3, .75), (None, 1)]
    for sec in ("A", "C", "A2", "C2", "intro", "outro"):
        a, b = W[sec]
        for bar in range(a, b, 2):
            st.notes(M.pluck, motif(cellriff, 60, bar * 4, vel=0.85)[0], wave="saw", cutoff=900.0, env_amt=3500.0,
                     decay=0.1, q=2.0)
    ld = S.stem("lead", rev=0.25, dly=0.25)
    ld.lead(motif(THEME_VARIATION, C5, W["B"][0] * 4)[0], cutoff=1800.0, env_amt=3000.0, drive=2.2, vib_depth=0.15)
    ld.lead(motif(THEME_VARIATION, C5, W["B2"][0] * 4)[0], wave="supersaw", cutoff=2000.0, env_amt=3000.0,
            octave_up=0.45, drive=1.8, vib_depth=0.15)
    ld.lead(motif(BRIDGE_LINE, C5, W["D"][0] * 4)[0] + motif(BRIDGE_LINE, C5 + 12, W["D"][0] * 4 + 16)[0],
            cutoff=900.0, env_amt=3500.0, q=4.0, env_decay=0.15, drive=2.0)
    fx = S.stem("fx", rev=0.45)
    for sec in ("B", "B2", "D"):
        fx.add(M.riser(S.sec(8)), (W[sec][0] - 2) * 4)
    fx.add(M.riser(S.sec(16), tone=0.3), (brk_b - 4) * 4)


# ======================================================================================
# prism_club — F minor, EXACTLY 124 BPM, beat 1 at t=0, 64 bars. Synthwave-house, sidechained.
# ======================================================================================
def prism_club():
    S = Song("prism_club", 124, 64, loop=True, tail=4.0, seed=81)
    PC4 = ["Fm9", "Dbmaj7", [("Ebsus4", 2), ("Eb", 2)], "Cm7"]
    tl, W = tl_sections([("intro", PC4 * 2), ("groove", PC4 * 2), ("build", PC4 * 2), ("hook", PC4 * 2),
                         ("break", PC4 * 2), ("drop", PC4 * 4), ("outro", PC4 * 2)])
    F5 = 77
    brk = rng_bars(W["break"])
    on = [b for b in range(64) if b not in brk]
    kd = S.stem("kick", level=-10)
    cl = S.stem("clap", rev=0.25)
    hh = S.stem("hats", pan=0.25)
    oh = S.stem("ohat", pan=-0.2)
    cy = S.stem("cym", rev=0.3)
    sn = S.stem("snare", rev=0.3)
    S.drums(kd, M.kick("house"), "X...X...X...X...", on, is_kick=True, humanize=0.0)
    S.drums(cl, M.clap(4), "....X.......X...", [b for b in on if b >= 8 and b < 56])
    S.drums(hh, M.hat(0.025), "xox.xox.xox.xoxo", on)
    S.drums(oh, M.hat(0.18), "..X...X...X...X.", on)
    S.drums(hh, M.shaker(2), "x.x.x.x.x.x.x.x.", brk, vel=0.8)
    S.roll(sn, M.snare("tight"), (W["break"][1] - 2) * 4, 8, 0.25, 0.15, 0.6)
    S.roll(sn, M.snare("tight"), (W["break"][1] - 1) * 4 + 2, 2, 0.125, 0.6, 1.0)
    for b in (8, 24, 40, 48):
        cy.add(M.cymbal("crash"), b * 4, 0.9)
    bs = S.stem("bass", duck=0.55)
    off = [(2, 1.6, 0, 0.9), (6, 1.6, 0, 0.85), (10, 1.6, 0, 0.9), (14, 1.6, 0, 0.85)]
    roll = [(2, 1, 0, .9), (3, 1, 12, .6), (6, 1, 0, .85), (7, 1, 12, .6), (10, 1, 0, .9), (11, 1, 12, .6),
            (14, 1, 0, .85), (15, 1, 12, .6)]
    bkw = dict(cutoff=300.0, env_amt=1600.0, decay=0.1, q=1.4, drive=1.6, sub=0.8)
    bs.notes(M.bass, S.bassline(tl, rng_bars(W["groove"], W["build"], W["hook"], W["outro"]), off, lo=29), **bkw)
    bs.notes(M.bass, S.bassline(tl, rng_bars(W["drop"]), roll, lo=29), **bkw)
    st = S.stem("stabs", rev=0.25, dly=0.15, duck=0.6)
    stab_r = [(0.5, .25), (1.5, .25), (2.75, .25), (3.5, .25)]
    st.notes(M.pluck, S.chords(tl, 0, W["hook"][1] * 4, lo=60, hi=79, rhythm=stab_r, vel=0.8), wave="supersaw",
             cutoff=1500.0, env_amt=3500.0, decay=0.12)
    st.notes(M.pluck, S.chords(tl, W["drop"][0] * 4, 256, lo=60, hi=79, rhythm=stab_r, vel=0.8), wave="supersaw",
             cutoff=1500.0, env_amt=3500.0, decay=0.12)
    st.sweep(lambda b: 250 * (40 ** np.clip(b / 64, 0, 1)), q=1.2, b0=0, b1=65)
    st.sweep(lambda b: 9000 * (0.03 ** np.clip((b - 224) / 32, 0, 1)), q=1.2, b0=224, b1=270)
    pad = S.stem("pad", rev=0.45, duck=0.6)
    pad.notes(M.pad, S.chords(tl, W["build"][0] * 4, W["drop"][1] * 4, lo=53, hi=76), cutoff=2600.0, attack=0.4)
    arp = S.stem("arp", dly=0.25, duck=0.5, pan=0.2, rev=0.2)
    arp.notes(M.pluck, S.arp(tl, W["build"][0] * 4, W["drop"][1] * 4, rate=0.25, order=(0, 2, 1, 3, 4, 2, 3, 1),
                             lo=65, hi=86), cutoff=800.0, env_amt=3000.0, decay=0.09, wave="square")
    hook = [(0, .75), (7, .75), (5, .5), (3, 1.5), (None, .5),
            (5, .75), (3, .75), (0, .5), (-2, 1.5), (None, .5),
            (3, .75), (5, .75), (7, .5), (10, 1.5), (None, .5),
            (7, .75), (5, .75), (3, .5), (2, 1.5), (None, .5)]
    ld = S.stem("lead", level=-12, rev=0.25, dly=0.25, duck=0.25)
    kw = dict(wave="saw", cutoff=1600.0, env_amt=3500.0, env_decay=0.2, vib_depth=0.1, glide=0.03)
    for sec, reps in (("hook", 2), ("drop", 4)):
        a = W[sec][0]
        for r in range(reps):
            ld.lead(motif(hook, F5, (a + r * 4) * 4, vel=0.9 if r % 2 == 0 else 0.8)[0],
                    **dict(kw, octave_up=0.4 if sec == "drop" else 0.0))
    bl = S.stem("bells", rev=0.45, dly=0.35, pan=-0.3)
    bl.notes(M.bell, motif(hook, F5, W["break"][0] * 4, stretch=2.0, vel=0.7)[0], decay=1.5)
    fx = S.stem("fx", rev=0.45)
    fx.add(M.riser(S.sec(16)), (W["break"][1] - 4) * 4)
    fx.add(M.riser(S.sec(8)), (W["hook"][0] - 2) * 4)
    fx.add(M.downlifter(S.sec(4)), W["break"][0] * 4)
    return S, M.mixdown(S, rev_secs=1.8, delay_beats=0.75, target_rms=-15.5)


# ======================================================================================
TRACKS = {
    "title": title,
    "prologue_explore": lambda: prologue("explore"),
    "prologue_combat": lambda: prologue("combat"),
    "park": park,
    "radio_song": radio_song,
    "chase": chase,
    "aftermath": aftermath,
    "district_explore": lambda: district("explore"),
    "district_combat": lambda: district("combat"),
    "prism_club": prism_club,
}
LOOPS = {  # slot: (bpm, bars) — loop files must be exactly bars * 4 * 60 / bpm long
    "prologue_explore": (105, 48), "prologue_combat": (105, 48), "park": (108, 40), "radio_song": (120, 32),
    "district_explore": (100, 80), "district_combat": (100, 80), "prism_club": (124, 64),
}


def expected_len(slot: str) -> int | None:
    if slot not in LOOPS:
        return None
    bpm, bars = LOOPS[slot]
    return int(round(bars * 4 * 60 / bpm * D.SR))


_CRC = []


def _ogg_crc(data: bytes) -> int:
    if not _CRC:
        for i in range(256):
            r = i << 24
            for _ in range(8):
                r = ((r << 1) ^ 0x04C11DB7) if r & 0x80000000 else (r << 1)
            _CRC.append(r & 0xFFFFFFFF)
    crc = 0
    for b in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ _CRC[((crc >> 24) ^ b) & 0xFF]
    return crc


def fix_ogg_serial(path: Path, serial: int = 0x52545248) -> None:
    """libsndfile picks a random Ogg stream serial; pin it (and fix the page CRCs) so renders are byte-identical."""
    data = bytearray(path.read_bytes())
    i = 0
    while i + 27 <= len(data) and data[i:i + 4] == b"OggS":
        nseg = data[i + 26]
        size = 27 + nseg + sum(data[i + 27:i + 27 + nseg])
        data[i + 14:i + 18] = serial.to_bytes(4, "little")
        data[i + 22:i + 26] = b"\0\0\0\0"
        data[i + 22:i + 26] = _ogg_crc(bytes(data[i:i + size])).to_bytes(4, "little")
        i += size
    path.write_bytes(bytes(data))


def patch_imports() -> None:
    """Set Godot's loop/BPM import params on the loop tracks (run after `godot --headless --import`)."""
    for slot in TRACKS:
        p = OUT / f"{slot}.ogg.import"
        if not p.exists():
            print(f"  no {p.name} yet (import first)")
            continue
        txt = p.read_text()
        bpm, bars = LOOPS.get(slot, (0, 0))
        vals = {"loop": "true" if slot in LOOPS else "false", "loop_offset": "0", "bpm": str(bpm),
                "beat_count": str(bars * 4), "bar_beats": "4"}
        lines = [f"{ln.split('=')[0]}={vals[ln.split('=')[0]]}" if ln.split("=")[0] in vals else ln
                 for ln in txt.splitlines()]
        p.write_text("\n".join(lines) + "\n")
        print(f"  {p.name}: loop={vals['loop']} bpm={bpm} beats={bars * 4}")


def write_ogg_safe(path: Path, audio: np.ndarray, ceiling_db: float = -1.0) -> None:
    """Vorbis can overshoot the PCM peak by ~0.5 dB: re-encode a little quieter until the decoded peak fits."""
    for _ in range(4):
        D.write_ogg(path, audio, peak_db=None)
        x, _sr = sf.read(str(path), always_2d=True)
        peak = float(np.max(np.abs(x)))
        if peak <= D.db(ceiling_db):
            fix_ogg_serial(path)
            return
        audio = audio * (D.db(ceiling_db - 0.1) / peak)


def check(slots) -> bool:
    ok = True
    for slot in slots:
        p = OUT / f"{slot}.ogg"
        if not p.exists():
            print(f"  MISSING {p}")
            ok = False
            continue
        info = sf.info(str(p))
        x, _ = sf.read(str(p), always_2d=True)
        exp = expected_len(slot)
        peak = 20 * np.log10(np.max(np.abs(x)) + 1e-12)
        good = info.samplerate == D.SR and info.channels == 2 and (exp is None or info.frames == exp) and peak <= -1.0
        ok &= good
        bars = f"{LOOPS[slot][1]} bars @ {LOOPS[slot][0]} BPM = {exp} samples" if exp else "no loop"
        print(f"  {'ok ' if good else 'BAD'} {slot:17} {info.frames:8d} samples ({info.frames / D.SR:6.2f} s), "
              f"{info.channels} ch, {info.samplerate} Hz, peak {peak:5.1f} dBFS   [{bars}]")
    return ok


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-png", action="store_true")
    ap.add_argument("--patch-imports", action="store_true")
    a = ap.parse_args()
    if a.patch_imports:
        patch_imports()
        return
    slots = [s for s in a.only.split(",") if s] or list(TRACKS)
    for s in slots:
        if s not in TRACKS:
            sys.exit(f"unknown slot {s}; choose from {', '.join(TRACKS)}")
    if a.check:
        sys.exit(0 if check(slots) else 1)
    t_all = time.time()
    for slot in slots:
        t0 = time.time()
        print(f"{slot} ...", flush=True)
        S, audio = TRACKS[slot]()
        exp = expected_len(slot)
        assert exp is None or len(audio) == exp, (slot, len(audio), exp)
        write_ogg_safe(OUT / f"{slot}.ogg", audio)
        if not a.no_png:
            M.spectrogram_png(audio, SHOTS / f"{SHOT_DATE}-music-{slot}.png",
                              f"{slot}  ({S.bpm} BPM, {S.bars} bars{', loop' if S.loop else ''})", S.bpm, S.bars)
        print(f"   {len(audio) / D.SR:.2f} s in {time.time() - t0:.1f} s", flush=True)
        del S, audio
        M.clear_caches()
        gc.collect()
    print(f"done in {time.time() - t_all:.1f} s")
    check(slots)


if __name__ == "__main__":
    main()
