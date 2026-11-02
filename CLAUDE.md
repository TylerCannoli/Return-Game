# First Go — project guide

## Project
A first-person cyberpunk game built in **Godot 4.7** (GDScript, Forward+ renderer, Jolt physics; minimum engine 4.5).

- **Look — "neon blueprint":** dark matte geometry with glowing emissive edge lines, reflective floors, fog and bloom. References in `docs/reference/`:
  - `art-target.png` — **primary target** (combat alley, first-person with pistol). If the references disagree, this one wins.
  - `art-target-market.png` — open market street (district exteriors, stalls, NPC density).
  - `art-target-interior.png` — hotel lobby (interiors, signage, glass, furniture).

  What they share:
  - Black void sky, no skybox. Faces are near-black; **only the edges glow**, as thin lines with bloom.
  - **Each area has its own palette.** Within a scene, colour shifts across space: one side of the frame in one hue, blending through to another (e.g. magenta → violet → cyan in the alley). Each prop is mostly one colour; the blend happens per building or block, not as a rainbow inside a single object.
  - **Different areas of the district use different colours.** Magenta/violet/cyan is the first set, not the only one. Any neon hue is allowed (red, orange, amber, green, etc.), as long as each area has a clear identity of its own and the player can tell where they are from the colour alone. Area palettes get defined in the district spec (W3).
  - A glossy black floor with a glowing tile grid and long, streaky wet-look reflections (SSR plus a roughness that smears the reflections vertically).
  - Small solid emissive accents (pendant lights, lanterns, signs, logos) are the brightest things on screen.
  - Distance haze fades far geometry into dark violet/blue.
  - Readable signage is itself neon line-art (katakana sign, "ZENITH HOTEL" logo). Glass shows the city through it.
- **Player view:** a first-person viewmodel gun drawn as **white/lavender edge lines** over dark faces; a white starburst muzzle flash; ejected shell casings glow white.
- **Enemies:** glowing low-poly humanoid silhouettes that shatter into shards on death. **They don't have to be red.** Their colour can vary (by enemy type, faction or area). Red, as in `art-target.png`, is just one option. Whatever the colour, the body is lit all the way through and the edges are brighter, while world geometry has dark faces and glowing edges only, so enemies stay readable against any area palette.
- **Combat VFX:** bright tracer streaks; shard bursts in the enemy's colour on impact and death.
- **Signature mechanic: Surge.** A Dead Eye-style time-dilation ability on a meter. Pure time dilation, with no target marking. Hold to slow the world to ~0.1x while the player moves at **1.25× normal speed** (real time). It drains over ~4 s, and kills refill it. Prototype built 2026-11-02 (hold the right mouse button; K is a debug refill). The moveset includes a dash on F.
- **Structure:** one open district (~150×150 m), story missions, real-time gunplay.

Locked decisions live in `DECISIONS.md`. The schedule is in `docs/specs/00-roadmap.md`.

## Folder conventions
| Path | Contents |
|---|---|
| `scenes/` | `.tscn` scenes. `scenes/missions/prologue.tscn` is the main scene (the story starts there); `scenes/district_main.tscn` is the open district; `scenes/test_room_main.tscn` is the old test alley. Use subfolders per domain (`scenes/player/`, `scenes/enemies/`, `scenes/district/`, `scenes/ui/`). |
| `scripts/` | `.gd` scripts, mirroring the `scenes/` subfolders. Autoloads go in `scripts/autoload/`. |
| `shaders/` | `.gdshader` and `.gdshaderinc` files. |
| `assets/models`, `assets/audio`, `assets/fonts` | Imported source assets. Keep the `.import` files that sit next to them. |
| `docs/` | Design docs. `docs/reference/` holds art references; `docs/specs/` holds system specs. |
| `tests/` | gdUnit4 test suites (`test_<thing>.gd`). |
| `addons/` | Third-party plugins (gdUnit4, etc.). Do not edit vendored code. |
| `assets/materials/` | Shared `.tres` materials (`neon_line`, `neon_face`). |
| `tools/` | Dev tools, not shipped: `gen_test_room.py` (test room layout), `gen_sfx.py` (placeholder sounds), `capture_screenshot.gd` (GPU screenshot), `benchmark.gd` (FPS/draw-call stress test). |
| `docs/screenshots/` | Progress captures (for the documentary). |

## GDScript style
- **Static typing everywhere:** `var speed: float = 5.0`, `func fire(dir: Vector3) -> void:`. Use `:=` only when the type is obvious from the right-hand side.
- **Files** are `snake_case` (`player_controller.gd`, `surge_meter.tscn`). **Classes** are `PascalCase` via `class_name PlayerController`.
- **One scene per script:** each script drives one scene (or is a pure `Resource`/`RefCounted` helper). The script and scene share a base name: `player.tscn` ↔ `player.gd`.
- Constants are `UPPER_SNAKE`. Signals are past-tense `snake_case` (`surge_started`, `enemy_killed`). Private members get a `_leading_underscore`.
- Prefer `@export` and signals over hard-coded node paths. Use `%UniqueName` for in-scene lookups.
- Anything that should ignore Surge (player movement, UI) must be written so it does not scale with `Engine.time_scale`. Document how in the Surge spec before building it.

## Validating headlessly
The Linux build is at `~/.local/bin/godot` (4.7.2). Run from the project root:
```bash
godot --headless --path . --import           # (re)import assets, build .godot/ cache
godot --headless --path . --quit 2>&1 | tee /tmp/godot.log   # load the project + main scene, exit
grep -E "ERROR|SCRIPT ERROR|Parse Error" /tmp/godot.log && echo FAIL || echo OK
```
Godot often exits 0 even when there are script errors, so **always grep the output** rather than trusting the exit code. Run this before every commit.

### Looking at it without the editor
Headless runs can't render. To get a real screenshot, use the Windows build (it has the GPU):
```bash
"/mnt/c/Users/FreeGeek/Downloads/Godot_v4.7.2-stable_win64.exe/Godot_v4.7.2-stable_win64_console.exe" \
  --path 'C:\Users\FreeGeek\Documents\first-go' --resolution 1920x1080 \
  -s res://tools/capture_screenshot.gd -- 'C:\Users\FreeGeek\AppData\Local\Temp\firstgo_capture.png' 60
```
Add `scene=res://...` to pick a scene (default: the main scene), `surge` (hold Surge), `fire` (fire the pistol) and/or `kill` (headshot an enemy 30 frames before capture) after the frame count. Then read `/mnt/c/Users/FreeGeek/AppData/Local/Temp/firstgo_capture.png`. It briefly opens a window on the user's desktop.

### Building blocks
- `NeonBox` (`scenes/world/neon_box.tscn`) is for blockout geometry. The origin is at the base centre. Set `size`, `line_color`, `panel_lines` (walls) and `solid_glow` (lights/signs).
- `Surge` autoload: `Surge.blend` (0..1) for effects, `Surge.add_kill()` to refill, `Surge.player_time_scale()` for anything that must ignore the slow-down (see `docs/specs/03-surge.md`). World objects need nothing special: they slow down automatically through `Engine.time_scale`.
- **Levels are generated**: `tools/gen_district.py` (district) and `tools/gen_complex.py` (prologue complex), sharing helpers in `tools/neon_gen.py`.
- **The district is generated**: edit `tools/gen_district.py`, then run `python3 tools/gen_district.py` (it writes `scenes/district/district.tscn`; never hand-edit that file). It also places encounters (`WaveSpawner` + `Trigger` Area3D + spawn markers, with per-area `enemy_color`) and `AreaZone` name banners. Interior walls must be slabs (`shell()`), because box faces are invisible from inside. Stairs are visual; an invisible ramp `collider()` makes them walkable.
- **World-time shaders:** use the `world_time` global uniform (published by the `WorldClock` autoload), never `TIME`, for anything that should freeze in Surge. The nightclub's `ClubController` publishes `beat` (124 BPM, world time) for the dance floor.
- **Art pipeline (spec 12):** all models are scripted in `tools/blender/` (`build_angular_character.py --jitter 0` → body, `build_gear.py` → armour/hats, `build_kit.py` → facade kit, `build_props.py` → 51 props + manifest, `build_vehicles.py`, `build_pistol.py`). Re-run a script to regenerate its GLB, then `godot --headless --path . --import`.
- Characters: `NeonMannequin` (angular clean body, DEFAULT_MODEL) + `Outfit` (hats/accessories/armour; slots stop two hats). `Grunt.variant` = grunt / armored / heavy. `ArmorPiece` hitboxes absorb shots and break off. `WaveSpawner.variant_weights` / `heavy_from_wave` / `max_heavy_per_wave`; set them through `neon_gen.encounter(..., tiers=, heavy_from=, max_heavy=)`.
- World dressing: `KitBuilding` / `neon_gen.kit()` (styles: tenement, shop, tower, warehouse, house, wall, interior). StaticBatcher puts kit pieces into per-cell MultiMeshes, hidden beyond `kit_range` (100 m). Props: `NeonProp` + `tools/neon_props.py` `prop(..., scale=)`/`tree()`; gallery in `scenes/props/prop_gallery.tscn`. Vehicles: `VehicleModel` / `VehicleProp`; `NeonCar.wrecked`.
- Run generators with `PYTHONDONTWRITEBYTECODE=1`.
- `StaticBatcher` (`scenes/world/static_batcher.tscn`): drop it into a level and it merges every `NeonBox` under its parent into 2 meshes per 25 m cell at startup (colours baked into vertex colours via `*_baked` shader variants). Collision stays on the boxes. Put moving boxes/props (or their parents) in group `dynamic` to exclude them. It also batches every `NeonProp` into per-(cell, prop) MultiMeshes with size-based visibility ranges (small props hide past 60 m). Benchmark with 3,000 buildings: 122 → 211 FPS, 2,932 → 139 draw calls.
- Godot packed arrays (`PackedVector3Array` etc.) are **value types**: `(dict["k"] as PackedVector3Array).append(x)` modifies a copy. Use a local variable and write it back.
- `GameEvents` autoload is the signal bus (hits, kills, player health/death, ammo, waves). Prefer it over direct references between systems.
- Damage: hitscan/bullets hit `Hitbox` areas (layer 4), which forward to an ancestor's `take_hit(damage, point, dir, is_head) -> bool`. The player takes `take_damage(amount, from_position)`.
- `NeonParts.create(mesh, color, thickness, face_mat, line_mat)` gives any mesh the neon look without physics; `NeonParts.flatten()` gives faceted normals. Viewmodels use `assets/materials/viewmodel_*.tres` (depth-squashed shader variants). **Never write `POSITION` in a shared shader**: it disables the built-in transform for every object using that shader.
- `Sfx` autoload: `Sfx.play(name)` for player/UI sounds (crisp), `Sfx.play_at(name, pos)` for world sounds (pitched down and muffled by Surge). Placeholder WAVs come from `tools/gen_sfx.py`; drop in a real WAV with the same name to replace one.
- Collision layers: 1 world, 2 player, 3 enemies, 4 hitboxes, 5 debris.
- Headless checks that need autoloads: write a throwaway `_check.gd` (extends Node) plus `_check.tscn` and run `godot --headless --path . res://_check.tscn` (autoload identifiers don't compile in `-s` scripts). Wrap it with `timeout`.
- For any other mesh, get its glowing edges from `EdgeLineBuilder.build_for_mesh(mesh, thickness)` with `assets/materials/neon_line.tres`, and set the `line_color` instance shader parameter.

For the editor, use the Windows build (`Godot_v4.7.2-stable_win64.exe`) and open `Documents\first-go\project.godot`.

## Tests (gdUnit4 v6.2.3 in `addons/gdUnit4`)
```bash
godot --headless --path . -s -d --remote-debug tcp://127.0.0.1:0 res://addons/gdUnit4/bin/GdUnitCmdTool.gd -a res://tests --ignoreHeadlessMode -c
```
Look for `Overall Summary: N test cases | 0 errors | 0 failures`. Reports go to `reports/` (gitignored). The `--remote-debug` flag stops Godot from dropping into an interactive debugger prompt on parse errors.
Suites go in `tests/`, named `test_<system>.gd`, and extend `GdUnitTestSuite`. Pure logic (meter drain/refill, damage maths) must have unit tests. Feel is verified by hand in the editor.

## Process rules
- **Spec first:** every system gets a short spec in `docs/specs/NN-<system>.md` *before* implementation. A spec covers its purpose, inputs, tunable values, edge cases, and how it will be tested.
- Changes to anything in `DECISIONS.md` need the user's sign-off. Record the change there with a date.
- Keep `main.tscn` runnable at all times.
