# 01 — Neon look + test room

**Goal (W1):** one room — a slice of the alley in `docs/reference/art-target.png` — that looks like the reference in the game window and doubles as a movement test space.

## Approach
- **Edge lines = real geometry.** `EdgeLineBuilder` (`scripts/rendering/edge_line_builder.gd`) takes any `Mesh`, finds *feature edges* (boundary edges, or edges whose two faces meet at more than `angle_threshold`, default 30°), and builds a thin square prism along each one. Coplanar triangle diagonals are skipped, so a box gives exactly 12 edges.
  - Because the lines are geometry with an emissive material, they **bloom and show up in SSR floor reflections**, which is the core of the look.
  - The same builder will run on Blender imports later (gun, enemies, props).
- **Line material:** `shaders/neon_line.gdshader`, emissive, with an `instance uniform line_color`, so every object can have its own colour from one shared material.
- **Faces:** near-black, rough-ish (`assets/materials/neon_face.tres`).
- **`NeonBox`** (`scenes/world/neon_box.tscn`) is the blockout building block: a `StaticBody3D` with exported `size`, `line_color`, `line_thickness`, `solid_glow` (whole box glows; used for lanterns and signs) and `collide`. Its origin is at the **base centre**, so you place it on the floor at y = 0. It is `@tool`, so it previews in the editor.
- **Floor:** `shaders/neon_floor.gdshader`, glossy black with a world-space glowing grid (2 m cells). The line colour fades between two colours along world X, so the floor picks up the area palette.
- **Environment:** `scenes/world/neon_environment.tres` (black background, glow, SSR, violet fog, ACES). 4× MSAA keeps thin lines from shimmering.

## Room layout (`scenes/world/test_room.tscn`)
- The alley is 10 m wide (x −5..5) and about 31 m long (z 12 → −19). It is closed at both ends.
- **Left side** is magenta, shading to violet further away. **Right side** is cyan, shading to blue. The far wall is violet, which gives the left-to-right colour split from the reference.
- Dressing: a dumpster, a pipe, a balcony with a railing, a vertical neon sign, and pendant lanterns.
- **Movement test features:** crate steps at 0.5, 1.0 and 1.5 m (jump test), a raised ledge, and a low overhang at 1.3 m clearance (crouch test).

## Tunables
`line_thickness` (default 0.03 m), line energy, floor `cell_size`/`line_width`/`roughness`, glow strength/bloom, fog density.

## Done when
- The project runs with zero errors.
- A screenshot of the room sits plausibly next to the reference: glowing edges, bloom, floor reflections, haze, and a magenta→cyan split.

## Testing
- Headless validation must be clean.
- `tools/capture_screenshot.gd` renders the main scene with the Windows build to a PNG, to compare against the reference.
- When gdUnit4 arrives (W2), add unit tests for `EdgeLineBuilder`: box → 12 edges, plane → 4 boundary edges.
