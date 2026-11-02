# 08 — District (W3): DRAFT for review

> **Status: draft proposal written overnight; needs the user's decisions.** Nothing here is locked; it's a starting point to react to.

## Frame (locked)
One open district, ~150 × 150 m, split into areas with distinct neon palettes (DECISIONS #3, #5). Built from `NeonBox` blockout plus Blender props later.

## Proposed areas (6), with palettes chosen to be distinct from each other
| Area | Feel | Palette | Gameplay role |
|---|---|---|---|
| **The Alley** (existing test room, grown) | Tight back-streets | Magenta → violet → cyan | Tutorial and first fights |
| **Night Market** | Stalls, lanterns, crowds (`art-target-market.png`) | Pink + warm amber | Close-quarters fights among stalls |
| **Zenith Hotel** | Lobby + mezzanine (`art-target-interior.png`) | Violet + electric blue | Interior mission, vertical fights |
| **Rail Yard** | Elevated tracks, containers | Acid green + teal | Long sightlines, flanking |
| **Plaza** | Open square, giant sign tower | White-gold + cyan | Big set-piece fight / finale |
| **Docks / Canal** | Water edge, cranes | Deep blue + orange | Escape route, final mission |

**Enemy colour per area** follows the contrast rule, e.g. orange-red in the Alley, cyan enemies in the Night Market, red in the Rail Yard.

## Proposed layout
- A 3 × 2 grid of ~50 m blocks joined by streets 8–12 m wide and narrow alleys 3–5 m wide.
- The Plaza in the centre; every area within one or two streets of it.
- Building heights of 8–30 m. Alleys feel enclosed; the Plaza feels open.

## Tech (no decisions needed)
- **Static batching** (`StaticBatcher`): merge each block's `NeonBox` meshes into one face mesh and one line mesh, with colours baked into vertex colours. This cuts draw calls by 10–50×. (Started overnight; see below.)
- Visibility ranges past ~70 m (the fog already hides them), plus occlusion culling for buildings.
- One navmesh for the whole district, baked once and saved as a resource.

## Questions for the user
1. Do these six areas and names work, or do you have places in mind?
2. Which area do missions start in, and where does the story end?
3. Any must-have landmarks (sign tower, train, hotel)?
