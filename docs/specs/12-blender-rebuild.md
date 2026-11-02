# 12 — Full Blender rebuild (parallel art pass)

**Goal:** replace placeholder geometry with scripted Blender models in the locked styles, keeping every gameplay system working and performance at least 200 fps on the RTX 2070 at 1080p.

## Locked styles
- **Characters:** "angular clean" (DECISIONS #22). Low-poly even facets, every polygon edge glowing, dim inner fill, bright outline. Usually wearing armour, hats or accessories.
- **World, props, vehicles, viewmodel:** style A "Blueprint" (spec 11). Near-black faces, glowing feature edges (30°), per-area palettes.

## Workstreams (one git worktree / branch each, merged into main)
| Branch | Owns |
|---|---|
| `art/gear` | Shoot-off armour + hats/accessories for characters; enemy tiers; civilian variety |
| `art/kit` | Modular building kit (facades, windows, ledges, balconies, AC, pipes, fire escapes, awnings, doors) used by the level generators; the batcher handles kit meshes |
| `art/vehicles` | Family car (with interior), black SUV, motorcycles, helicopter, armoured truck; chase + wake use them |
| `art/props` | Prop library (market stalls, server racks, club gear, office furniture, dock gear, trees, park props) + a placement API; integrated into the park first |
| `art/hands` | Rhett's hands with fingers + pistol polish; reload and inspect animations |

Wave 2 (after merging): place props in the district and complex.
Out of scope (user, later): district layout as a route; the bug-fix pass.

## Wave 2 notes (from the props agent)
- Placement: `tools/neon_props.py` gives `prop(parent, name, pos, rot, color, ...)` and `tree(...)`. Model front (Blender +Y) is Godot −Z; `rot=(0,180,0)` faces +Z.
- Box → prop mapping:
  - District `stall()` → `market_stall` (lanterns built in); produce → `produce_crate`/`produce_pile`/`produce_melons` at y≈1.06; LightString+Bulb → `string_lights` (4 m segments); torii → `torii_gate`.
  - Hotel: reception → `reception_desk` ×2–3 (4 m each); Pendant → `pendant_lamp` (hang origin); planters → `planter`/`potted_plant`; sofas → `sofa`; Table+Cube → `coffee_table`.
  - Plaza benches → `bench`.
  - Club: Speaker → `speaker_stack`; DJBooth+Decks → `dj_booth`; Bar → `bar_counter` ×5 (rot 90) + `bar_stool`; shelf+bottles → `bottle_shelf` ×8.
  - Containers → `shipping_container`; crane → `gantry_crane` (scale ~1.2); bollards → `bollard`; boats → `small_boat`; plus `crate_stack`.
  - Complex: pod desk/monitor/chair → `office_desk`/`office_chair`; partitions → `cubicle_partition`; printer/cooler/locker → `printer`/`water_cooler`/`filing_cabinet`; racks+LEDs → `server_rack` ×~8 per row (rot 90); trays → `cable_tray`; exec bench/plant → `bench`/`potted_plant`; office sofa/side/table → `sofa`/`armchair`/`coffee_table`; target desk → `office_desk` (scale ~1.5); courtyard lamps → `lamp_post`. Stay boxes: bookshelf, jersey barriers, rail signal.
- StaticBatcher: accept NeonProp as well as NeonBox (same accessors); props with a custom `glow_color` also add `get_glow_instance().mesh` to the line bucket.
