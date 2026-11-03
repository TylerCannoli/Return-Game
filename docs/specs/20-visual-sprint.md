# 20 — Visual sprint: rigged characters + detail pass

**Status:** draft for the user's approval (2026-11-02). Task 2 (skeleton +
animation) is **built** (2026-11-02, branch `feat/rig`); the rest is not started.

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

### 2. Skeleton for characters (the main task) — BUILT
Plan as approved: a Mixamo-named armature, rigid parts, Godot-side skeleton,
clips replacing the procedural code. What was built, and where it differs:

**Model** (`tools/blender/build_rig.py` → `assets/models/characters/rig_clean.glb`).
- The locked angular clean body (reuses `build_angular_character.py`'s facet builders,
  jitter 0) cut into **19 rigid parts**: pelvis, abdomen, chest, neck, head, clavicle
  (deltoid), upper arm, forearm (+ elbow bead), hand, thigh, shin (+ knee bead), foot.
- **22 bones with Mixamo names** (`mixamorig:Hips, Spine, Spine1, Spine2, Neck, Head,
  Left/RightShoulder, Arm, ForeArm, Hand, UpLeg, Leg, Foot, ToeBase`). Each part is a
  vertex group weighted 100 % to its bone + an Armature modifier (a real rig in Blender).
- The old pivots keep their exact joints as bones (Hips = Pelvis, Spine2 = Chest, Head,
  LeftArm = ShoulderL, LeftUpLeg = HipL, LeftLeg = KneeL), so all gear still fits.
- Joints overlap so bends never gap: beads at elbows and knees, the waist band where the
  chest's lower ring hides in the abdomen, forearm/hand and shin/foot sleeves.

**Godot** (`NeonMannequin.build()`, `scripts/enemies/neon_rig.gd`, `rig_clips.gd`).
- `build()` reads bone heads and parts from the GLB once and builds a `Skeleton3D`
  ("Skeleton", bone names `mixamorig_*`, **identity rest rotations**: a clip key is the
  joint's rotation from the standing pose) and **one skinned mesh** for the whole body:
  faces, every-edge line prisms and the outline shell merged into one surface with vertex
  colour flags (the gear shader, `neon_body_rig.tres`). *Deviation:* not a
  BoneAttachment3D per part. One draw call per body instead of ~57, rigid weights mean
  nothing stretches, and it gave headroom for the CPU cost of animation.
- The **pivots** dictionary keeps every old key ("Visual", "Pelvis", "Chest", "Head",
  "ShoulderL/R", "HipL/R", "KneeL/R") plus "Spine", "Spine1", "Neck", "ClavicleL/R",
  "ElbowL/R", "HandL/R", "FootL/R", "ToeL/R", and "Rig", "Skeleton", "Body", "Player".
  Pivots are Node3Ds at the joints with identity rest, so `Outfit`, armour, weapons and
  props attach exactly as before.
  - *Manual mode* (no clip played yet): pivots form the old nested tree, code may rotate
    them (the old API) and the rig copies them onto the bones.
  - *Animated mode* (after the first clip): pivots move flat under the Visual and the ones
    carrying something get their bone's pose each update (no cascading transforms).
- **Shatter** reads the body's faces per bone at the current pose
  (`NeonRig.append_shatter_triangles`); the slow execution shatter freezes the rig and
  hides the body's faces with the gear shader's new `hide_faces` instance uniform.

**Animation: authored in code** (`RigClips`, one shared `AnimationLibrary`). Mixamo needs
the user's Adobe login and manual downloads; code clips can be tuned against captures in
minutes, are shared by every character, and are bone tracks of the same kind a Mixamo
clip becomes. Locomotion is **generated**: foot paths with heel strike, flat stance and
toe-off, solved with two-bone leg IK, so the planted foot moves back at exactly the clip's
reference speed (`RigClips.SPEED`); `NeonRig` plays it at speed / reference (÷ body scale
for Rena and kids), so **feet don't slide** (tested). Hands are placed with arm IK.

| Clip | Use |
|---|---|
| `idle`, `idle_phone`, `idle_warm`, `idle_guard`, `talk` | breathing, weight shift with planted feet; grunt `idle_pose`, NPCs (`StoryNPC.talking`) |
| `walk`, `run`, `walk_back`, `strafe_left`, `strafe_right` | locomotion by speed and direction (walk/run switch at 2.3 m/s) |
| `flee` | run with hands over the head |
| `aim_pistol` | two-handed stance; also the upper-body layer; pitch is procedural |
| `fire` | additive recoil, each shot |
| `melee_ready`, `melee_windup`, `melee_swing`, `knife_windup`, `knife_stab` | thugs; the wind-up is fitted to the telegraph time, the swing plays on the strike |
| `hit_front`, `hit_back` | additive hit reacts (take_hit, armour hits) |
| `impaled` | claw execution: lifted, arms flung out, head back, trembling |
| `sit`, `sit_desk`, `sit_swing`, `hands_up`, `reach` | seated NPCs, the target (hands up as a layer), Rena (car seat / swing, reaching) |
| `ride`, `ride_aim`, `drive`, `sit_brace` | chase motorcycle riders (aim = clip + torso twist onto the target), truck driver, Garett |

**`NeonRig` API.**
- `locomote(local_velocity, base_clip)` picks the clip and stride rate.
- `set_base(clip)`, `play_action(clip, blend, speed, fit_seconds)`, `stop_action()`.
- `set_upper(clip, weight)` (upper-body layer), `set_aim(pitch, weight)`, `set_twist(yaw)`.
- `fire()`, `hit(from_front)`, `root_offset` (seated heights), `step_phase` (footsteps),
  `body_scale`, `freeze()`, `step(dt)`.
- `NeonMannequin.pose_sit(pivots, pelvis_y, clip)` / `pose_stand()` still work: they play
  the clip when animated, or pose the legs from the clip in manual mode.
- Everything advances by the frame's `delta` in `_process` (**world time**: Surge slows it;
  tested), via a manual-mode `AnimationPlayer` (no AnimationTree: the layers are a few
  lines of code and cost less).
- Off-screen characters update every 3rd frame and ones beyond 28 m every 2nd (time
  carried over).

**Mixamo drop-in.** `RigClips.retarget(anim, source_skeleton)` converts a clip from any
skeleton with Mixamo bone names (T-pose rests, any bone rolls) onto this rig: per bone,
the source's world rotation from rest after aligning rest directions; hips motion scaled
by leg length. Tested on a synthetic T-pose skeleton. Import the Mixamo FBX/GLB in Godot
without retargeting (bones stay `mixamorig_*`), then convert and add it to
`RigClips.library()`.

**Hooked up.**
- `Grunt`: locomotion, aim layer + pitch, recoil per shot, melee wind-up/swing timed to
  the telegraph/strike, idle poses, flee, hit reacts, impaled. Weapons sit in `HandR`
  (`Grunt.make_weapon`). Footsteps follow `NeonRig.step_phase` (heel strikes). Gameplay
  timing is unchanged.
- `StoryNPC`: idle / talk / sit; `sway` is now the playback speed, 0 = frozen.
- `MissionTarget`: `sit_desk` + `hands_up` layer.
- `Daughter`: walk/run/idle, sit / sit_swing, reach.
- `VehicleCrew`: ride / ride_aim / drive / sit_brace.

**Checking.** `scenes/dev/anim_gallery.tscn` lays out one figure per clip at a telling
frame (`only=`, `turn=`, `close`); `live` spawns real grunts on a navmesh around a dummy
target, and `live people` adds Rena seated and NPCs. `tests/test_rig.gd` covers bones,
rigid weights, pivots, clips, the shatter, seated poses, planted feet, stride matching,
world time, grunt states and the retarget.

**Performance** (RTX 2070, 1080p, `tools/benchmark.gd`, before → after):

| Spot | Before | After |
|---|---|---|
| prologue courtyard (`at=0,0,52,0`, 4 enemies) | 227 fps | 232 fps |
| prologue server hall (`at=0,0,-24,0`) | 199 fps | 205 fps |
| alley fire escape (`at=31,0,-55,180`, 6 enemies) | 241 fps | 238 fps |
| test room, 24 grunts fighting (`grunts=24`) | 175 fps | 243 fps |

With 25 characters the rig costs ~0.7 ms of CPU per frame. The test room's gain also
comes from grunts no longer re-setting the hit-flash and telegraph shader parameters on
their whole tree every tick.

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
