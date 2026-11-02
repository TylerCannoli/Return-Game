# 14 — Building kit (art/kit)

**Goal:** buildings and walls stop being plain glowing boxes. A scripted Blender facade kit (windows, ledges, balconies, AC units, pipes, fire escapes, awnings, shopfronts, parapets, rooftop tanks, sign brackets, interior trim) dresses the generated levels in the locked "Blueprint" style (spec 11, style A), while the district stays at **≥ 200 fps at 1080p** on the RTX 2070.

## Pieces (`tools/blender/build_kit.py` → `assets/models/kit/kit.glb`)
- One GLB, one named mesh object per piece. No materials (Godot applies the neon look).
- **Grid:** bays are **2 m wide**, floors **3 m tall**.
- **Piece frame (Godot axes):** origin at the bottom centre of the bay, on the wall surface. +X runs along the wall, +Y is up, and **+Z points out of the wall**. In Blender that is +X, +Z, and −Y.
- Rooftop pieces (`Roof*`, `WaterTank`, `Antenna`) have their origin on the roof surface.
- **Glow parts** are separate objects named `Glow_<Piece>` (lit panes, sign inserts, lamps). They are drawn solid-emissive in the piece's glow colour and get no edge lines.
- Built from boxes and cylinders, joined with EXACT booleans so the meshes are manifold. That way `EdgeLineBuilder.find_feature_edges` (30°) traces real detail and no spurious seams. Low poly: there are hundreds of buildings.

| Group | Pieces |
|---|---|
| Windows (1 bay × 1 floor) | `WinPlain`, `WinMullion`, `WinShutter`, `WinLit` (+glow), `WinLitBlind` (+glow), `WinBand` (curtain-wall ribbon, towers), `WinBandLit` (+glow), `WinSmall` (house) |
| Wall | `PanelVent`, `Ledge` (2 m strip), `Cornice` (2 m), `Parapet` (2 m roof edge), `PipeV` (3 m run), `PipeTop` (elbow into the wall) |
| Attachments | `Balcony` (door window + slab + railing), `AC` (box unit + bracket), `FireEscape` (2 bays × 1 floor: platform, railing, stair), `FireEscapeTop`, `Awning` (+glow strip), `SignBracket` (+glow blade) |
| Ground floor | `DoorBay` (+glow lamp), `ShopOpen` (+glow window + sign band), `ShopShutter` (rolling shutter + glow sign band), `Lobby` (tower glass entrance, +glow) |
| Roof | `WaterTank`, `Antenna` (+glow beacon), `RoofAC` |
| Interior trim | `TrimPanel` (baseboard, chair rail, two panel mouldings), `TrimLight` (+glow light slot), `TrimPilaster` (3 m) |

## Godot side
- **`KitLibrary`** (`scripts/world/kit_library.gd`, static helper). It loads `kit.glb` once and builds one combined mesh per piece, with the role of each vertex in vertex `COLOR`:
  - Dark faces, minus the back faces lying on the wall.
  - Glowing edge lines. These are the 30° feature edges (`EdgeLineBuilder.find_feature_edges`) with collinear segments merged. Edges on the wall plane and depth edges under 0.1 m are pruned for wall pieces.
  - The `Glow_*` part.
  - Lines are **camera-facing ribbons** (4 verts and 2 tris per edge, against 36 verts per edge for `EdgeLineBuilder` prisms). `shaders/neon_kit_baked.gdshader` expands them in world space, so stretched strips keep a constant line width.
- **`KitBuilding`** (`scripts/world/kit_building.gd`, `@tool`, `extends NeonBox`). The box keeps its simple collision, its silhouette lines and its `line_color`. Exports:
  - `kit_style`: `TENEMENT`, `SHOP`, `TOWER`, `WAREHOUSE`, `HOUSE`, `WALL`, `INTERIOR`
  - `kit_faces`: bitmask of the faces to dress. 1 = +Z, 2 = −Z, 4 = +X, 8 = −X.
  - `kit_seed`, `accent_color` (glow colour for lit windows and signs), `lit_ratio`, `kit_roof`
  - `outer_style` / `outer_faces`: a second layout on other faces. A shell wall uses this for INTERIOR trim inside and a facade outside.
  - `kit_clear` (x0, x1, top): an along-face range kept free of pieces, e.g. around a big door box.
  - `get_kit_placements()` returns a deterministic list of `{piece, transform, color, glow}`, built from the size, style and seed.
  - Unbatched (in the editor, or with the batcher disabled), it draws its own pieces as one `MultiMeshInstance3D` per piece.
- **`StaticBatcher`** additionally gathers every KitBuilding's placements. For each 25 m cell and each piece it builds one **MultiMesh**, drawn in one draw call with one material (`neon_kit_baked`: faces, lines and glow together).
  - The line colour goes in the instance colour, which Godot multiplies into the vertex `COLOR` roles. The glow colour goes in the instance custom data.
  - MultiMeshes instead of merged vertex buffers: the district has about 5,000 piece instances (about 25M vertices if merged). This keeps memory and startup cost flat. Measured: the kit adds no measurable load time.
  - Cells get `visibility_range_end = kit_range` (default 100 m; the fog hides most of what lies beyond). Past it, a building falls back to its plain batched box.
  - The building's own box goes into the normal per-cell box batch as before.
- **Interiors:** `shell()` walls become `KitBuilding(INTERIOR)` slabs, dressed only on the face that points into the room.

## Generator API (`tools/neon_gen.py`)
- `kit(parent, name, pos, size, color, style, faces, accent=None, lit=0.25, roof=True, panel=0.25, seed=None)` emits a KitBuilding.
- `ring(..., kit_style=None, faces="out"|"in"|"both")` dresses ring buildings. Faces are relative to the block, so a ring's street side gets the details.
- `shell(..., trim=True)` adds interior trim.
- Seeds come from the generator's rng, so the output is stable.

## Tunables
- `kit_range`: 100 m.
- `KitLibrary.LINE_THICKNESS`: 0.022 m (box silhouettes stay at 0.03).
- `KitBuilding.GLOW_SCALE`: per-piece glow, e.g. 0.5 × accent for lit windows.
- `KitBuilding.DETAIL_DIM`: 0.8 (kit lines are a little dimmer than silhouettes).
- `lit_ratio` per area.
- `panel_lines`: 0.15 on dressed facades and 0 on trimmed interiors, down from 1.0 / 0.6, so the details read.

## Edge cases
- Faces under 2.6 m wide or under 3.2 m tall get no bays. Margins at the corners are at least 0.3 m.
- Protruding pieces (balconies, AC units, fire escapes) only go on bays at least 3 m up. Ground-floor pieces stay within 0.3 m of the wall, except awnings, which are at least 2.6 m up.
- Kit pieces have no collision. Navmesh baking and bullets use the box collider.
- Rotated boxes work, because placements are in box-local space.
- Moving boxes (group `dynamic`) are never KitBuildings.

## Testing
- **gdUnit `tests/test_kit.gd`:**
  - Placements are deterministic for a seed.
  - Every piece stays inside the facade (no bay past a corner, nothing above the roof except roof pieces).
  - The face mask is respected.
  - The batcher builds kit MultiMeshes per cell and hides the building's own pieces.
  - The compact line mesh has 8 verts per edge.
- **Headless:** the district and the prologue load clean, and `_check.tscn` runs every encounter (teleport into each Trigger, kill through HeadHitbox) plus the prologue mission.
- **GPU:** `tools/benchmark.gd` from the district viewpoints, before and after. Screenshots in `docs/screenshots/2026-11-02-kit-*.png`.

## Results (2026-11-02)
- **Kit size:** 36 pieces plus 11 glow parts. A 12 × 18 m tenement is about 136 placements and 66k verts. The district has 98 kit buildings, 4,954 instances and 613 cell MultiMeshes; the prologue has 84 buildings and 4,736 instances.
- **Benchmark** (RTX 2070, 1080p, `tools/benchmark.gd`, district viewpoints):

  | | FPS |
  |---|---|
  | Before (plain boxes) | 312–383 |
  | After | 270–318 (steady state) |
  | After, `nokit` | 308–361 |

  The kit costs about 0.4–0.6 ms of GPU time.
