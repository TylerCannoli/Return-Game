# Devlog

Running notes for the Week 5 documentary. Newest first. Screenshots are in `docs/screenshots/`.

## 2026-12-12: pause menu
- Esc now pauses anywhere (`PauseMenu` autoload, spec 24): Resume, Restart checkpoint, Quit to desktop, drawn in the shop's neon style. The world, physics and the player freeze; music ducks. 185 tests passing.

## 2026-11-02 (evening): the full Blender rebuild, five agents at once
- Character style locked by the user after five iterations (faceted realism → smooth → lined → outline → angular): **angular clean**, an even low-poly body with glowing polygon edges, a dim fill and a bright outline.
- Five parallel agents, each in its own git worktree, then merged: shoot-off armour + hats (grunt / armored / heavy tiers); a modular facade kit on every building (270–318 fps); a 51-prop library (park rebuilt); every vehicle, including a car interior and the wreck; Rhett's cyber hands with slide, reload and inspect animations. 69 tests passing after the merge.

## 2026-11-02 (day): the prologue, "The Last Job"
- The story arrived: a highly trained assassin with powerful cyberware (Surge is his cyberware). His last job is to fight through a government complex and kill the man behind the desk. Then the game cuts to him and his family.
- `tools/gen_complex.py` builds a 7-room complex in a cold white, ice-cyan and steel palette: checkpoint courtyard → lobby atrium with mezzanines → security corridor → server hall → office floor → executive corridor → the target's office, with the city behind a glass wall.
- A mission system (objectives, waypoint, red locked doors that slide open when a room is clear, checkpoints, end card). The target sits at his desk and raises his hands as you approach.
- Verified by a scripted playthrough: every door opens in order, and "THE LAST JOB" fades in 2.5 s after the kill. 327–360 FPS.

## 2026-11-02 (morning): the district
- The user approved the area plan from their phone and asked for a nightclub. The look was planned first, as a page with neon sketches of each area (`docs/district-plan.html`), and then built.
- `tools/gen_district.py` generates the whole 150 × 150 m district: 644 blockout boxes in 7 areas plus the Plaza, merged into ~60 cells. **283–364 FPS** on the RTX 2070 from any viewpoint.
- **PRISM nightclub:** light-up dance floor driven by a `beat` shader global, two sweeping laser fans, a mirror ball, a strobe that lights volumetric haze, pulsing speaker cones, and a synthesised 124 BPM loop. All of it runs on world time: in Surge the lasers freeze mid-sweep and the music drops to a deep throb (pitch = time scale).
- One fight per area, each with its own enemy colour (orange-red Alley, cyan Market, red Plaza finale, amber Hotel, magenta Rail Yard, acid-yellow Club, green Docks). All 7 verified headless: spawn, move, clear.

## 2026-11-02 (night, later): W3 prep, static batching
- `StaticBatcher` merges every blockout box into 2 meshes per 25 m cell. 3,000-building stress test: **122 → 211 FPS, 2,932 → 139 draw calls, CPU render time 5.4 → 0.4 ms**. It looks identical.
- First version rendered *nothing*: Godot packed arrays are value types, so appending through a dictionary lookup appended to a temporary copy. Caught by the benchmark (draw calls didn't add up), and now covered by a regression test.
- Drafted the W3 district spec (`docs/specs/08-district-DRAFT.md`), with 6 proposed areas, for review.

## 2026-11-02 (night): Week 2 combat, first pass
Built while the player-director slept, 02:50–03:30.
- **Pistol:** hitscan, 12-round magazine, neon viewmodel (lavender lines). Shooting runs on the player's clock, so Surge never slows your trigger finger. Tracers, sparks and casings run on world time, so during Surge your own tracers hang in the air.
- **Grunt:** a faceless glass mannequin built from 6-sided primitives with flat normals. It glows from inside and is brighter at the silhouette. Orange-red, to contrast with the magenta/cyan alley.
- **Shatter:** every triangle of the body becomes a shard, mapped exactly onto its facet, so the body breaks apart along its real edges. One draw call for the whole burst. In Surge the shards hang around you (`2026-11-02-shatter-surge.png`).
- **AI:** reposition → aim (the gun glows: a 0.55 s telegraph) → fire a visible tracer you can dodge → cool down.
- **Loop:** 3 waves (2/3/4 grunts), death → restart, room clear → replay. HUD for health, ammo, Surge, waves and damage direction.
- **Placeholder audio:** synthesised in Python. In Surge, world sounds slow and muffle while your gunshots stay crisp.
- **Bug of the night:** to stop the gun clipping into walls, the line shader learned to squash depth by writing `POSITION`. Godot then skipped its normal transform for *every* object using that shader, and the entire city vanished. Fixed with separate viewmodel shader variants (`.gdshaderinc` + `#define`).

## 2026-11-02 (evening): benchmark on the RTX 2070
- Room: 314 FPS. 3,000 district-scale buildings: 133 FPS. The GPU is never the limit (≤ 4.5 ms per frame); draw calls are. The plan is to merge meshes per building in W3.
- Found two latent bugs: 4× MSAA had never actually been enabled (the editor rewrote `project.godot`), and per-object colour slots ran out at ~1,000 boxes.

## 2026-11-02 (evening): Surge
- Hold Q: the world drops to 0.1×; the player moves at exactly 1.25× real speed (verified to 3 decimals). The player runs on its own clock: `player_dt = delta × m / k`.
- Showcase bolts and spinning cubes made the slow-down visible before enemies existed.

## 2026-11-02 (afternoon): Week 1 in a day
- Neon look: edge lines are real geometry (feature-edge prisms), so they bloom *and* reflect in the wet floor. A screen-space outline wouldn't reflect.
- The test alley and FPS controller. Reaction on first run: "that looks freaking awesome".
