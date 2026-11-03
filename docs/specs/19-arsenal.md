# 19 — Arsenal: rifle, shotgun, blade, grenades (feat/weapons)

**Goal (DECISIONS #25):** in the prologue Rhett is at full power. He carries the pistol, a full-auto rifle and a pump shotgun, has a cyber-forearm blade for strong melee with real reach, and throws grenades whose neon explosions cycle colour (red → magenta → green → blue → orange).

## Structure
- `scripts/player/weapon.gd` (`Weapon`): the shared base. It owns the ammo, the reload, hitscan with pellets, spread and bloom, damage falloff, knockback, recoil (camera and viewmodel), the flash, tracers, casings, sway, bob, sprint, inspect, draw, and the viewmodel build from a GLB. It was generalised from the pistol, whose behaviour is unchanged.
- `Pistol`, `Rifle` and `Shotgun` extend `Weapon`. Their scenes are `scenes/player/{pistol,rifle,shotgun}.tscn`.
- `scripts/player/arsenal.gd` (`Arsenal`, `scenes/player/arsenal.tscn`, a child of the player `Camera`) holds the weapons:
  - Only the weapons named in `Player.loadout` are kept.
  - It handles switching, the melee (`MeleeArm`), throwing grenades and the camera shake.
  - It is in group `arsenal`, which the HUD reads.
- `Player`: `loadout: Array[String]` (default `["pistol"]`) and `grenades: int` (default 0). `armed` now toggles the whole Arsenal. Prologue and district: `["pistol","rifle","shotgun"]` with 4 and 3 grenades. **Progression TODO:** the district should later start smaller and unlock weapons over time.
- `scripts/combat/grenade.gd` (`Grenade`, a RigidBody3D) and `scripts/combat/explosion.gd` (`Explosion`, VFX + `apply_blast()`).
- Clocks:
  - **Player time:** weapon timing, switching, melee and throw timing.
  - **World time:** grenade flight and fuse, all VFX and the explosion.
  - **Real time:** the camera shake decay and the muzzle-flash duration.

## Stats
| | Pistol | Rifle | Shotgun |
|---|---|---|---|
| Mode | semi | full auto (hold) | pump |
| Damage | 25 | 18 | 9 pellets × 16 |
| Rate | 0.14 s | 0.092 s (≈650 rpm) | 0.78 s (pump 0.42 s after the shot) |
| Magazine | 12 | 30 | 8 (tube) |
| Reload | 1.1 s | 1.9 s (bolt release on empty) | 0.25 s start + 0.45 s per shell, interruptible by fire |
| Spread | 0 | 0.4° base, +0.22°/shot bloom to 3.2°, recovers 9°/s | 4.8° cone (pellets stratified) |
| Falloff | none | none | full to 6 m, linear to 22% at 22 m |
| Camera recoil | 1.2° | 0.42° × (1 + 1.6·heat), slow recovery while firing (climbs), ±0.25° yaw | 4.5°, ±0.6° yaw |
| Knockback | none | none | up to 7 m/s shove (per pellet share) |
| Range | 120 m | 150 m | 60 m |
The head multiplier (2.5, on the hitbox) applies per bullet and per pellet. Each pellet is a separate `Hitbox.hit()`, so armour soaks pellets individually.

## Switching
`weapon_1/2/3` (keys 1, 2, 3) select by loadout slot, and `weapon_next/prev` (mouse wheel) cycle. The current weapon lowers (0.12 s), then the next one plays a quick draw (0.28 s). Firing is blocked during the switch. A reload in progress is cancelled. **Ammo is per weapon and persists across switches.** The HUD shows the weapon name and ammo of the current weapon.

## Melee: the forearm blade (`melee`, key V)
- The left cyber forearm snaps a glowing blade out past the fist (`blade.glb`) and slashes left → right across the view, leaving a fading neon arc trail. The gun dips right and the left support hand lets go for the swing.
- Damage 110: it one-shots grunts and armoured grunts. Heavies (120 HP) survive at 10 HP with every armour plate the slash reached broken.
- **Reach 2.8 m** (to the hitbox centre, plus a 0.35 m body allowance), a **wide arc** of 115° horizontally (±57.5°) and ±60° vertically, with a line-of-sight check against the world.
- **Lunge:** if a target is 1.6–6 m away inside a ±25° cone, Rhett lunges toward it (stopping 1.3 m short, at most 4.5 m, over 0.12 s of player time; it uses `move_and_collide`, so walls stop it). Then the strike resolves.
- Timing: windup 0.07 s, strike at 0.09 s, sweep until 0.22 s, recover until 0.42 s. Cooldown 0.75 s from the start. Knockback is a 5 m/s shove.
- Every armour piece on a struck enemy that lies inside the reach and arc breaks. Then the body takes `take_hit(110, …, is_head=false)`.

## Grenades (`grenade`, key G)
- Thrown from the camera at 15 m/s along the view plus 3.5 m/s up, plus the player's velocity (converted to world units). Throw cooldown 0.6 s; the gun dips. Each throw uses one of `Player.grenades`.
- `RigidBody3D` on layer 5 (debris), mask world + enemies, bounce 0.38, continuous collision. It runs in world time, so it crawls in Surge. A bounce click plays on impacts. The band blinks faster as the fuse runs down.
- **Fuse 1.6 s** of world time, then `Explosion.spawn()`. Slow motion in Surge stretches the whole explosion 10×.
- **Blast** (`Explosion.apply_blast`):
  - Radius 6.5 m. Full damage of 160 inside 1.5 m, falling linearly to 0 at 6.5 m (`Explosion.damage_falloff`). The world blocks the blast (LOS ray).
  - Each `Hitbox` receiver in the radius takes `take_hit(dmg, point, dir, false)` once, and every intact `ArmorPiece` in the radius breaks.
  - Knockback up to 9 m/s on CharacterBody enemies; impulses on RigidBodies (casings and other grenades).
  - **The player takes 35%** of the falloff damage (a point-blank self-hit costs 56 of 100).
  - Camera shake strength is `1 - d/20`.
- **Colour cycle:** `Explosion.PALETTE` = red, magenta, green, blue, orange, picked by a static counter that advances once per explosion.

### Explosion look (neon, matching the Blueprint world)
All of it is geometry or lights, in world time, with colour from the palette:
1. **Flash core:** a solid emissive sphere that pops to 1.4 m in 0.05 s, whitened, then shrinks away by 0.25 s.
2. **Shockwave shells:** two wire globes (`EdgeLineBuilder`, every edge) expand to 0.8 r and 0.55 r with ease-out, counter-rotating and fading over 0.55 s.
3. **Ground rings:** two line rings on the floor below the blast race out to 1.15 r and 0.8 r.
4. **Starburst:** 18 radial neon spikes shoot outward and fade.
5. **Shards** (70 glowing slivers, gravity, 1.3 s) and **embers** (40 small sparks drifting up, 2 s: the sparkly tail).
6. **Light pulse:** an OmniLight3D at 18 energy and range 2.4 r, decaying over ~0.6 s.
7. **Floor glow:** an additive radial disc (`shaders/explosion_glow.gdshader`) at the floor point that fades over 1.6 s, plus a thin scorch ring that lingers for 2.5 s.

## Sounds (`tools/gen_sfx.py`, `--only` targets)
- Weapons: `rifle` ×3 (tighter, snappier crack), `shotgun` ×2 (huge boom), `shotgun_pump`, `shotgun_shell`, `rifle_mag_out`, `rifle_mag_in`, `rifle_bolt`, `weapon_switch`.
- Melee: `melee_swing`, `melee_hit`.
- Grenades: `grenade_throw`, `grenade_bounce` ×3, `grenade_explode` ×2 (neon boom with a sub drop and a sparkly tail).
- Weapon sounds use `Sfx.play` (Player bus). Bounces and explosions use `Sfx.play_at` (World bus, slowed in Surge).

## Inputs (project.godot)
`weapon_1` = 1, `weapon_2` = 2, `weapon_3` = 3, `weapon_next` = wheel up, `weapon_prev` = wheel down, `melee` = V, `grenade` = G. Existing bindings are unchanged.

## HUD
- Bottom right: the weapon name (small, above the ammo).
- Next to it: the grenade count as small diamonds plus `G`, and a `BLADE [V]` tick whose bar fills over the cooldown.

## Viewmodels (`tools/blender/build_weapons.py`)
- Outputs `assets/models/weapons/{rifle,shotgun,blade}.glb`.
- It reuses `build_pistol.py`'s helpers and its right hand and arm. All three guns share the pistol's grip frame, so the right hand fits unchanged.
- The left hand is new: an underhand grip around the handguard or pump.
- Parts:
  - Rifle: `Gun`, `Bolt`, `Trigger`, `Magazine`, plus the hands, the `MagHold` empty and the `Muzzle`/`Eject`/`PivotL` empties.
  - Shotgun: `Gun`, `Pump`, `Trigger`, `Shell` (in the left hand, shown only while loading), plus the hands, the `ShellHold` empty and the same empties.
  - Blade: `ArmM`, `SleeveM`, `HandM`, `BladeM`, `GlowM`.
- Style A "Blueprint" with the viewmodel materials (`viewmodel_face`/`viewmodel_line`), so nothing clips.

## Testing
`tests/test_arsenal.gd`:
- The rifle's full-auto rate over 1 s.
- Shotgun pellet count and falloff.
- Melee hit (in front, inside reach) and misses (beside, beyond reach).
- Grenade radial falloff on grunts at 1, 4 and 8 m.
- The colour cycle order.
- Switching keeps per-weapon ammo.

`tests/test_pistol.gd` is unchanged and still passes.
