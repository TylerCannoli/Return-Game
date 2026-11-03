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

## Systems as built (audio/audio-systems, 2026-11-02)
Everything below works with missing files: a missing sound, bed or track is skipped silently.

- **`Sfx`** (`scripts/autoload/sfx.gd`):
  - At startup it lists `assets/audio/sfx/` with DirAccess. Exported builds list `x.wav.import`/`.remap`, so both are accepted. `name_1..N.wav` are grouped as variants of `name`; when numbered variants exist, a plain `name.wav` is ignored.
  - `play()`/`play_at()` pick a random variant and never repeat the previous one (`pick_index`).
  - Short sounds are preloaded; `amb_*` beds load on first use.
  - `FALLBACKS` maps new names to old placeholders until the real files land: `mag_out`→reload, `headshot`→hit, `dash`→surge_out, `door`→reload, `swing_creak`→hit.
  - Loops:
    - `play_loop(name, bus, volume_db, parent)` and `play_loop_3d(name, parent, volume_db, unit_size, max_distance)` return the player.
    - `stop_loop(player, fade)` fades it out over real time, then frees it.
    - `make_loop_stream()` sets WAV `LOOP_FORWARD` or OGG `loop = true` on a copy.
  - Buses (created at runtime): **World** (pitch per player plus low-pass to 900 Hz), **Player** (crisp), **Music** (low-pass to 1.4 kHz) and **Ambience** (low-pass to 1 kHz). Each low-pass follows `Surge.blend`.
  - `surge_loop` plays on the Player bus while `Surge.is_active()` (the meter or `force()`). It fades in over 0.25 s and out over 0.6 s.
  - Headless runs create players but never start them.
- **`Music`** (`scripts/autoload/music.gd`, real time, Music bus):
  - Tracks are `assets/audio/music/<slot>.ogg` and always loop.
  - `play(slot, fade)` crossfades; replaying the current slot is a no-op. `stop(fade)` fades out.
  - `play_layered(explore, combat)` starts both tracks together, with combat silent.
    - The combat mix is an equal-power crossfade: in over 1.2 s on `GameEvents.encounter_started` (emitted deferred from `WaveSpawner.start()`), out over 3 s starting 2 s after the last `encounter_cleared`.
    - Overlapping encounters are counted, so combat stays up until the last one clears.
    - Calling it again with the same pair (a death restart) keeps the tracks playing and drops back to explore.
  - A missing file fades the old track out and leaves silence. `has_slot()` and `slot_path()` are shared with the diegetic players.
  - `title` is supported (`Music.play("title")`) but unused until there is a menu.
- **`Ambience`** (`scripts/autoload/ambience.gd`, real time, Ambience bus, −8 dB):
  - One looping bed at a time, crossfaded.
  - `set_default(bed)` sets the scene's bed. `push_zone`/`pop_zone` are driven by `AreaZone.ambience`. The active zone with the highest priority wins; `AreaZone` uses −(box volume), so smaller zones nested inside bigger ones win.
  - The special bed `"none"` means silence (used inside the club).
  - Pitch eases to 0.85 with `Surge.blend`.
  - `set_bed(bed, fade)` switches directly.
- **`AreaZone`**: has `ambience` and `show_banner` exports. Zones with `show_banner = false` are ambience-only. A zone pops itself on exit and when it leaves the tree.
- **Scene wiring:**
  - `Main` exports `ambience_bed`, `music_explore`, `music_combat` and `music_single`:
    - prologue: `amb_complex`, `prologue_explore`/`prologue_combat`
    - district: `amb_city`, `district_explore`/`district_combat`
  - Story scripts use `StoryScript.music(slot)`, `stop_music()` and `ambience(bed)`:
    - park: `amb_park`, `park`; both fade out when he gets in the car
    - wake: `amb_wreck`; `aftermath` when he gets up, playing on through the RHETT TURN HER card; the bed fades at the card; the district then crossfades to its own music
  - `ChaseDirector`:
    - At start: music stops and there is no bed.
    - The radio plays `music/radio_song.ogg` if present, else `radio_loop`.
    - At T_FLOOR the radio cuts and `Music.play("chase")` starts.
    - On impact the music hard-cuts.
  - `ClubController` plays `music/prism_club.ogg` if present (124 BPM, beat 1 at t = 0), else `club_loop`.
  - District zones:

    | Area | Bed |
    |---|---|
    | Alley, Plaza | `amb_city` |
    | Market | `amb_market` |
    | Hotel | `amb_hotel` |
    | Rail | `amb_railyard` |
    | Club block | `amb_club_ext` |
    | Docks | `amb_docks` |
    | Club interior (silent zone) | none |
    | Streets between blocks | default (`amb_city`) |

  - Complex silent zones:

    | Room | Bed |
    |---|---|
    | Server hall | `amb_servers` |
    | Office floor, executive corridor, target office | `amb_office` |
- **Footsteps** (`scripts/audio/footsteps.gd`, `class_name Footsteps`):
  - Surface lookup order:
    1. a floor rect: a node in group `floor_surface` with `surface` metadata (generator floor planes, or a `surface_area()` Node3D with `surface_size`), smallest first, only when the feet are within −0.3/+0.35 m of its height
    2. the floor collider's `surface` metadata, or that of an ancestor up to 3 levels up
    3. `concrete`
  - Rects are cached per scene instance.
  - **Player:** a distance accumulator (`Footsteps.Stride`) uses the real distance moved on the floor (`velocity × delta` after `move_and_slide`). Strides are 2.0 m walking, 2.6 m sprinting and 1.6 m crouched. Volumes are −15, −11 and −24 dB on the Player bus.
  - Other player sounds:
    - `land` volume scales with the fall speed at touchdown (silent under 2.5 m/s, 0 dB at 12 m/s)
    - `jump` plays on jump
    - `cloth` plays on a crouch toggle
    - `dash` plays on dash
  - **Grunts:** one positional step per half walk cycle, at −14..−10 dB.
- **One-shots:**
  - **Pistol:**
    - Reload cues follow the reload pose: `mag_out` at progress 0.12, `mag_in` at 0.7 (the slap) and `slide` at 0.85 on empty reloads only.
    - `headshot` plays on every head hit; `hit` plays on body hits that don't kill.
  - **EnemyBullet:** tracks its closest distance to the active camera and plays `whiz` once when that distance was under 1.2 m and has started growing again.
  - **Casing:** `casing` on its first contact (contact monitor).
  - **Door:** `door`.
  - **Swing:** `swing_creak` on a push, plus a quiet creak at the top of each arc (only once the real file exists).
- **`LoopEmitter`** (`scripts/audio/loop_emitter.gd`): a positional World-bus loop placed by the generators with `neon_gen.loop_emitter()`. Its pitch follows Surge, like `play_at`. With `motion_gain`, its volume follows its own speed, so the train rumbles only while it moves.
  - `buzz_neon` at the alley landmark sign, the PRISM sign and the hotel logo.
  - `train_rumble` under the Rail Yard train.
  - `water_lap` at 4 points along the quay and at the park pond.
- **Generator surfaces:**
  - `neon_gen` has `box(surface=)`, `collider(surface=)`, `floor_plane(surface=)`, `surface_area()` and `surface_last()` (for props).
  - Park: the ground is grass, the paths and car park concrete, the slide metal and the sandbox wood.
  - Complex: lobby, security, server and office floors are tile; the executive corridor and target office are wood (carpet); the lobby mezzanines, ramps and landings are metal.
  - District:
    - hotel: the lobby, its mezzanine and its stairs are tile
    - club: the stage, VIP deck and stairs are metal; the area behind the bar is wood
    - rail yard: the track deck and the containers are metal
    - docks: the containers are metal
- **Tests:** `tests/test_audio_systems.gd` covers variant grouping and no immediate repeats, surface lookup, cadence and landing, the whiz rule, the music combat crossfade, missing music files, ambience zones and priority, and AreaZone push/pop.
