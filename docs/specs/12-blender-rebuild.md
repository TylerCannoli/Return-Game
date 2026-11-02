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
