# 08 — District (W3)

> **Status: approved by the user 2026-11-02** ("You have permission to start"). Visual plan: `docs/district-plan.html`.

## Frame (locked)
One open district, ~150 × 150 m, split into areas with distinct neon palettes (DECISIONS #3, #5). Built from `NeonBox` blockout plus Blender props later.

## Proposed areas (7 + Plaza)
The visual plan, with sketches, palettes and a map, is in `docs/district-plan.html`, also published as an artifact for phone review. Summary:

| Area | Palette | Enemy colour | Landmark | Gameplay role |
|---|---|---|---|---|
| **The Alley** (start) | Magenta · violet · cyan | Orange-red | Courtyard "ホテル" sign | Tutorial fights |
| **Nightclub "PRISM"** (new) | UV purple · hot pink · laser green | Acid yellow | 20 m vertical PRISM sign | Infiltration to the VIP mezzanine; Surge freezes lasers/strobes |
| **Night Market** | Pink · amber · lantern orange | Cyan | Amber torii gate | Close quarters among stalls |
| **Zenith Hotel** | Violet · electric blue · lavender | Amber | 30 m logo tower | Interior, vertical fights |
| **Rail Yard** | Acid green · teal · lime | Magenta | Passing train | Long sightlines, flanking |
| **Plaza** (centre) | Gold · white-gold · cyan | Red | Colour-cycling sign tower | Hub and finale |
| **Docks & Canal** (south edge) | Deep blue · sodium orange · ice | Green | Gantry crane over the canal | Escape and final mission |

## Proposed layout
- North row: Rail Yard · Zenith Hotel · Nightclub. Middle row: Alley · Plaza · Night Market. South: Docks & Canal along the full width.
- Blocks of ~45–50 m; streets 8–12 m; alleys 3–5 m. Heights from 8 m (Alley) to 30 m (around the Plaza).

## Nightclub tech needs
A `BeatClock` autoload (BPM-driven) for the dance-floor tile shader, speaker pulses and strobes; emissive laser beams; a `FogVolume` for interior haze. All of these must freeze correctly under Surge (world time).

## Tech (no decisions needed)
- **Static batching** (`StaticBatcher`): merge each block's `NeonBox` meshes into one face mesh and one line mesh, with colours baked into vertex colours. This cuts draw calls by 10–50×. (Started overnight; see below.)
- Visibility ranges past ~70 m (the fog already hides them), plus occlusion culling for buildings.
- One navmesh for the whole district, baked once and saved as a resource.

## Open questions (defaults applied until the user says otherwise)
1. Keep all seven areas, or cut, rename or swap any?
2. Story flow: Alley start → Plaza finale → Docks escape (default).
3. Nightclub: is "PRISM" the right name and vibe (mid-game infiltration)?
4. Landmarks to add or change?

## Build plan
1. `tools/gen_district.py` generates `scenes/district/district.tscn`: block layout, per-area floors, a perimeter ring, every area's blockout, and invisible boundary walls. `scenes/main.tscn` loads the district; the old test room stays as `scenes/test_room_main.tscn`.
2. A `StaticBatcher` for the whole district; moving and colour-cycling props go in group `dynamic`.
3. One encounter per area (`Encounter`: a trigger volume that starts a `WaveSpawner`), with that area's enemy colour.
4. Nightclub tech: `WorldClock` (world-time shader global) + `BeatClock`, dance-floor tile shader, lasers, strobe, haze, a club music loop.

## Coordinates (metres; north = −Z)
| Block | X | Z |
|---|---|---|
| Rail Yard | −72 … −30 | −72 … −30 |
| Zenith Hotel | −21 … 21 | −72 … −30 |
| Nightclub | 30 … 72 | −72 … −30 |
| Alley | −72 … −30 | −21 … 21 |
| Plaza | −21 … 21 | −21 … 21 |
| Night Market | 30 … 72 | −21 … 21 |
| Docks (quay) | −72 … 72 | 30 … 58 |
| Canal (water) | −75 … 75 | 58 … 75 |
Streets are 9 m wide, at x ∈ [−30, −21] and [21, 30], and z ∈ [−30, −21] and [21, 30]. The player starts in the Alley at (−51, 0, 10), facing north.
