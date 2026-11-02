# 02 — FPS controller

**Goal (W1):** responsive keyboard/mouse first-person movement in the test room.

## Scene
`scenes/player/player.tscn`, a `CharacterBody3D` with its origin at the feet:
- `CollisionShape` (capsule, radius 0.35 m, height 1.8 m)
- `Head` (Node3D at eye height) → `Camera` (FOV 80°)

## Controls (Input Map, physical keys)
| Action | Key |
|---|---|
| `move_forward/back/left/right` | W / S / A / D |
| `jump` | Space |
| `sprint` | Shift (hold) |
| `crouch` | Ctrl or C (hold) |
| `dash` | F |
| release mouse | Esc; left-click recaptures |

## Behaviour and default tunables
- **Look:** mouse sensitivity 0.0022 rad/px, pitch clamped to ±89°.
- **Speeds:** walk 5.0, sprint 8.5 (forward-ish input only, not while crouched), crouch 2.5 m/s.
- **Acceleration:** ground accel 60 m/s², ground decel 50 m/s², air accel 12 m/s². With no input in the air you keep your momentum.
- **Jump:** velocity 5.0 m/s (about 1.3 m apex, clearing the 1.0 m crate but not the 1.5 m one without a run-up). Releasing jump early halves the upward velocity (variable jump height).
- **Coyote time and jump buffer:** 0.12 s each.
- **Crouch:** the capsule shrinks 1.8 → 1.0 m and the eye height follows smoothly. You can't stand up under a ceiling (checked with `test_move`).
- **Sprint FOV kick:** +8°, eased in and out.

## Dash (added 2026-11-02, user request)
- Press **F**: a short burst of 4.5 m over 0.16 s (player time) in the current movement direction, or straight ahead if there is no input. No gravity during the dash. Afterwards you keep sprint-speed momentum in that direction.
- 0.8 s cooldown. One air dash, reset on landing. Blocked while crouched, dead or staggered.
- Feel: an FOV kick (+12°), a whoosh, a slight camera dip.
- Runs on the player's clock, so in Surge a dash covers the same distance in the same real time while the world is frozen around you.

## Surge compatibility (W2)
Surge slows the world with `Engine.time_scale` (~0.1). While Surge is active the player moves at **1.25× normal speed in real time**, so movement code must divide by the time scale. This is noted here so nothing in the controller assumes `delta` is real time. The Surge spec has the details.

## Done when
In the test room you can walk, sprint, jump onto the crate steps and the ledge, and crouch under the overhang (and stay crouched while under it), with no errors.

## Testing
Feel is tested by hand in the editor. Headless validation must be clean.
