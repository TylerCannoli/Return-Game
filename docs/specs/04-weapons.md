# 04 — Weapons (W2: pistol)

**Goal:** one satisfying hitscan pistol: a neon viewmodel, a muzzle flash, tracers, casings, recoil, a magazine and reload, and hit markers.

## Collision layers (project-wide, named in Project Settings)
| # | Name | Used by |
|---|---|---|
| 1 | world | `NeonBox`, floor |
| 2 | player | Player body |
| 3 | enemies | Enemy movement bodies |
| 4 | hitboxes | Enemy `Hitbox` areas (body, head) |
| 5 | debris | Casings, shards (collide with world only) |

The player's hitscan ray hits **world + hitboxes** (1, 4).

## Event bus
`GameEvents` autoload (`scripts/autoload/game_events.gd`): `hit_confirmed(is_kill, is_headshot)`, `enemy_killed(enemy)`, `player_damaged(amount, from)`, `player_died`, `ammo_changed(in_mag, mag_size)`, `wave_changed(wave, total)`, `room_cleared`. Systems talk through it instead of hard references.

## Pistol (`scenes/player/pistol.tscn`, `scripts/player/pistol.gd`)
- A child of the player `Camera`. It fires from the screen centre.
- **Hitscan:** a ray from the camera, 120 m long, mask 1|4. If it hits a `Hitbox`, it calls `hitbox.hit(damage, point, direction)`. Otherwise it leaves an impact spark on the world.
- **Timing** uses **player time** (`delta × Surge.player_time_scale()`), so you can fire at the normal rate during Surge.
- **Tunables:** damage 25, head multiplier 2.5 (on the hitbox), fire interval 0.14 s (semi-auto, click per shot), magazine 12, reload 1.1 s, auto-reload when you fire with an empty magazine.
- **Input:** `fire` = left mouse button, `reload` = R. It doesn't fire while the mouse isn't captured.
- **Viewmodel:** a low-poly pistol built from boxes (slide, frame, grip, barrel, sights) with near-black faces and **white/lavender edge lines** (`line_thickness` 0.004). Recoil kicks it back and up, and it springs back in player time.
- **Camera recoil:** a small pitch kick (about 1.2°) that recovers over about 0.15 s. It adds to the look pitch and doesn't change it permanently.

## VFX (all in **world time**, so Surge slows them, which is the point)
- **Muzzle flash:** a white starburst made of crossed thin emissive bars, randomly rotated. It shows for 0.05 s *real* time, so it stays a flash.
- **Tracer:** a thin glowing streak from the muzzle to the hit point. It fades over 0.1 s of world time, so in Surge tracers linger.
- **Impact sparks:** a `CPUParticles3D` burst of tiny glowing shards at world hits.
- **Casings:** `RigidBody3D` glowing white capsules ejected to the right (layer 5, mask 1), despawned after 4 s.

## HUD
- **Hit marker:** an X around the crosshair for 0.12 s; larger and pink for kills; a different look for headshots.
- **Ammo:** `12 / 12` bottom right.

## Testing
- Headless: the pistol scene loads and a ray against a test hitbox applies damage (gdUnit4 test with a mock target).
- By hand: shooting feel, flash and tracer, and in Surge you can fire normally while tracers linger.
