# 18 — Sound design (supersedes 07-placeholder-audio)

**Goal:** every sound in the game, including the music, is made in code: original, reproducible, and in a synthwave/neon style. Plan: `~/.claude/plans/lets-move-on-to-linked-starlight.md` (approved 2026-11-02).

## Tooling
- `audio-python` (wrapper → `~/.local/opt/audio-venv`, with numpy + scipy + soundfile) runs the generators.
- `tools/audio_dsp.py` is the shared DSP library:
  - oscillators (band-limited saw/square, sine, triangle, FM, noise colours) with pitch arrays for glides
  - envelopes (ADSR, exponential)
  - filters (Butterworth LP/HP/BP, time-varying LP for filter sweeps)
  - effects: convolution reverb (synthetic impulse responses), feedback delay, soft-clip drive, sidechain duck
  - limiter and normalisation
  - seamless loop crossfade
  - writers: WAV (mono/stereo, 16-bit) and OGG
- `tools/gen_sfx.py` → `assets/audio/sfx/*.wav` (SFX, foley, ambience beds). Mono for 3D sources; ambience beds can be stereo. Numbered variants `name_1.wav … name_N.wav`; `Sfx.play(name)` picks one at random.
- `tools/gen_music.py` → `assets/audio/music/<slot>.ogg` (44.1 kHz stereo). Loopable tracks are an exact number of bars.
- `tools/analyze_audio.py`: per-file peak/RMS/centroid/loop-seam table.

## Music slots
`title`, `prologue_explore`, `prologue_combat`, `park`, `radio_song`, `chase`, `aftermath`, `district_explore`, `district_combat`, `prism_club`. Explore/combat pairs share key and BPM and crossfade. Recurring motifs: the main theme (title / aftermath / district) and the "her" motif (park / radio / aftermath, broken).

## Buses
Master ← Music, Ambience, World, Player. World, Ambience and Music low-pass with `Surge.blend`; world sounds also pitch down. Player sounds stay crisp.

## Runtime systems
- `Music` autoload: slots, crossfade, explore/combat layering on `GameEvents.encounter_started` / `encounter_cleared`, Surge muffle.
- `Ambience` autoload: crossfading beds by zone (`AreaZone.ambience`, per-scene default).
- Footsteps by surface (`surface` metadata on floors/colliders: concrete, metal, tile, grass, wood).
- New one-shots: bullet near-miss, casing tink, reload parts, dash, Surge heartbeat loop, door servo, landing, headshot ping.

## Verification
The analysis table is in range (no clipping, sane loudness), gdUnit tests cover the selection/crossfade logic, scenes validate CLEAN, encounter runs pass, and then the user does a listening pass.
