# 16 — Prop library (art/props)

**Goal:** replace the box placeholders (stalls, produce, desks, sofas, racks, speakers, cranes, boats, park furniture…) with scripted Blender props in the locked **Blueprint** style (spec 11/12): near-black faces, glowing feature edges (30°), one colour per instance via `line_color`, small solid glow pieces for lights.

## Pipeline
- `tools/blender/build_props.py` builds every prop and writes `assets/models/props/<name>.glb` plus `manifest.json` (name, category, size, glow flag):
  `blender -b --factory-startup --python tools/blender/build_props.py -- assets/models/props [name ...]`
- **Conventions:** metres, real-world scale; up +Z, forward +Y in Blender (= −Z in Godot); flat-shaded low poly; no materials.
  Origin at the **base centre**, except hanging props (`lantern`, `pendant_lamp`, `string_lights`, `cable_tray`), whose origin is the **attachment point** (top), and `swing_seat`, which hangs from its origin.
- **Objects in each GLB:** `Body` (dark faces + lines), `Glow` (solid emissive pieces: lantern bodies, screens, LEDs, bulbs), `Col_*` (convex collision pieces, never drawn). Curved/organic shapes use few segments (fruit = icosahedra, cylinders 6–10 sides) so the 30° edge filter finds their facets.

## Godot: `NeonProp` (`scripts/props/neon_prop.gd`, `scenes/props/neon_prop.tscn`)
`@tool StaticBody3D`. Exports:
| Export | Default | Meaning |
|---|---|---|
| `prop` | `"bench"` | GLB name in `assets/models/props/` |
| `line_color` | magenta | edge + glow colour (instance parameter) |
| `glow_color` | `(0,0,0,0)` | alpha 0 = glow pieces use `line_color` and are merged into the line mesh (2 draw calls); otherwise a separate glow instance |
| `line_thickness` | `0` | 0 = auto from size: `clamp(0.006 + 0.0025 × longest side, 0.01, 0.02)` m (world space; trees compensate for their scale) |
| `collide` | `true` | build collision from the `Col_*` pieces (convex), or one AABB box if the model has none |
| `panel_lines` | `0` | faint panel lines on the faces (for the batcher contract) |

- **Caching:** meshes are built once per `(prop, thickness)` in a static cache (face mesh, line mesh, line+glow mesh, glow mesh, collision shapes, AABB). Spawning 50 benches costs one edge-line build.
- **Batcher contract (same as `NeonBox`):** `get_faces_instance()`, `get_lines_instance()`, `set_visuals_visible()`, `line_color`, `panel_lines`, `solid_glow` (always false). With the default `glow_color`, glow geometry lives in the line mesh, so a prop is exactly faces + lines like a box. `StaticBatcher` only needs to accept `NeonProp` (or any node with `get_faces_instance`) besides `NeonBox`; props with a custom `glow_color` additionally expose `get_glow_instance()`.
- `NeonTree` (`tree.gd`) wraps a tree prop: `species` (`pine`/`round`/`poplar`), `height` (uniform scale), `canopy_color`; trunk collision only.
- `Swing` keeps its API (`push()`, `seat_marker`, `push_point`) and uses `swing_frame` + `swing_seat`.

## Placement API for generators: `tools/neon_props.py`
```python
import neon_gen; neon_gen.init(); import neon_props
neon_props.prop("Props", "bench", (x, 0, z), rot=(0, yaw, 0), color=GOLD)
neon_props.tree("Trees", "pine", (x, 0, z), height=6.0, color=MINT, yaw=40)
```
Emits a `NeonProp` instance through `neon_gen.S`; reads `manifest.json` to reject unknown names.
`scale=` (uniform, default 1) enlarges a prop (district: speaker stacks 1.5, gantry crane 1.5, boats 1.4).

## Batching (`StaticBatcher`, wave 2)
- Every `NeonProp` under the batcher's target (trees included) becomes part of per-cell `MultiMesh`es: one per
  (25 m cell, mesh, material, visibility range) for faces (`neon_face_baked`), lines and split glow
  (`neon_line_baked`). Instance colour = linear `line_color` (faces: alpha = `panel_lines`; glow: `glow_color`);
  the meshes get white vertex colours so the baked shaders' `COLOR` is the instance colour.
- Visuals are hidden, collision stays (and feeds the navmesh). Props in group `dynamic`, or below a node in that
  group, are left alone (`Swing` puts its seat there).
- Visibility ranges: props under `small_prop_size` (2 m) hide past `small_prop_range` (60 m), props under
  `large_prop_size` (10 m) past `prop_range` (110 m); bigger ones always draw. A prop's own `visible_range` wins.
- Tests: `tests/test_static_batcher.gd` (multimesh per cell/prop, colours kept, split glow, exclusion, ranges).

## Prop list
Market: `market_stall`, `produce_crate`, `produce_pile`, `produce_melons`, `lantern`, `string_lights`, `torii_gate`, `noodle_cart`.
Office: `office_desk`, `office_chair`, `cubicle_partition`, `filing_cabinet`, `water_cooler`, `printer`, `potted_plant`.
Hotel: `sofa`, `armchair`, `coffee_table`, `reception_desk`, `pendant_lamp`, `planter`.
Server: `server_rack`, `cable_tray`. Club: `speaker_stack`, `dj_booth`, `bar_counter`, `bar_stool`, `bottle_shelf`.
Docks: `bollard`, `crate_stack`, `shipping_container`, `small_boat`, `gantry_crane`.
Park: `tree_pine`, `tree_round`, `tree_poplar`, `bench`, `lamp_post`, `icecream_cart`, `swing_frame`, `swing_seat`, `slide`, `sandbox`, `park_bin`, `picnic_table`.
Street: `street_bin`, `hydrant`, `vending_machine`, `street_sign`, `bike_rack`, `traffic_cone`.

## Edge cases
- Unknown prop name → `push_warning`, empty node (no crash); the Python helper raises instead.
- GLB missing `Glow` → no glow instance. Missing `Col_*` → AABB box.
- Non-uniform scale is not supported (lines would stretch); use uniform scale only.

## Tests (`tests/test_neon_prop.gd`)
- Every manifest entry loads, has faces + lines, a sane AABB (origin near the base, no bigger than 25 m).
- Two instances of the same prop share the same mesh resources (cache works).
- Glow is merged into the line mesh by default and split out when `glow_color` is set.
- Collision: `Col_*` pieces become shapes; `collide = false` adds none.
- Park autoplay runs end to end (throwaway check, plus GPU captures of the park and a prop gallery).
