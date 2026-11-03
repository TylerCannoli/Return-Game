# 05 — Enemies (W2: grunt)

**Goal:** a readable, satisfying enemy: a faceless glass mannequin that glows from within, flashes when hit, and **shatters into facet shards** (which hang in the air during Surge). Then basic shooter AI.

## Look (per CLAUDE.md)
- **Body:** low-poly faceted primitives (6-sided cylinders, a gem-like head) with **flat normals**, assembled into a humanoid on a Mixamo-named skeleton (spec 20 task 2; originally pivots for procedural animation).
- **Shader:** `shaders/neon_enemy.gdshader`, opaque so it reflects in the SSR floor. Emission = colour × (`fill` 0.35 + `rim` 1.6 × fresnel). Flat normals make each facet catch the rim differently, which gives the crystal look. `instance uniform flash` adds white on hit.
- **Edges:** brighter feature lines in the same colour (thickness 0.012, angle 20°), via `NeonParts`.
- **Colour:** `faction_color`, default **orange-red** (1.0, 0.35, 0.1), chosen to contrast with the magenta/cyan alley (DECISIONS: contrast rule, enemies need not be red).
- **Silhouette:** average build with a pistol held two-handed.

## Damage
- `take_hit(damage, point, direction, is_head) -> bool` (returns killed).
- Health 60. Body hitbox ×1 (3 pistol shots); head hitbox ×2.5 (1 shot = 62.5, a one-shot kill).
- **Hit:** white flash decaying over 0.12 s (world time), plus a small flinch of the visual away from the shot.
- **Death:** `Shatter` + a spark burst, `GameEvents.enemy_killed`, `Surge.add_kill()`, then the node frees itself.

## Shatter (`scripts/combat/shatter.gd`, one `MultiMeshInstance3D`, a single draw call)
- Every triangle of the body becomes one shard. A unit triangle prism is mapped onto the real triangle by its instance basis (edges e1, e2, and the normal × thickness), so the shards are exactly the body's facets.
- Per shard: velocity = away from the hit point (1.5–4 m/s) + along the shot (2–5 m/s) + up (0.5–2.5 m/s); random spin of 4–14 rad/s; gravity; bounces off y = 0 with 0.35 restitution.
- Life 1.6–2.0 s, fading over the last 0.6 s. **World time**, so during Surge the shards hang around you.
- Capped at 400 shards. Triangles smaller than 1 cm² are skipped.

## AI (task 3)
- `NavigationRegion3D` baked at runtime from the room's static colliders (agent radius 0.4, height 1.8).
- **States:** `REPOSITION` (navigate to a point 7–14 m from the player with line of sight) → `AIM` (face the player; the gun glows over a 0.55 s **telegraph**) → `FIRE` (an `EnemyBullet` tracer at 20 m/s, 10 damage, with a small aim error) → `COOLDOWN` (0.9–1.6 s) → loop; it re-positions after every 2–3 shots or when it loses line of sight.
- Moves at 3.2 m/s; animation is the rigged clips (walk/run matched to speed, aim, recoil, hit reacts: spec 20 task 2). It turns to face its velocity while moving and the player while aiming.
- Everything runs in world time, so Surge slows enemies, their bullets and their telegraphs.

## Testing
- gdUnit4: `take_hit` maths (3 body shots kill, 1 headshot kills, a kill emits and refills Surge); shatter shard count equals the body's triangle count (capped).
- Headless scene check: shooting a grunt in the head kills it and spawns a shatter.
- Visual: GPU capture of a mid-Surge shatter.
