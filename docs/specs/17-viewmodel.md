# 17 — Viewmodel: Rhett's hands + pistol animation (art/hands)

**Goal:** replace the blocky placeholder hand with a two-handed cyber-assassin grip, and give the pistol procedural animation (slide, trigger, reload, sway, inspect, draw) without a skeleton. Style A "Blueprint" (spec 11): near-black faces, glowing feature edges, depth-squashed viewmodel materials so nothing clips.

## Model (`tools/blender/build_pistol.py` → `assets/models/pistol/pistol.glb`)
Blender axes: barrel +Y, up +Z, metres. Every object is unparented, so its glTF node transform is in model space. Object origins are animation pivots.

| Object | Pivot / local axes | Colour (pistol.gd export) |
|---|---|---|
| `Gun` | frame, grip (open mag well), guard, rail, sights' base, hammer | `model_color` lavender-white |
| `Slide` | moves along its local Y (back = Godot +Z) | `model_color` |
| `Trigger` | top of the trigger blade; rotates about X | `model_color` |
| `Magazine` | at the mag well; local Z (Godot Y) = grip axis | `model_color` |
| `HandR` | right hand: palm, knuckle armour, middle/ring/little fingers wrapped on the grip, thumb along the frame | `hand_color` ice cyan |
| `IndexR` | right index finger, pivot at the knuckle; curls onto the trigger | `hand_color` |
| `ArmR`, `SleeveR` | cyber forearm (panel seams, armour plates, wrist port) + jacket sleeve | `hand_color`, `sleeve_color` violet |
| `HandL`, `ArmL`, `SleeveL` | left support hand cupping the right (thumbs forward), forearm, sleeve; pivot at the left wrist | as above |
| `GlowR`, `GlowL` | accent lines / ports drawn solid-emissive | `hand_color` × `glow_boost` |
| `Muzzle`, `Eject`, `PivotL` (empties) | VFX points; left-rig pivot | — |

The left rig (`HandL`, `ArmL`, `SleeveL`, `GlowL`) is grouped under one node in Godot so it moves as one piece.

## Animation (`scripts/player/pistol.gd`), all in player time (`delta × Surge.player_time_scale()`)
- **Slide:** each shot it snaps back `slide_travel` (0.022 m) in 0.02 s and returns over 0.07 s. When the last round is fired it **locks back** and stays there until the reload's slide-release beat.
- **Trigger:** rotates back ~16° with the index finger curling, returning in ~0.08 s.
- **Reload** (`reload_time` 1.1 s, unchanged): the gun cants and lifts; the left hand lets go; the empty magazine drops out of the well and falls away; the left hand comes up from below with a fresh magazine, seats it (slap), returns to the grip; on an empty reload the slide drops forward. Ammo refills at the end, as before.
- **Sway / bob:** mouse-look lag (spring on camera rotation delta), a walk bob scaled by horizontal speed, and a **sprint pose** (lowered, canted inward) when moving faster than walk speed. Uses the owner body's velocity divided by the player time scale.
- **Inspect:** `inspect()` (2.2 s): the left hand drops away, the right hand turns the gun to show the left side, then rolls it to show the right/top, then returns. Cancelled by firing or reloading. Input action `inspect` is registered at runtime (key **T**) if the project doesn't define one.
- **Draw:** `play_draw()` (0.45 s): rises from below-right, rotating into place. Plays on `_ready` and whenever the pistol becomes visible (player `armed` toggling).

All pose rotations pivot about the gripping hands (`POSE_PIVOT`), so recoil flips the muzzle up rather than swinging the arms.

Everything else is unchanged: hitscan, ammo, camera recoil, viewmodel kick, flash, tracers, casings, `view_style`, never-clip materials, `armed` disabling.

## Tunables
`rest_angles_deg` (viewmodel cant, default 5° pitch, 18° yaw, 5° roll; position lives on `%Model` in the scene), `slide_travel`, `slide_back_time`, `slide_return_time`, `trigger_pull_deg`, `sway_amount`, `bob_amount`, `sprint_lower`, `inspect_time`, `draw_time`, `glow_boost`.

## Edge cases
- Fire during reload/inspect: reload blocks firing as before; inspect is cancelled by fire.
- Reload with rounds left: no slide release; the slide was never locked.
- Pistol disabled mid-reload (`armed = false`): processing stops; on re-arm the draw plays and the reload continues.
- Surge: all viewmodel motion is player time, so it looks normal while the world crawls.

## Testing
- `tests/test_pistol.gd`: emptying the magazine locks the slide; reload refills only after `reload_time` and unlocks the slide; a shot at a grunt's hitbox applies damage; the model has the animated parts.
- GPU captures in `scenes/test_room_main.tscn`: idle, mid-recoil (slide back), mid-reload (mag out), inspect, sprint → `docs/screenshots/2026-11-02-hands-*.png`.
