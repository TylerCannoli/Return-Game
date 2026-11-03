# 22 — The Night Market (first pass)

Status: first pass built (user brief 2026-11-03). Follows the Alley (spec 21): the Alley's underpass exit loads
this level. It ends at the Plaza gate with an end card; `next_scene` stays the district until the Plaza/hotel exist.
**All story lines in `scripts/market/market_story.gd` and the shop/keeper lines in `tools/gen_market.py` are
placeholders for the user to rewrite.**

## The brief (user, lightly cleaned)
> The market starts by entering the large market square full of civilians, with shops for buying bionic upgrades,
> weapons and ammo, and a bar that isn't a combat location, where the protagonist can search for information and
> maybe find allies through little side tasks (find a collectable somewhere). The market is a full path location: the
> big square full of people, including enemies, but not all of them are with Garett, and they won't attack until
> shit hits the fan. We search and ask around. A neon-lit party district full of people hanging out, listening to
> music, a couple of homeless people, adverts and neon signs on the walls; that street leads to the plaza.

## Route (forward is −Z; `tools/gen_market.py`)
| # | Space | What happens |
|---|-------|--------------|
| 1 | **Underpass mouth** (z 14..0) | Rhett arrives out of the Alley's tunnel. Torii gate, NIGHT MARKET board. |
| 2 | **Lantern Row** (x ±6, z 0..−34) | A long stall street: 9 stalls, lantern strings every 5 m, shoppers and walkers. A side alley west leads to the **Lucky 7** pachinko parlour (back room). |
| 3 | **Market Square** (64 × 46 m) | The **lantern tree** (octagonal pool, a 10 m column, eight lantern strings radiating to the facades), a ring of 8 stalls plus side rows, noodle carts and tables with people eating, ~46 civilians. On it: **Chrome Saint Bionics** (W), **Ironhouse Arms** (E), **The Drowned Lantern** bar (NW), the **Neon Mile** gate (N) and a **back alley** (NE) with stairs to the noodle-house roof. Three neutral Silva men (one at the tree, two walking a beat) and armed bystanders (bar bouncers, a merc in the gun shop). |
| 4 | **The Neon Mile** (x ±7, z −86..−176) | The party street: the **Volt** block party (LED dance deck, DJ, speakers playing the club track, 15 dancers), sidewalk groups, a queue, vertical signs and adverts, a **homeless nook** with a barrel fire. The Volt crew (5 Silva men, neutral) and two bystanders. |
| 5 | **Plaza gate** (z −176..−190) | THE PLAZA arch, the plaza's sign tower and the Zenith's towers beyond. Reaching it → end card "THE NIGHT MARKET". |

## Story beats (placeholders)
1. Arrival line; a card in the square: "Nobody's fighting here... yet." Near a shop: "[E] Browse".
2. **Ask around** (objective → the bar): Mags the bartender: no girl seen, but Silva cars on the Neon Mile, their crew
   outside the Volt. She mentions Juno (flag `market_asked`).
3. **Side task (optional):** Juno in the back booth lost her **lucky cat** (a data chip inside) on the noodle-house roof,
   stairs in the north-east back alley. Bring it back: +200 cred, intel (Rena taken to the Zenith in Garett's car,
   flag `intel_zenith`) and she becomes an **ally**: 20 % off at Ironhouse (flag `ally_juno`).
4. **The Volt:** within 11 m of the crew one recognises Rhett, and **it kicks off** (flag `market_kicked_off`):
   the music cuts, the crowd flees, the crew turns hostile, the bystanders run, and **one group of 5** files out of
   SpawnDoors further down the Mile (DECISIONS #31). If Rhett starts it himself (shoots, hits or kills someone), the same
   happens without the lines.
5. Fight down the Mile → reach the Plaza gate → end card.

The square can kick off too (Rhett shooting there): its crowds flee and its three Silva men fight; that fight is not a
mission step.

## Systems

### Progression (autoload `Progression`, `scripts/autoload/progression.gd`)
In memory for the whole run (survives scene changes and death reloads): `cred` (starts at 250), `upgrades`
(id → level), `weapons` (bought/found, handed over in later scenes), `collectibles`, `flags`.
API: `add_cred`, `spend`, `level_of`, `add_upgrade`, `own_weapon`, `set_flag`/`has_flag`, `collect`/`has_collected`,
`apply_to_player()`, `reset()`, `save_to(path)`/`load_from(path)` (ConfigFile, not used automatically yet).
Signals: `cred_changed(cred, delta)`, `upgraded`, `flag_set`, `collected`.
After every scene change (`SceneTree.scene_changed`, deferred) it applies itself to the player: owned weapons via
`Arsenal.give(name, false)`, max health (+25 per Vital Weave), Surge seconds (`Main.surge_seconds` + 1 per Surge Cell),
reload time (×0.8 per Quick Hands) and claw damage (+40 per Claw Edge). Base values are kept as node metadata, so
applying twice is safe. The market's `MarketStory` clears its level-local flags when the level starts fresh.

### Shops (`ShopCatalog`, `ShopCounter`, `ShopUI`)
- `ShopCatalog` (`scripts/market/shop_catalog.gd`): items, prices, shops, `price()` (ally discount), `block_reason()`
  ("OWNED", "INSTALLED", "NO CRED") and `buy(id, shop, arsenal)`, the one place a purchase happens.
  | Shop | Item | Price | Effect |
  |---|---|---|---|
  | Ironhouse Arms | Assault rifle | 300 | `Arsenal.give("rifle")`, kept in `Progression.weapons` |
  | | Shotgun | 250 | same |
  | | Ammo refill | 20 | tops up every magazine (the game has no reserve ammo yet) |
  | Chrome Saint | Vital Weave | 200 | +25 max health |
  | | Surge Cell | 350 | +1 s Surge (2 → 3 s here) |
  | | Quick Hands | 150 | reloads 20 % faster |
  | | Claw Edge | 180 | +40 claw damage |
  The big abilities (dash, double jump, teleport, grenades) stay boss rewards (story plan).
- `ShopCounter` (an `Interactable`): [E] opens the `ShopUI` for its shop. The keeper is a CrowdPerson (Indoors crowd) behind the counter.
- `ShopUI` (`scripts/ui/shop_ui.gd`): a CanvasLayer drawn in code in the HUD style. **The world pauses** while it is
  open. W/S or arrows choose, E/Enter/Space buy, Esc/Tab leave; mouse hover chooses, click buys, click outside leaves.
  Shows cred, price or status per row, the ally discount, and a result line.
- `CredHud` (`scripts/ui/cred_hud.gd`): cred top right with the last change floating under it.
- Cred sources: the start money, the side task (+200), and **enemy drops**: `CredDrops` (one per level) spawns a
  `CredChip` (15–30) where each enemy dies; it drifts to Rhett within 4.5 m.

### Interactables (`scripts/market/interactable.gd`)
`Interactable` (`prompt`, `radius`, `enabled`, signal `used`, `use()`): of all enabled ones in range only the nearest
shows its prompt and gets the [E] press, so several can sit side by side. Subclasses: `ShopCounter`, `Collectible`
(`item_id`, glows with a beam, hidden until its task is given; `taken` signal; `is_done()`).

### Crowds (`scripts/world/crowd.gd`, `crowd_person.gd`, `crowd_clips.gd`)
- `CrowdPerson`: a rigged mannequin (random civilian colour and outfit) with **no physics, no hitboxes, no process of
  its own**. Roles: idle, talk, shop, phone, warm, guard, sit (`seat_height`), dance (`dance_clip`), walk
  (`start_edge`, `start_t`, `lane_offset`, `walk_speed`). Walkers give way when Rhett stands in front of them.
  Bullets pass through and nothing collides with them, so they never block combat. `stays` = doesn't flee.
- `Crowd`: owns its people and a small lane graph (`points`, `links`, `exits`). Walkers wander the graph (no navmesh).
  One loop ticks everyone with **animation LOD by rate** (frame-rate independent): 60 Hz within 10 m on screen,
  30 / 20 / 12 Hz beyond 10 / 22 / 40 m, 8 Hz off screen, frozen beyond 60 m (skipped time is carried, so walkers and
  dancers stay in step). Bodies are hidden past 30 m (fog covers most of it), accessories past 25 m.
- **Panic:** `panic(from)`: everyone (after a 0.05–1.3 s reaction that grows with distance) runs the `flee` clip along
  the shortest graph path (Floyd–Warshall at load) to the exit that is furthest from the threat, and vanishes there.
  `remaining()`, signals `panicked`, `cleared`. Optional `hear_radius` lets a crowd panic on its own at a gunshot.
- `CrowdClips`: three dances (4 beats at 124 BPM = the prism_club track, so the dancers stay on the beat), authored
  with RigClips' leg/arm IK and added to the shared library on first use.

### Neutral armed men (`Grunt.neutral`, `Grunt.bystander`, `Grunt.patrol`)
A clearly separated mode on `Grunt`: a neutral grunt starts IDLE (its `idle_pose`, or walking its `patrol` loop at
1.25 m/s with pauses), ignores sight, touch and gunfire, and turns only when hit or on `provoke()`. A Silva man
(`bystander = false`) then `alert()`s and its `Squad` follows; a **bystander** gets `can_flee` and runs (`flee()`).
`is_neutral()` reports the calm state. While neutral it sits in group `neutrals` instead of `enemies` (so the HUD's
"N LEFT" count and execution targeting ignore it) and moves back to `enemies` when it turns. A neutral standing still
skips `move_and_slide`. Squads are reused as-is for the hostile switch (`Squad.start()`).

### Commotion (`scripts/market/commotion.gd`)
"When shit hits the fan", one per area (square, Mile), within a world `bounds` box. Kicks off once when Rhett fires
a gun inside it (`GameEvents.noise_made`), kills someone inside it, a Silva squad member is alerted (hit), a bystander
is provoked, or a story beat calls `kick_off(from)`. Then: its crowds `panic`, its squads `start`, its bystanders
`provoke`, its door encounters `start`, its speakers `stop`. Signal `kicked_off(from)`.

### Story and mission
`MissionDirector` steps with `FlagCondition` (Progression flag) and `AllDone` (every listed encounter/squad done)
conditions: Ask around (→ `market_asked`) → Find the Volt crew (→ `market_kicked_off`) → Fight down the Mile
(VoltCrew + MileEncounter) → Reach the Plaza. Checkpoints: start, bar door, Mile entrance, Plaza gate.
`MarketStory` (`scripts/market/market_story.gd`) runs the lines, the bar conversations, the side task, the Volt beat
and the tutorial cards; `StoryScript.autoplay` drives the bartender and the Volt for unattended checks.

### Audio
`Main`: `amb_market` bed, `district_explore`/`district_combat` layered music. Zones: the Mile `amb_club_ext`, the bar
`amb_hotel`, the clinic `amb_servers`, the gun shop `amb_office`. The Volt's speakers (`SpeakerMusic`) play the
`prism_club` track positionally (pitch follows Surge) and pulse the speaker stacks on the beat; the story ducks the
music bus while Rhett is on the Mile before the fight, and the speakers wind down when it kicks off. No new tracks.

## Performance
- People: 103 civilians in three crowds (Lantern Row 15, square 46, the Mile 42 incl. 15 dancers and 3 homeless), plus
  11 shopkeepers and bar patrons in an `Indoors` crowd that never runs (CrowdPersons with `stays`, so they share the
  crowd's rate-limited ticking instead of a rig process each), and 13 armed men. Characters are ~14k triangles each
  (faces + every-edge lines + outline), so the crowd's cost is mostly drawing them: hence the 30 m body range and the
  rate-based animation LOD.
- Occlusion culling was tried (box occluders per building) and dropped: it cost ~0.3 ms CPU and culled little.
- The level's StaticBatcher hides small props past 45 m, mid props past 80 m and kit detail past 70 m.
- Produce props are line-heavy (~8k line triangles each), so only every other Lantern Row stall gets one; the rest of
  the counters carry cheap box goods. Lanterns cost ~1.8k triangles each (155 of them).

## Look
- Floors: wet asphalt (`paving = 1`) for the row, square, back alley, the Mile's road and the plaza; the glowing grid
  (`paving = None`) only for the Mile's sidewalks; grid variants inside (pachinko 0.8 m pink/cyan, clinic 1 m cyan,
  gun shop 1.5 m orange, bar 1.5 m amber/teal) and the Volt's LED dance deck.
- Palettes: the market pink/amber/orange with paper-lantern light; the Mile violet/hot pink/green (club palette); the
  clinic icy cyan, the gun shop red-orange, the bar amber with teal bottle light. Silva men cyan, bystanders bone white.
- Signs are `Label3D` text (unshaded, HDR colour, outline) on framed boards: shop names, adverts ("SILVA HOLDINGS -
  BUILDING TOMORROW", "NEURO-SODA", "EAT. SLEEP. UPGRADE."), vertical blades down the Mile.

## Files
- `tools/gen_market.py` → `scenes/levels/market_level.tscn` (edit the generator, not the scene).
- `scenes/levels/market.tscn`: `Main` (next_scene = district, `surge_seconds = 2`), level, player (pistol), HUD,
  `CredHud`, `MarketStory`.
- `scenes/levels/alley.tscn`: `next_scene` → the market.
- New scripts: `scripts/autoload/progression.gd`; `scripts/market/` (shop_catalog, shop_counter, interactable,
  collectible, commotion, flag_condition, all_done, speaker_music, cred_chip, cred_drops, market_story);
  `scripts/ui/shop_ui.gd`, `scripts/ui/cred_hud.gd`; `scripts/world/crowd.gd`, `crowd_person.gd`, `crowd_clips.gd`.
- Changed: `scripts/enemies/grunt.gd` (the Neutral group: `neutral`, `patrol`, `bystander`, `provoke()`,
  `is_neutral()`), `project.godot` (the `Progression` autoload).
- Tests: `tests/test_market.gd` (wallet and purchases, neutral → hostile, crowd panic, commotion).

## Open questions (the user's call)
1. **Money:** cred from enemy drops and side-task rewards, starting with 250. OK? How much should things cost?
2. **The weapon shop** sells the rifle and shotgun (lost in the crash) plus an ammo refill. The game has no reserve
   ammo (magazines refill on reload), so ammo is cosmetic until we add reserves. Add reserve ammo, or drop ammo?
3. **Bionics** are small stat upgrades (max health, +1 s Surge, reload speed, claw damage), one level each. The story
   plan has the full Surge come from the Rail Yard boss and the dash from a market boss ("The Dancer"): does the
   market get a boss, and should Surge Cell exist alongside the boss reward?
4. **Allies** give information and discounts (Juno: 20 % at Ironhouse, the Zenith intel). AI companions or route
   openers later?
5. **Area order:** this level follows the Alley directly (the brief), while DECISIONS #24 puts the Rail Yard between.
   The Rail Yard and Docks are untouched.
6. **All lines are placeholders**: Mags, Juno, the Volt crew, Doc Vex and Brann. Names too.
7. Should civilians react to being shot (they're untouchable now), and should killing a bystander have a cost?
8. Does the party district get its own track (the speakers reuse prism_club), and should the market have one?
