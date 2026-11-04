# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is
**Rhett Turn Her**: a first-person cyberpunk shooter in **Godot 4.7.2** (GDScript, Forward+, Jolt physics; minimum engine 4.5). Rhett is a retired assassin with cyberware. His signature ability is **Surge**: hold the right mouse button to slow the world to ~0.1× while he moves at ~0.9× real speed (the dash keeps full speed). It runs on a ~4 s meter that kills refill. The villain is Garett Silva, and the daughter is Rena (DECISIONS #24). The project folder and `config/name` are still "first-go"/"First Go".

The route (DECISIONS #34): prologue → park → chase → wake → Alley → Night Market → Plaza → Zenith Hotel + penthouse → sky bridge + PRISM club + roof jump into Garett's helicopter. The Rail Yard and Docks (finale) are not placed yet.

Locked decisions (story, style, controls) are in `DECISIONS.md`, and changing one needs the user's sign-off plus a dated entry. The schedule is in `docs/specs/00-roadmap.md` (due 2026-12-04). Every system has a spec in `docs/specs/NN-*.md`. **Write or update the spec before implementing a new system.** `docs/devlog.md` is a running log for the documentary.

## Commands
All commands run from the project root inside WSL. `godot` is the Linux build at `~/.local/bin/godot`; `blender` is a wrapper at `~/.local/bin/blender` (5.2.3).

```bash
godot --headless --path . --import            # after new/changed assets or GLBs
timeout 120 godot --headless --path . --quit-after 120 2>&1 | grep -E "ERROR|WARNING" || echo CLEAN
timeout 150 godot --headless --path . res://scenes/district_main.tscn --quit-after 150 2>&1 | grep -E "ERROR|WARNING" || echo CLEAN

# All tests (gdUnit4 6.2.3). Look for "Overall Summary: N test cases | 0 errors | 0 failures".
timeout 250 godot --headless --path . -s -d --remote-debug tcp://127.0.0.1:0 \
  res://addons/gdUnit4/bin/GdUnitCmdTool.gd -a res://tests --ignoreHeadlessMode -c ; rm -rf reports
# One suite: replace res://tests with res://tests/test_surge_meter.gd
```
- Godot exits 0 even on script errors, so **always grep the output**. `--remote-debug tcp://127.0.0.1:0` stops it from dropping into an interactive debugger prompt; the "unable to connect" errors it prints are expected.
- After adding a script with a new `class_name`, run the `--import` command before anything that references it, or the run fails with `Could not find type "X"`.
- Headless checks that need autoloads (`GameEvents`, `Surge`…) can't use `-s` scripts, because autoload names don't compile there. Write a throwaway `_check.gd` (extends Node) plus `_check.tscn`, run `godot --headless --path . res://_check.tscn`, then delete both. Prior checks of this kind: teleport the player into each `Encounters/*/Trigger` and kill enemies via `HeadHitbox.hit(5000, …)`; set `StoryScript.autoplay = true` to run story scenes unattended.
- **Seeing it** (headless can't render): use the Windows build, which has the RTX 2070. It briefly opens a window on the user's desktop.
  ```bash
  EXE="/mnt/c/Users/FreeGeek/Downloads/Godot_v4.7.2-stable_win64.exe/Godot_v4.7.2-stable_win64_console.exe"
  "$EXE" --path 'C:\Users\FreeGeek\Documents\first-go' --resolution 1600x900 -s res://tools/capture_screenshot.gd -- \
    'C:\Users\FreeGeek\AppData\Local\Temp\cap.png' 90 clean scene=res://scenes/district_main.tscn "at=x,y,z,yaw,pitch"
  "$EXE" --path 'C:\Users\FreeGeek\Documents\first-go' --resolution 1920x1080 -s res://tools/benchmark.gd -- 0 scene=... at=x,y,z,yaw
  ```
  To launch the game for the user to play (no console window), run the non-console exe in the background: `nohup "${EXE%_console.exe}.exe" --path 'C:\Users\FreeGeek\Documents\first-go' res://scenes/levels/hotel.tscn >/dev/null 2>&1 &` (any scene can be the start; `Progression` state such as bought weapons does not carry over).
  Capture options: `surge`, `fire`, `kill`, `clean` (also hides the Story overlay), `execute` (with `at=` next to an enemy: 4 frames of a claw execution), and repeatable `at=` (writes `_1.png`, `_2.png`, …). Story scenes without a Player: `chase_t=T` seeks the scene's `Director` to world time T (use few frames), repeatable `cam=x,y,z,tx,ty,tz` renders from a free camera (`_cam1.png`, …), and `follow=Node` makes `cam=` numbers local to that node (e.g. `follow=Car`). Read the PNG back via `/mnt/c/...`. Benchmark options: `nobatch`, `nokit`, `chase_t=T` (holds the chase at T). The performance bar is **≥200 fps at 1080p**, except the chase, which only has to stay above **75 fps** (DECISIONS #33). The user may have the Godot editor open, and parallel agents' captures share the GPU, so take best-of-several runs and compare against a reference view (e.g. the market's busiest view, ~212 fps) before cutting content. Never kill other Godot processes. If the user wants to play something else on the PC, stop all Windows-build runs until they say to resume.
- **Generated scenes: edit the generator, never the `.tscn`.** Run with `PYTHONDONTWRITEBYTECODE=1 python3 tools/gen_<name>.py`:
  - `gen_district.py` → `scenes/district/district.tscn`
  - `gen_complex.py` → `scenes/missions/complex.tscn`
  - `gen_park.py` → `scenes/story/park_level.tscn`
  - `gen_chase.py` → `scenes/story/chase_level.tscn`
  - `gen_test_room.py` → `scenes/world/test_room.tscn`
  - `gen_alley.py`, `gen_market.py`, `gen_plaza.py`, `gen_hotel.py`, `gen_club.py` → `scenes/levels/<name>_level.tscn`. Each `scenes/levels/<name>.tscn` (hand-written) wraps its level with `Main` (or a subclass), the player, the HUD and the area's story script (`scripts/<area>/`). Each area has a spec: 21 Alley, 22 market, 23 the Zenith arc (23a plaza, 23b hotel, 23c club).
- **All audio, music included, is generated in code** (user's decision, spec 18), except the prologue's `terminal_breach.ogg` (user-supplied, DECISIONS #29):
  - Run the generators with `audio-python` (a wrapper for `~/.local/opt/audio-venv`, which has numpy, scipy and soundfile; the system python has no pip): `audio-python tools/gen_sfx.py [--only a,b]` → `assets/audio/sfx/*.wav`, and `audio-python tools/gen_music.py [--only slot]` → `assets/audio/music/<slot>.ogg`.
  - Shared DSP is in `tools/audio_dsp.py`.
  - Nobody can listen headless, so check with `audio-python tools/analyze_audio.py [dir]` (peak/RMS/brightness/loop-seam table; flags CLIP, QUIET, SEAM?), then ask the user to listen.
  - Numbered variants `name_1..N.wav` are picked at random by `Sfx.play(name)` (Sfx auto-discovers every WAV).
  - Footstep surfaces come from `surface=` metadata set by the generators (`neon_gen` `box`/`collider`/`floor_plane`/`surface_area`).
  - `audio-python tools/gen_music.py --check` verifies loop lengths; `--patch-imports` sets the loop flags.
- **Models are scripted Blender**: `blender -b --factory-startup --python tools/blender/build_<x>.py -- <out>`, then `godot --headless --path . --import`.
  - `build_rig.py -- assets/models/characters/rig_clean.glb`: **the character body in use**. The angular clean body as 19 rigid parts plus a 22-bone armature with Mixamo names (`mixamorig:Hips` … `ToeBase`), each part 100 % on one bone. It reuses `build_angular_character.py`.
  - `build_angular_character.py --jitter 0` → `angular_clean.glb` (the unrigged original)
  - `build_weapons.py` (rifle, shotgun, blade; imports `build_pistol.py`), `build_gear.py` (armour, hats, accessories, Rhett's `Duster`/`TallCollar`), `build_kit.py`, `build_vehicles.py`, `build_pistol.py`
  - `build_props.py` (~134 props plus `manifest.json`, in categories at the bottom of the file, one per area: `alley`, `shanty`, `complex2`, `hotel2`, `plaza`, `club2`…). Build a subset with `-- assets/models/props name1 name2`; the subset mode keeps the other manifest entries. `tests/test_neon_prop.gd` checks every prop is base-centred unless listed in its `HANGING`/`WALL`/`OVERHANG` lists. When two branches both add categories, git conflicts on the `PROPS` table and `manifest.json`: keep both categories and rebuild the manifest by merging both sides' entries in `PROPS` order. Strip only whole conflict-marker lines (a comment line of `=` signs sits right above `PROPS`).
  - `build_smooth_character.py` and `build_character.py` are kept alternatives.
  - Convention: Blender is Z-up facing +Y (Godot −Z); character parts have their origins on the `NeonMannequin` joints (rig parts sit at the world origin, skinned); `Glow_*` objects render as solid light.

## Architecture

### Game flow
The main scene is `scenes/missions/prologue.tscn`. The game runs as a chain of scenes:
1. **Prologue** (the complex mission, spec 09): starts in the lobby (talk to the clerk, the alarm cutscene synced to the beat drop of Terminal Breach), one enemy group per area, the elevator, the target. Enter on its end card continues via `Main.next_scene`.
2. `story/park.tscn`
3. `story/chase.tscn`
4. `story/wake.tscn`
5. `levels/alley.tscn`: the Alley, the first finished area (spec 21): no gun, claw tutorial, pistol pickup, the traffic street, the underpass. Its tunnel exit loads the market.
6. `levels/market.tscn`: the Night Market (spec 22): square with crowds, shops (`Progression` autoload: cred, upgrades), the bar, the Neon Mile kick-off; ends at the Plaza gate.
7. `levels/plaza.tscn` (spec 23a): the Silva checkpoint, Dez, "Where's my daughter?", the fight to the hotel doors.
8. `levels/hotel.tscn` (spec 23b): the Zenith's lobby, floor 12, the Aurora gala, the security floor, lifts, then Garett's empty penthouse with Rena's bow (held via `Arsenal.hold_item`).
9. `levels/club.tscn` (spec 23c): the sky bridge, PRISM (dance floor on the beat, crowds), the roof, and the assisted leap into the helicopter (`scripts/club/jump_assist.gd`).
10. `district_main.tscn` (placeholder after the helicopter)

`scenes/test_room_main.tscn` is the original test alley; it's useful for isolated captures and tests.

`scripts/main.gd` handles death → restart, the end card → next scene, and the fade-in on arrival. Missions are a `MissionDirector` with ordered `MissionStep` children, each of which completes on an encounter, a target, a waypoint or a `condition` node with `is_done()` (e.g. the prologue's `Elevator` ride) and can open a `Door`. `MissionDirector.checkpoint` is static, so a death reloads the scene and resumes at the current step. Story scenes subclass `StoryScript`, which provides awaitable helpers: `say()`, `interact()`, `reach()`, `fade_in()`/`fade_out()` and `go_to()`.

### Autoloads
| Autoload | Role |
|---|---|
| `GameEvents` | The signal bus for hits, kills, armour hits, health, ammo, waves, encounters, objectives and `mission_complete`. Prefer it to cross-references. |
| `Surge` | Holds the meter, eases `Engine.time_scale`, exposes `blend` (0..1) and `player_time_scale()`, and provides `force(seconds)` for scripted slow motion. |
| `WorldClock` | Publishes the `world_time` global shader uniform. |
| `Sfx` | `play()` plays on the Player bus, which stays crisp. `play_at()` plays on the World bus, which pitches down and low-passes with `Surge.blend`. Playback is skipped in headless runs. |
| `Music` | Music slots (`assets/audio/music/<slot>.ogg`): `play()`, `stop()`, and `play_layered(explore, combat)`, which crossfades the combat layer on `GameEvents.encounter_started`/`encounter_cleared`. `Main` exports `music_explore`/`music_combat`/`music_single`; story scripts use `StoryScript.music()`. `play_song(slot, from, fade, jump_from, jump_to)` + `song_position()` (real playback position incl. mix time and output latency) for beat-synced story beats (the prologue's drop). |
| `Ambience` | Crossfading looped beds (`amb_*`): a scene default (`Main.ambience_bed`, `StoryScript.ambience()`) plus `AreaZone.ambience` zones (the smallest zone wins; `"none"` = silence). |
| `Progression` | Run state carried across scenes (spec 22): cred, upgrades (max health, Surge capacity, reload speed, claw damage), owned weapons, collectibles and story flags. It re-applies itself to the player after every scene change. |
| `Story` | A CanvasLayer for subtitles, prompts, fades, title cards, the colour grade and crash cracks. Real time; persists across scenes. |

### The three clocks
Getting this wrong is the main source of Surge bugs.
- **World time:** the default `delta`, scaled by `Engine.time_scale`. Enemies, bullets, VFX, shards, debris and doors use it, so Surge slows them automatically. Shaders must use `world_time` (or the club's `beat` global), never `TIME`.
- **Player time:** `delta * Surge.player_time_scale()`. The player controller (which keeps its own velocity in player time and converts around `move_and_slide`) and the weapon timing use it. The dash uses `Surge.dash_time_scale()` so it keeps full speed in Surge.
- **Real time:** `Time.get_ticks_usec()` or timers with `ignore_time_scale`. The HUD, the `Story` overlay, end-card delays and the Surge easing use it.

### Rendering: the neon look is built in code from meshes
- `EdgeLineBuilder` turns a mesh's feature edges (or every edge when the threshold is ≤ 0) into thin prism geometry. Lines are real geometry, so they bloom and reflect in SSR floors. `NeonParts.create()` / `create_from()` build dark faces plus glowing lines; colour is the `line_color` **instance shader parameter**.
- **Locked styles:**
  - **World, props, vehicles and viewmodel:** "Blueprint" (near-black faces, edges at 30°).
  - **Characters:** "angular clean" (`NeonMannequin.DEFAULT_MODEL`), with polygon edges, a dim fill (`neon_body_fill`) and an inverted-hull outline (`neon_outline`) built from averaged normals.
- Shader variants share code via `.gdshaderinc` + `#define`:
  - `*_viewmodel` squashes depth so the gun never clips.
  - `*_baked` reads vertex/instance colour for batching.
  - **Never write `POSITION` in a shared shader**: it disables the transform for every user of that shader.
- `StaticBatcher`, placed in each level, runs at startup:
  - It merges `NeonBox` visuals into per-25 m-cell meshes.
  - It puts `KitBuilding` facade pieces and every `NeonProp` into per-(cell, piece/prop) MultiMeshes with per-instance colour and visibility ranges.
  - It hides the originals and keeps their collision.
  - **Anything that moves (or whose parent moves) must be in group `dynamic`**, or it gets frozen into a batch.
- Shader gotchas: an `unshaded` spatial shader ignores `EMISSION` (write the colour to `ALBEDO`); a `Sky` resource whose shader animates re-renders its radiance every frame (~1 ms), so animated skies go on a camera-following dome (`CitySkyDome`).
- **Readability grade (test on `feat/readability`, Alley only; `docs/rendering.md` section 4):** the `ReadabilityGrade` node sets global shader uniforms whose project defaults leave every other scene unchanged: `neon_tiers` (brightness of architecture / prop lines / glow parts / panel lines), `neon_fade` (distance fade), `neon_vm` (viewmodel), `neon_wall` (lamp-lit wall surface, `wall_grime.gdshaderinc`) and `rain_ripples` (set by `RainFx`). The StaticBatcher carries the tier in the alpha of its line colours (`TIER_ARCH/PROP/GLOW`); unbatched (`dynamic`) lines, characters and VFX are not tiered. It also adds `CitySkyDome`, `RainFx` and the generator's `LivedIn` group. User args for comparisons: `nograde` (old look), `nowalls`, `nosky`, `norain`, `nolived`.
- Godot packed arrays are value types: `(dict["k"] as PackedVector3Array).append(x)` changes a copy.

### Level building (Python → `.tscn`)
`tools/neon_gen.py` is the shared scene writer and helper library: `box()`, `ring()` (building rows), `shell()` (interior rooms made from wall slabs, because box faces are invisible from inside), `kit()`, `floor_plane()`, `collider()` (invisible ramps under visual stairs) and `encounter(…, tiers=, heavy_from=, max_heavy=)`. Props come from `tools/neon_props.py` (`prop(…, scale=)`, `tree()`). Also `shell(..., y0=)` for upper floors, multi-wall `glass_side` (e.g. `"nwe"`), `encounter(..., extra=)`, and `floor_plane(..., paving=)` (None = glowing grid; 1 = line-free wet asphalt, DECISIONS #27). **Floor scheme and lighting rules: `docs/rendering.md`** (asphalt outdoors, `sidewalk()` grid with kerbs, `interior_floor()`/`variant=` grid variants indoors, one key light per space, `SsrZone`). Generators use seeded RNGs, so output is deterministic. Levels bake a `NavRegion` at runtime from static colliders in group `navigation_source`.

### Characters: skeleton and animation (spec 20 task 2)
- **Building:** `NeonMannequin.build(parent, color)` builds a `Skeleton3D` (bones `mixamorig_*`, identity rest rotations) and **one skinned mesh** for the body (faces, edge lines and outline in one draw call, gear shader with `fill = 1`). It returns the pivots dictionary:
  - the old keys ("Visual", "Pelvis", "Chest", "Head", "ShoulderL/R", "HipL/R", "KneeL/R") at the old joints;
  - new keys: "Spine", "Neck", "ClavicleL/R", "ElbowL/R", "HandL/R", "FootL/R", "ToeL/R";
  - "Rig" (`NeonRig`), "Skeleton", "Body", "Player".
  Gear, weapons and props parent to pivots (weapons to "HandR": `Grunt.make_weapon`).
- **Manual vs animated:** until a clip plays, a rig is in manual mode: code may rotate the nested pivots (the old API) and the rig copies them onto the bones. The first clip switches it to animated: pivots go flat under the Visual and follow their bones.
- **Clips (`RigClips`):** authored in code as one shared `AnimationLibrary`. Locomotion is generated with leg IK and played at speed / `RigClips.SPEED`, so feet don't slide; hands are placed with arm IK. `RigClips.retarget(anim, skeleton)` converts Mixamo clips (bones `mixamorig_*`, any rest pose).
- **`NeonRig` API:**
  - `locomote(local_velocity, base)`, `set_base`, `play_action(clip, blend, speed, fit_seconds)`, `stop_action`
  - `set_upper(clip, weight)`, `set_aim(pitch, weight)`, `set_twist(yaw)`
  - `fire()`, `hit(from_front)`, `root_offset`, `step_phase` (footsteps), `body_scale`, `freeze()`
  - `NeonMannequin.pose_sit(pivots, pelvis_y, clip)` / `pose_stand`
- **World time:** everything runs in `_process(delta)`, so Surge slows it. Off-screen and far (>28 m) rigs update less often.
- **Checking:** `scenes/dev/anim_gallery.tscn` (capture with `scene=`; options `only=a,b`, `turn=deg`, `close`, `live` = real grunts fighting a dummy target, `live people` = Rena seated plus NPCs).

### Combat
- **Collision layers:** 1 world, 2 player, 3 enemies, 4 hitboxes, 5 debris.
- **Moveset:** walk, sprint, crouch, jump plus double jump (`Player.air_jumps`), and the dash. Progression (spec in `docs/story-plan.html`) will gate abilities later.
- **Weapons:** an `Arsenal` node under the player camera holds `Weapon` subclasses (pistol, rifle, shotgun), the blade melee and grenades. `Player.loadout` / `Player.grenades` set what's available per scene. Stats are in spec 19. Grenade explosions cycle red → magenta → green → blue → orange.
- **Hits:** weapon hitscan hits `Hitbox` areas, which forward to an ancestor's `take_hit(damage, point, dir, is_head) -> bool`. `ArmorPiece` extends `Hitbox`: armour absorbs shots, then breaks off as `ArmorDebris`. The player takes `take_damage(amount, from_position)`.
- **Executions (X, spec 21):** `Arsenal.try_execute()` on an unarmoured enemy in reach: snap, the claw goes through, `Grunt.impale()` then `finish_execution()` → `Shatter.spawn_slow()` (facets crack outward from the wound while the victim's line model fades); +30 health and a full Surge refill. The HUD shows `X  EXECUTE` via `GameEvents.action_hint`. `Player.look_locked`/`invulnerable` are held during it (damage ≥ 500, e.g. cars, still kills).
- **Alley systems (spec 21):** `Grunt.weapon_kind` (gun/pipe/knife melee thugs), `Grunt.unaware` + `idle_pose` (wakes on sight, touch, damage or `GameEvents.noise_made` from gunfire), `Grunt.drops` (spawns a `WeaponPickup`; `Arsenal.give()` adds weapons mid-level from the disabled spare nodes). `Squad` = hand-placed grunts with the encounter interface; `HasWeapon` = a MissionStep condition. `TrafficLane` = pooled cars in world time that kill (kill boxes). `FireFx` (fire/steam particles), `Flicker` (blinking tubes/lights; children `dynamic`). `Main.surge_seconds` caps the meter per scene (2 s in the Alley). Tutorial cards: `GameEvents.tutorial_shown`. `WaveSpawner.melee_chance`, `stagger`, `route_forward`/`min_ahead` (spawn points ahead only). `SpawnDoor` = inaccessible door spawn point (enemies walk out via `Grunt.enter_from_door`). Grunts avoid traffic (`TrafficLane.on_road`/`escape_from`) except mid-aim.
- **Prologue systems (spec 09):** `PrologueStory` (the `Story` node: lobby dialogue, alarm cutscene on `Music.song_position()`, Rhett's stand-in body for third-person shots), `Clerk`, `LobbyGuard` (a held Grunt subclass: walks to a post and aims without firing until `release()`), `CityTraffic` (shader-moved car streaks + lamps), `BackdropCull` (hides the city / rack / pod subtrees, each with its own StaticBatcher, where they can't be seen). `PrologueMain` leaves the music to the story.
- **Market systems (spec 22), reused by the later areas:**
  - `Crowd`/`CrowdPerson`: civilians on a lane graph (no physics, no hitboxes; bullets pass through), animated at a rate set by distance; `panic(from)` sends them to the far exits.
  - Neutral grunts (`Grunt.neutral`, `patrol`, `bystander`, `provoke()`): in group `neutrals`, not `enemies`, until they turn.
  - `Commotion` (an area with bounds): gunfire, a kill or a story `kick_off()` makes crowds panic, Squads start and door encounters begin.
  - `Interactable` (only the nearest one shows its prompt) → `ShopCounter` + `ShopUI` (pauses the world; purchases go through `ShopCatalog.buy`), `Collectible`.
  - `FlagCondition`/`AllDone` mission steps; cred drops on kills.
- **`Arsenal.hold_item(item, basis)` / `release_item()`:** a story item in the left fist (the claw arm with the blade hidden) while the gun lowers.
- **Enemies:** `Grunt.variant` is grunt, armored or heavy. `WaveSpawner` can play radio chatter (`scripts/world/chatter.gd`) and let plain grunts flee (`can_flee`); fleeing grunts don't block the clear. Its outfit comes from `Outfit` (slot rules allow only one hat). `WaveSpawner` starts from a child `Trigger` and picks variants by weight. Death shatters the visual into its facets (`Shatter`, one MultiMesh, world time).

## Conventions
- Static typing everywhere. Files are `snake_case`; classes use `class_name PascalCase`. One script per scene, sharing its base name. Signals are past tense. Private members are `_prefixed`. Use `%UniqueName` for in-scene lookups.
- `.import` and `.uid` files are tracked. `.godot/`, `reports/` and `__pycache__/` are not.
- When the Godot editor reports files changed on disk, the user must click **Reload**, or the editor overwrites `project.godot` and scene edits.
- An untracked `scenes/main.tscn` (the first test scene, re-saved by the editor) is unused; it was left alone pending the user.
- **Next (user, 2026-11-03):** switch the whole game's characters to the "dark solid + selected glowing accents" style (`scenes/dev/style_dark.tscn`), rigged per bone with real hands, all clips verified, the viewmodel matching. Enemies get bright faction accents and a glowing visor/V; civilians stay dim; neutrals light up when they turn. The user still has to pick Rhett's final look. This replaces DECISIONS #22, so it needs a dated entry when it starts.
- **Style previews (dev only, not in the game):** `scenes/dev/rhett_preview.tscn` (current Rhett), `black_fill_preview.tscn`, `style_dark.tscn`, `thread_figure.tscn` (glowing-thread figures, a candidate for special characters), `rhett_vm_style.tscn` (Rhett in the viewmodel arms' design language, `tools/blender/build_rhett_vm_style.py`).
- **Visual sprint:** `docs/specs/20-visual-sprint.md` (draft): task 2, rigged + animated characters, is built; next are the detailed models. `tools/blender/build_suit_character.py` and its `suit*.glb` are previewed in `scenes/dev/suit_compare.tscn` and are not yet used by `NeonMannequin`. Style test "dark solid + selected glow" (user reference, 2026-11-03; preview only): `tools/blender/build_style_dark.py -- assets/models/characters` → `style_dark_{rhett,silva,suit}.glb` (meshes `Body`/`Glow`/`GlowHot`, posed, unrigged), shaders `style_dark_body`/`style_dark_glow`, shown in `scenes/dev/style_dark.tscn` beside the current grunt (options `only=rhett`, `turn=deg`, `fps`). Story/boss/route plan: `docs/story-plan.html` (decisions in `DECISIONS.md` #24–28).
- **Parallel work:** larger jobs run as agents in git worktrees at `../first-go-wt/<name>` on `feat/*` branches, each owning disjoint files, then merged into `main`. Run `godot --headless --path . --import` once in a fresh worktree (no `.godot` cache). Use unique names for scratch files (shared `/tmp`, `_check.tscn` names) and never `pkill` by a generic pattern: it can hit other agents' runs. A merge can fail on an untracked generated `.uid` file that the branch also adds: delete the untracked copy and merge again.
