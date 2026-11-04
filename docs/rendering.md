# Rendering: floors, lighting, environments (rules + inventory)

Spec 20 task 1 asked for a rendering inventory; this is it, plus the rules that came out of the
lighting overhaul of 2026-11-03 (branch `feat/lighting`). New levels (prologue, market, …) should
follow the rules here. The locked look is unchanged (DECISIONS #5, #9, #22, #27): black void,
glowing edge lines on dark geometry, reflective floors, fog, bloom.

## 1. Floor scheme

| Where | Floor | Helper |
|---|---|---|
| Outdoors: roads, squares, alleys, open ground, car parks | line-free **wet asphalt** (`neon_paving` pattern 1) | `floor_plane(..., paving=1)` |
| **Sidewalks only** (and park footpaths) | the dark floor with the glowing **square grid**, kerbs on the road side | `sidewalk(...)` |
| **Inside buildings** | grid **variants** per room (tile size, colour, weight, pattern) | `interior_floor(...)` / `floor_plane(..., variant=...)` |
| Lawns | matte grass (pattern 3) | `floor_plane(..., paving=3)` |

### API (`tools/neon_gen.py`)

```python
floor_plane(name, x0, x1, z0, z1, col_a, col_b, y=0.004, energy=0.7, cell=None, surface=None,
            paving=None, params=None, variant=None, line_width=None)
#   paving=1          wet asphalt (params={"puddle_amount": 0.0} = dry, e.g. the park road)
#   paving=None       grid (neon_floor), exactly as before when variant is None
#   variant=          "grid" | "offset" | "panels" | "hex" | "major"   (shader variants 0-4)
#                     or an INTERIOR preset: "tile", "lobby", "office", "plank", "brick", "hex", "service"
#   cell / line_width override the preset; params= adds/overrides shader uniforms.

sidewalk(name, x0, x1, z0, z1, col_a, col_b=None, kerb="", kerb_color=None, energy=0.5, cell=None,
         variant=None, y=0.012, surface="concrete", kerb_h=0.14, kerb_w=0.25, parent="Floors", params=None)
#   kerb: the edges facing a road: "n" (z0 edge, -Z), "s" (z1, +Z), "w" (x0), "e" (x1). Kerbs are
#   visual NeonBoxes without collision (the ground stays flat for the player and the navmesh).
#   Default look (SIDEWALK preset): 1.5 m square slabs, 3 cm lines, slight per-slab variation.

interior_floor(name, x0, x1, z0, z1, col_a, col_b=None, kind="lobby", y=0.006, energy=0.55, surface="tile", **kw)
```

Interior presets (`INTERIOR`): `tile` 1 m grid (labs, bathrooms, server rooms) · `lobby` 3 m panels
with an inset border · `office` 4 m major grid with a faint 1 m minor grid · `plank` 0.5 × 2 m
offset boards · `brick` 0.6 × 1.2 m running bond · `hex` 1.2 m hexagons · `service` 2 m panels,
heavy inset (tunnels, back rooms). Examples: the Alley tunnel (`service`, teal), the district hotel
lobby (`lobby`), the PRISM club (`major`), the market (pachinko `tile`, clinic `lobby`, arms dealer `service`,
bar `plank`, Neon Mile `sidewalk()`), the prologue (lobby and elevator lobby `lobby`, offices `office`, sky lobby
and executive corridor `plank`, target office `panels`, street `sidewalk()`).

Layering: ground asphalt at y 0–0.004, roads 0.006–0.008, sidewalks 0.012, interiors 0.006–0.01
above any block floor. Overlapping planes must differ in `y` (the park paths are staggered by 2 mm).

### Shader notes
- `shaders/floor_common.gdshaderinc` is shared by `neon_floor` and `neon_paving`: an integer hash
  (precision-safe at any distance), fbm whose octaves fade below ~2 px, coverage-correct grid lines
  ("pristine grid"), specular AA (`fc_spec_aa`) and the floor light model `fc_floor_spec`.
- Both floor shaders have a custom `light()`: Lambert diffuse plus GGX specular where analytic lights
  never see roughness below 0.14–0.17 (no one-pixel fireflies on mirror puddles; SSR still uses the
  real roughness) and the lobe is **stretched along the view direction** (`streak`), so a lamp on
  wet ground is a soft vertical streak with a faint pool around it, as on a real wet street.
- Asphalt uniforms: `puddle_amount` (0 dry … 0.45 after rain), `wet_gloss` (film between puddles),
  `fill_glow` (0.006: faint self-light tinted by the floor's palette so the ground never goes
  pitch black). Grid uniforms: `variant`, `cell_size`, `line_width`, `tile_aspect`, `inset`,
  `minor_div`, `minor_energy`, `tile_variation`, `surface_roughness`, `light_streak`.

## 2. Lighting rules

1. **One key light per space.** Every alley, courtyard, room and street block gets at least one
   OmniLight next to a visible source (lamp, sign, tube, fire): the light must have a glowing
   object that explains it. No light without a source, no glowing lamp near the player without a light.
2. **Ranges and energies.** Wall lamps / tubes: energy 0.8–1.2, range 7–9, 0.4–0.7 m from the
   wall. Street lamps: 1.3–1.8, range 11–16, under the lamp head (4–6.5 m). Fires: `FireFx` 1.6–2.6.
   Spots only for doorways (≤ 1.6). `omni_attenuation` 1.2; shadows off everywhere (performance).
   Leave `light_size` at 0 (it turns highlights into big discs) and `light_specular` at default.
3. **Accent colours.** Lights take the colour of their source (sign colour, sodium `ffb347`,
   warm lamp `ffc27a`, cream `fff4d6`); the area palette comes from the lines and signs.
4. **No isolated blobs.** Space key lights so pools almost touch along the walking line (≤ 2×
   range apart on streets; alternate sides on long roads); the asphalt's `fill_glow` and the
   reflections carry the gaps. Don't place a light so its pool lands on a bare wall at head height.
5. **Budget.** Clustered lights are cheap per light but every lit floor pixel pays for each light
   overlapping it: keep ≤ ~8 lights overlapping any spot, ranges as small as reads well. The chase
   downtown is the reference: one 13 m lamp light per 40 m of road, alternating sides.

## 3. Environments

All night scenes (alley, wake, district, market, prologue: the prologue adds `altitude_fog.gd` height-thinning) share `scenes/world/neon_environment.tres`; the chase and park have their own
(dusk sky). Changes in this pass are marked ★.

| Setting | neon_environment (alley, wake, district, prologue) | chase_environment | park_environment |
|---|---|---|---|
| Background | black colour | sky_gradient (dusk) | sky_gradient (sunset) |
| Ambient | colour (0.1, 0.05, 0.16) × 0.4 | (0.2, 0.12, 0.2) × 0.5 | (0.2, 0.12, 0.2) × 0.5 + Sun 0.5 |
| Tonemap | ACES, white 6 | ACES, white 6 | ACES, white 6 |
| Glow | levels 2–6, intensity 1.4, bloom 0.08, additive, HDR threshold 1 | 1.2 | 1.2 |
| Fog | violet (0.1, 0.03, 0.18), density 0.025 | (0.32, 0.16, 0.3), 0.0028, aerial 0.6 | same as chase |
| SSR | ★ 64 steps (was 128), fade in 0.15 / out 2.0, depth tolerance 0.4 | ★ on everywhere, 48 steps (the chase's floor is 75 fps, DECISIONS #33; StaticBatcher prop 260 m / small 130 m / kit 360 m + 40 m fade, so detail no longer pops in late) | ★ 64 steps (was 96), tolerance 0.5 |
| Volumetric fog | ★ off (was on at density 0: paid for, invisible) | off | off |
| SSAO / SSIL / SDFGI | off (dark faces gain nothing; ~1 ms each) | off | off |

Rules: keep ACES (AgX washes neon toward white); glow starts at level 2 so thin lines stay crisp;
SSR depth tolerance ≥ 0.4 so thin edge lines reflect; fog density 0.02–0.03 for enclosed night
areas, ≤ 0.005 for long sightlines with a sky. **SSR costs ~1.1 ms at 1080p regardless of step
count** (the cost is the buffers and blur, not the march): where a scene can't afford it everywhere,
use `SsrZone` (`scripts/world/ssr_zone.gd`, region = X/Z `Rect2`; it works on a private copy of the
Environment, so other scenes are unaffected).

## 4. Area palettes and enemy colours

| Area | Palette (lines / signs) | Lights | Enemies |
|---|---|---|---|
| Alley: back alley | magenta `ff26d9`, violet `9933ff`, cyan `1accff`, walls `5a3d8c` | warm lamps `ffc27a`, sign colours | `ff5a1a` |
| Alley: kitchen court | fire orange `ff7a2a`, violet | barrel fire, door spot `ffc27a` | `ff5a1a` |
| Alley: Sixth Arterial | sodium `ffb347`, white `e6ecff`, walls `8a6a4a` | sodium lamps every 18 m both pavements | `ff3fb4` |
| Alley: Underpass Nine | teal `2ee6c8`, walls `2a6a66` | teal strip lights (some dying) | `ff5a1a` |
| Alley: market mouth | gold `ffd36b`, pink `ff4fa3` | string-light omnis | — |
| Chase: shanty | shack pastels, gold `ffc861` | fires, work light | — |
| Chase: downtown | magenta, violet, cyan | cream lamps `fff4d6` (alternating, 40 m) | — |
| District: alley / club / market / hotel / rail / plaza / docks | per `gen_district.py` `P` (alley `ff26d9 9933ff 1accff`, club `b026ff ff2e9a 4dff6a`, market `ff4fa3 ffb13b ff7a3d`, hotel `8c4dff 3d7bff e8e4ff`, rail `39ff7a 14d9c4 c8ff3d`, plaza `ffd36b fff4d6 2ee6ff`, docks `1e5bff ff8a1e 7fe9ff`) | lamp-post lights in each area's accent | alley `ff5a1a`, club `ffe53d`, market `33e0ff`, hotel `ffb020`, rail `ff3da5`, plaza `ff2e3d`, docks `3dff8a` |
| Prologue complex | white `e6f2ff`, ice `73d9ff`, steel `4073e6`, gold `ffd98c`, alarm `ff2633` | per-room key lights (ice, white, gold), amber street lamps, alarm omnis | `ff7319`, elite `ffcc40` |
| Night Market | pink/amber/orange, paper lantern `LANTERN`; the Mile violet/hot pink/green | lantern omnis along the row, the lantern tree (2.5, 22 m), per-shop key lights | per spec 22 |
| Park | gold, peach, mint, sky, cream, lavender | the Sun (directional, 0.5) | — |

## 5. What was wrong with the wet asphalt (diagnosis, 2026-11-03)

1. **Blocky squares in every light pool**: the noise hashed `sin()` of world coordinates; past a few
   tens of metres float precision turned the grain and puddle masks into hard-edged blocks. Fixed
   with an integer hash (`lit_pair_alley_3`, `lit_pair_park_3`).
2. **Puddles read as holes**: hard 0.06-wide puddle edges, albedo halved and roughness 0.01, so a
   puddle cut a black shape out of each light pool and reflected black void where SSR missed. Now
   soft edges, a damp halo, a glossy film everywhere and `fill_glow`.
3. **Lamps as hot discs / fireflies**: point-light highlights on near-mirror puddles. Fixed by the
   floor light model (min roughness for analytic lights, view-stretched streak, soft pool).
4. **Shimmer**: per-pixel grain at 6 cycles/m on the roughness aliased in motion; octaves now fade
   with pixel footprint and roughness gets specular AA.
5. **Blown-out sun streak on the dry park road**: specular 1.0 on dry asphalt; dry asphalt now uses
   0.35 and no puddles when `puddle_amount` = 0.
6. **Pitch-black ground between lights / no lights at all**: the district and chase had no omni
   lights (only emissive lamps); lamps now carry key lights.
7. **Chase road flat brown**: SSR off for performance, so the road only reflected the sky. SSR is
   back where the car slows down (the hard left, the side street, the crash and the wake) via
   `SsrZone`; the shanty and downtown runs keep the sky reflection plus the lamp streaks (SSR there
   cost 1.1–1.7 ms and dropped them below 200 fps).

## 6. Benchmarks (1080p, `tools/benchmark.gd`, RTX 2070)

**Final run (quiet GPU, interleaved A/B against main 313bee3 with the market and prologue reworks)**.
Spots: alley start (0,1.5), fire escape (31,-55), street (20,-95 yaw -60), street long (-30,-98 yaw -90),
district plaza (0,25), chase t=33; market square entrance (0,-42 yaw 180), busiest square view (0,-44 yaw 0),
Neon Mile (0,-90) and the Volt (0,-120); prologue lobby (spawn), lobby with 12 alert grunts (`grunts=12`),
data hall (0,-26), sky lobby (-34,60,-70).

| Spot | main (3 runs) | feat/lighting (3 runs) | median |
|---|---|---|---|
| alley_start | 216 / 217 / 216 | 226 / 225 / 225 | 216 → 225 |
| alley_fireescape | 211 / 210 / 210 | 219 / 219 / 219 | 210 → 219 |
| alley_street | 200 / 200 / 199 | 204 / 205 / 205 | 200 → 205 |
| alley_street_long | 193 / 193 / 192 | 197 / 198 / 201 | 193 → 198 |
| district_plaza | 242 / 242 / 242 | 233 / 233 / 233 | 242 → 233 |
| chase_t33 | 301 / 302 / 301 | 267 / 269 / 273 | 301 → 269 |
| market_square_entrance | 238 / 239 / 238 | 250 / 251 / 250 | 238 → 250 |
| market_square_busy | 205 / 207 / 206 | 212 / 213 / 212 | 206 → 212 |
| market_mile | 210 / 210 / 210 | 213 / 217 / 216 | 210 → 216 |
| market_mile_volt | 215 / 215 / 211 | 224 / 223 / 223 | 215 → 223 |
| prologue_lobby | 247 / 251 / 251 | 256 / 265 / 264 | 251 → 264 |
| prologue_datahall | 210 / 213 / 214 | 221 / 225 / 226 | 213 → 225 |
| prologue_skylobby | 243 / 241 / 241 | 252 / 251 / 252 | 241 → 252 |
| prologue_lobby_12grunts | 207 / 207 / 208 | 216 / 218 / 217 | 207 → 217 |

Everything is ≥ 200 fps except the alley street long view, which was 192 on main (geometry-bound; the change
gains ~5). Costs: the district plaza (−9, the 15 lamp lights) and the chase downtown at t 33 (−32 from 301 to
269, the alternating lamp lights): both far above the bar. The market and prologue gain 3–5 % from the cheaper
floor shaders.

**Earlier run (noisy GPU, other desktop load)**, kept for the scenes not re-run above:

Interleaved A/B: each spot was run base, new, base, new, base, new (main checked out in a scratch
worktree with the same import cache), so drift on the machine hits both sides equally. The GPU was
noisy that session (other desktop load: the same build swung 106–177 fps at one spot), so read the
medians and compare columns rather than trusting single numbers. An earlier quiet run of main gave:
alley start 208, fire escape 210, street 201, street long 177, tunnel 203, chase t8/22/33 220/215/301,
wake 238, district market/plaza 236/244, park 312/326, prologue 240.

| Scene / spot | main 6ebc991 (3 runs, fps) | feat/lighting (3 runs, fps) | median before → after |
|---|---|---|---|
| Alley: start (0,0,1.5) | 199 / 217 / 207 | 224 / 224 / 151 | 207 → 224 |
| Alley: fire escape (31,-55) | 177 / 117 / 106 | 128 / 66 / 129 | 117 → 128 |
| Alley: street (20,-95, yaw -60) | 104 / 89 / 100 | 172 / 127 / 205 | 100 → 172 |
| Alley: street long view (-30,-98, yaw -90) | 191 / 192 / 147 | 200 / 174 / 193 | 191 → 193 |
| Alley: tunnel (66,-114) | 265 / 269 / 278 | 278 / 253 / 243 | 269 → 253 |
| Chase t=8 (shanty) | 209 / 232 / 252 | 229 / 237 / 247 | 232 → 237 |
| Chase t=22 (bike jump) | 214 / 216 / 206 | 210 / 211 / 205 | 214 → 210 |
| Chase t=33 (downtown, heli) | 273 / 240 / 226 | 257 / 255 / 255 | 240 → 255 |
| Chase t=38 (turn, SSR zone) | 176 / 174 / 175 | 204 / 190 / 208 | 175 → 204 |
| Wake (crash site, SSR zone) | 238 / 238 / 240 | 240 / 238 / 237 | 238 → 238 |
| District: market (26,0) | 206 / 233 / 186 | 188 / 234 / 212 | 206 → 212 |
| District: plaza (0,25) | 226 / 194 / 233 | 223 / 215 / 188 | 226 → 215 |
| Park: start | 214 / 255 / 166 | 335 / 282 / 317 | 214 → 317 |
| Park: road | 203 / 288 / 233 | 147 / 324 / 273 | 233 → 273 |
| Prologue (read-only) | 216 / 224 / 242 | 223 / 223 / 254 | 224 → 223 |

Reading: the floor/lighting changes are cost-neutral within noise everywhere (the district rows
are a re-run after halving its lamp lights to 15: with one light per lamp the plaza lost ~15 fps). The new floor shaders are cheaper
than the old ones (park +60–80 fps: the old asphalt/grass fbm used sin() hashes). Spots that fall
under 200 do so on main too (fire escape and the street are the alley's worst views: geometry, not
floors); they belong to the deferred performance pass.

## 7. Checking

Captures: `tools/capture_screenshot.gd` (see CLAUDE.md). Look at each floor from eye height at
2–3 angles, one view toward a lamp (the streak), one toward a sign (the reflection), one long view
(shimmer/moiré), and compare against `docs/reference/`.

## 4. Readability grade (test, 2026-11-03, Alley only)

The user found the neon "too much and hard to tell apart": every line glowed at the same strength.
`ReadabilityGrade` (`scripts/world/readability_grade.gd`, a node in `scenes/levels/alley.tscn`) ranks
brightness through global shader uniforms whose defaults leave every other scene unchanged:

| Uniform | Meaning | Alley test value |
|---|---|---|
| `neon_tiers.x` | architecture lines (batched NeonBox lines, kit lines) | 0.35 |
| `neon_tiers.y` | prop outlines (batched NeonProp lines) | 0.4 (user: street-level objects a little brighter) |
| `neon_tiers.z` | glow parts (signs, lamps, solid-glow boxes, kit glow) | 1.0 |
| `neon_tiers.w` | panel lines on faces | 0.5 |
| `neon_fade` | distance fade for architecture + props: near 12 m, far 45 m, floor 0.3 (glow exempt) | on |
| `neon_vm` | first-person model brightness | 0.6 |

Bloom threshold rises from 1.0 to 1.3 while the grade is on, so only the bright tiers bloom.
Unbatched lines (doors, tubes, anything `dynamic`), enemies, crowds and VFX are untouched, so enemies
become the brightest saturated thing in the frame. The tier is carried in the alpha of the
StaticBatcher's line colours (`TIER_ARCH/PROP/GLOW`). Pass `nograde` as a user arg to capture the old
look. Cost: none measurable (225 fps either way at the Alley start, 1080p).

### Fill pass (same test, 2026-11-04)
The dimmed Alley looked bare, so the user asked for all four of these (each switchable for comparisons
with the user args `nowalls`, `nosky`, `norain`, `nolived`; `nograde` turns everything off):
- **Lamp-lit walls** (`shaders/wall_grime.gdshaderinc`, global `neon_wall`): faces and kit facades get
  a dim concrete albedo (0.18) with blotches, rain streaks and a damp, glossier foot, so lamps paint
  pools on them. Included by `neon_face` (not the viewmodel) and `neon_kit_baked`.
- **Night sky** (`shaders/city_sky.gdshaderinc` on `CitySkyDome`, a camera-following inverted sphere):
  horizon haze, lit clouds plus a thin veil, two skyline layers with windows and red beacons, flying
  cars. Not a `Sky` resource: its radiance pass re-rendered every frame because the clouds move.
- **Rain** (`RainFx`): GPU streaks stopped by roofs (a camera-following heightfield), splashes, and
  the `rain_ripples` global that adds ripple rings to wet asphalt (`neon_paving`, pattern 1).
- **Lived-in details** (`gen_alley.py`, group `LivedIn`): procedural paper posters (`poster.gdshader`,
  lit, not emissive), hologram ads (`holo_ad.gdshader`, glow tier), string lights, extra laundry,
  dripping AC units (`DripFx`).

Cost: about 0.3-0.5 ms GPU at 1080p. Alley views measure 190-219 fps with everything on versus
209-225 without (the GPU was shared during measurement, so runs varied by ~30 fps). If it must clear
200 everywhere, thin the rain first (`RainFx.amount`).
