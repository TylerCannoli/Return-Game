# First Go — project guide

## Project
A first-person cyberpunk game built in **Godot 4.7** (GDScript, Forward+ renderer, Jolt physics; minimum engine 4.5).

- **Look — "neon blueprint":** dark matte geometry with glowing emissive edge lines, reflective floors, fog and bloom. Art target: `docs/reference/art-target.png`. What it actually shows:
  - Pure black sky/void; no visible skybox.
  - A colour gradient across the scene: **hot magenta/pink** on one side, shading through violet into **electric blue/indigo** on the other. (Cyan is allowed as an accent, but the reference palette is magenta → violet → blue.)
  - Every edge is a thin glowing line: wireframe-like low-poly stalls, crates, awnings and figures, with dark near-black faces.
  - A glossy black floor with a glowing tile grid and soft mirror reflections of the lines.
  - Solid emissive accents (hanging lanterns) are the brightest elements, with strong bloom.
  - Faint distance haze that fades far geometry into darkness.
- **Enemies:** solid red silhouettes that shatter into shards on death.
- **Signature mechanic: Surge.** A Dead Eye-style time-dilation ability on a meter. Hold to slow the world to ~0.1x while the player keeps moving at close to full speed. It drains over ~4 s, and kills refill it.
- **Structure:** one open district (~150×150 m), story missions, real-time gunplay.

Locked decisions live in `DECISIONS.md`. The schedule is in `docs/specs/00-roadmap.md`.

## Folder conventions
| Path | Contents |
|---|---|
| `scenes/` | `.tscn` scenes. `scenes/main.tscn` is the main scene. Use subfolders per domain (`scenes/player/`, `scenes/enemies/`, `scenes/district/`, `scenes/ui/`). |
| `scripts/` | `.gd` scripts, mirroring the `scenes/` subfolders. Autoloads go in `scripts/autoload/`. |
| `shaders/` | `.gdshader` and `.gdshaderinc` files. |
| `assets/models`, `assets/audio`, `assets/fonts` | Imported source assets. Keep the `.import` files that sit next to them. |
| `docs/` | Design docs. `docs/reference/` holds art references; `docs/specs/` holds system specs. |
| `tests/` | gdUnit4 test suites (`test_<thing>.gd`). |
| `addons/` | Third-party plugins (gdUnit4, etc.). Do not edit vendored code. |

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

For the editor, use the Windows build (`Godot_v4.7.2-stable_win64.exe`) and open `Documents\first-go\project.godot`.

## Tests (once gdUnit4 is in `addons/gdUnit4`)
```bash
godot --headless --path . -s res://addons/gdUnit4/bin/GdUnitCmdTool.gd -a res://tests --ignoreHeadlessMode -c
```
Suites go in `tests/`, named `test_<system>.gd`, and extend `GdUnitTestSuite`. Pure logic (meter drain/refill, damage maths) must have unit tests. Feel is verified by hand in the editor.

## Process rules
- **Spec first:** every system gets a short spec in `docs/specs/NN-<system>.md` *before* implementation. A spec covers its purpose, inputs, tunable values, edge cases, and how it will be tested.
- Changes to anything in `DECISIONS.md` need the user's sign-off. Record the change there with a date.
- Keep `main.tscn` runnable at all times.
