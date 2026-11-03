# 20 — Visual sprint: rigged characters + detail pass

**Status:** draft for the user's approval (2026-11-02). Nothing here is built yet.

## Goal
Characters that can do real animation, look as detailed as the receptionist in
`docs/reference/art-target-hotel.png`, and a few missing effects, without
changing the locked look (DECISIONS #5, #9, #22) or breaking gameplay.

## Where we are
- Characters (`NeonMannequin`) are 9 rigid parts on 9 code-driven pivots. No
  skeleton, no elbows, hands or feet. Animation is procedural swinging.
- Shaders cover lines, outline, body fill, floor, water, shards, story grade,
  Surge screen, damage vignette. No hologram, no flicker, no combat glitch.
- `NeonParts` already supports line modes A (feature edges), B (every edge),
  C (hybrid). Angular clean uses every edge.
- `tools/benchmark.gd` exists; the bar is **≥200 fps at 1080p** (CLAUDE.md).

## Tasks, in order (each one tested in the game and screenshotted before the next)

### 1. Rendering inventory (half a day)
`docs/rendering.md`: per scene, the WorldEnvironment (fog, glow, tonemap, SSR),
lights and palette; one table of area palettes and enemy colours. Run the
benchmark on each scene and record the numbers. **Output:** the doc + baseline.

### 2. Skeleton for characters (the main task)
- Blender: add a humanoid armature with Mixamo-compatible bone names. Split the
  arms into upper arm, forearm and hand, and add feet and a spine/neck bone.
- Keep the parts **rigid**: each part is weighted 100 % to one bone, so facets
  and glowing edges never stretch, and the shatter death still works (parts
  just detach).
- Godot: import with `SkeletonProfileHumanoid` retargeting; each part's line
  geometry follows its bone (BoneAttachment3D per part, so `NeonParts` is
  unchanged).
- Animations from Mixamo: idle, walk, run, aim, fire, reload, hit react, death,
  plus talk/idle variants for NPCs. Drive them with an AnimationTree in place
  of the procedural code in `neon_mannequin.gd`.
- **Done when:** a grunt walks, aims, fires, reacts and dies in the alley with
  no visible seams at the joints, and the shatter still works.

### 3. Detail test: "the suit"
Build one detailed character in Blender (the hotel receptionist / a Silva
family suit): jacket with lapels, collar, tie, cuffs, separate hands, faceted
face. Render it three ways side by side in `prop_gallery`:
1. angular clean, every edge (current);
2. **line mode A** (feature edges only) + silhouette outline: the reference look;
3. mode C (bright feature edges + faint full wire).
The user picks; the choice becomes a DECISIONS entry and the template for
Garett, the Silva guards and NPCs.

### 4. Animated emission
Instance uniforms on the line/body shaders for pulse and flicker (rate, depth,
random seed), driven by `world_time` (never `TIME`, so Surge slows it), so signs and lights can buzz without new materials.

### 5. Hologram shader
Scanlines, flicker, small vertex jitter, additive and unshaded. For signs,
adverts, objective markers and Garett's video messages. Keep it small on
screen (overdraw).

### 6. Combat glitch layer
A short screen effect (chromatic split, block displacement, scanline tear)
triggered by events: boss phase changes, heavy hits, grenade blasts. One
`GameEvents` signal → 0.1–0.4 s burst. Layered with the Surge screen, not
replacing it.

### 7. Performance check
Re-run the benchmark on every scene with the new characters and effects;
compare with the task 1 baseline. Every scene must stay ≥200 fps at 1080p.

## Not in this sprint
- Trellis / AI-generated meshes for main characters (no skeleton, messy
  topology that every-edge lines would turn into noise). Possible later for
  statues or background crowds, decimated and drawn in mode A.
- A neon wireframe shader (edges stay generated geometry, DECISIONS #9).
- A single game-wide palette (areas keep their own, DECISIONS #5/#12).
- The district-as-route redesign and deferred fix pass (separate work).

## Decisions needed from the user
1. Approve this sprint and its order.
2. After task 3: which line mode the detailed characters use.
