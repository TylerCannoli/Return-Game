# 23a — The Plaza (built notes)

Status: first pass built (branch `feat/plaza`, 2026-11-03). Part of the Zenith arc (spec 23). Follows the Night
Market (`market.tscn` → `next_scene` = `res://scenes/levels/plaza.tscn`) and loads the Zenith Hotel
(`res://scenes/levels/hotel.tscn`, built on `feat/hotel`; **TODO**: until that branch is merged the end card's
next scene does not exist and pressing Enter fails to load). **All lines and names are placeholders**
(`scripts/plaza/plaza_story.gd`, the radio/alert lines in `tools/gen_plaza.py`).

## Files
- `tools/gen_plaza.py` → `scenes/levels/plaza_level.tscn` (edit the generator, not the scene).
- `scenes/levels/plaza.tscn`: `Main` (next = hotel, `surge_seconds = 2`, `amb_city`, `district_explore` /
  `district_combat`), the level, the player (pistol; Progression hands back bought weapons), HUD, `CredHud`,
  `PlazaStory`. Its Environment is a sub-resource: the shared neon look with thinner fog (0.008 plus a 0.02 height
  fog below 6 m) so the towers and the sky bridge read from the square.
- `scripts/plaza/plaza_story.gd` (`PlazaStory`), `scripts/plaza/plaza_guard.gd` (`PlazaGuard`).
- Props: a new `plaza` category in `tools/blender/build_props.py` (12 props): `limo`, `statue` (Corvus Silva),
  `fountain_tiers`, `news_kiosk`, `guard_booth`, `boom_barrier`, `bollard_light`, `banner_pole`, `hedge_planter`,
  `revolving_door`, `valet_stand`, `street_clock`.
- Tests: `tests/test_plaza.gd` (PlazaGuard hold/alert/approach/target, the level's mission wiring).
- No shared file was changed (Grunt, Squad, WaveSpawner, Commotion, Crowd, HUD, Music are used as they are).

## Layout (forward is −Z)
| Space | Where | What |
|---|---|---|
| End of the Neon Mile | x ±7, z 26..0 | spawn (z 12), Mile signs and strings, the arch ahead |
| The Plaza gate | z 0..−8 | THE PLAZA arch (NIGHT MARKET on its back), lanterns, the south frontage with two dark alley mouths |
| Forecourt | z −8..−22 | civilians being turned away (a queue at the scanner), news and coffee kiosks, benches, street clocks |
| **Checkpoint line** | z −22 | hedge planters and jersey barriers right across the square; booth, scanner arch, boom, beacon; an invisible wall until it kicks off |
| The square | z −22..−84 | fountain ring (r 10, tiers, jets, benches, bollard lights) at (0,−44); the **sign tower** (30 m pylon, four screens) at (0,−66); two Corvus Silva statues; hedge gardens; lamp rows; banner poles; a flower kiosk; Silva barriers and crates as cover; arcades, shops and giant screens on the W/E facades; side streets (crowd exits) |
| The drop-off | z −84..−96 | limos, the Silva convoy (SUVs), Garett's ivory armoured truck, bollards |
| Terrace + entrance | z −96..−108 | the hotel's raised entrance with steps, canopy (ZENITH HOTEL), revolving door, doormen, valet; PRISM's shuttered street door; the podium's glass atrium |
| The Zenith (backdrop) | z −108..−144 | Tower A (hotel, 128 m) and Tower B (PRISM, 146 m) with kit bases, light fins and bands, Garett's lit penthouse, PRISM's coloured crown and searchlights, the **sky bridge** at y 116 between them (x −16..16); a far skyline ring |

## Beats
1. Arrive; RHETT: "The Zenith. Garett's hotel. She's up there somewhere." Objective: Walk up to the Zenith.
2. Past z −13 (or near the boom) the three gate guards raise their guns (`PlazaGuard.raise()`: aim, never fire) and
   turn him away. Rhett is locked in place at the boom (he is walked there if he stopped short).
3. **Dez** (beanie and scarf, an old Silva soldier from Corvus' days) walks up to 1.75 m in front of Rhett and
   recognises him. A third-person two-shot (Rhett's double in the duster, collar and fedora; the viewmodel hidden),
   then a push-in on Rhett for **"WHERE'S MY DAUGHTER?"** with a red rage grade; Dez puts his hands up: he doesn't know.
4. **The kick-off is a scripted claw execution of Dez** (back in first person; `Arsenal.try_execute()` on Dez made
   a target with `PlazaGuard.make_target()`), then 2.2 s of forced Surge as the checkpoint draws on him.
   Why: the rage is Rhett's, not a choice the player makes; it is the most brutal way to say "this is where it
   stops being polite"; and the execution's reward (+30 health, a full Surge refill) plus the slow motion give the
   player a fair start in a deliberately hard fight. RHETT: "Then you're no use to me."
5. It kicks off (`PlazaCommotion`): both crowds flee, the doormen and valet run, the checkpoint/square squad fights,
   the wall drops, and the **Square** group files out of doors ahead (DECISIONS #31). The men at the hotel steps
   raise their guns and **hold the entrance**.
6. Crossing the drop-off line (z −74) releases the steps squad and the **Entrance** group out of the towers' doors.
7. Reach the hotel doors → end card "THE PLAZA / The Zenith Hotel" → the hotel. RHETT: "Hang on, Rena. I'm coming up."

If Rhett starts it himself (a shot or hit before the talk ends), it kicks off at once without the lines
("So much for the front door.").

## Encounters (21 fighting, plus Dez)
| Area | Hand-placed (Squad) | Out of doors | Notes |
|---|---|---|---|
| The square | `CheckpointSquad`: Dez + 6 (3 at the gate, one armoured; 2 at the fountain, patrolling; 1 armoured in the west garden) | `SquareEncounter`: 5 (grunt 3 : armoured 1.5) out of 4 facade doors and the sign tower's base | started by the Commotion |
| The entrance | `StepsSquad`: 4 (2 under the canopy, one armoured; one by the limos; a **heavy** by the truck) | `EntranceEncounter`: 6 (grunt 3 : armoured 1.6 : heavy 0.6, max 1 heavy) out of the hotel, podium, PRISM and east facade doors | both start at the drop-off line |
Bystanders: two doormen and a valet (bone white, flee). Cred drops on (`CredDrops`).

## Mission and checkpoints
`MissionDirector` "THE PLAZA": Walk up to the Zenith (`FlagCondition plaza_kicked_off`, spawn at the start) →
Fight across the Plaza (`AllDone` CheckpointSquad + SquareEncounter; respawn inside the gate, it kicks off again at
once, Dez already gone) → Take the hotel steps (`AllDone` StepsSquad + EntranceEncounter; respawn at the fountain) →
Get inside the Zenith (reach the doors; respawn at the drop-off).

## Systems added
- `PlazaGuard` (extends Grunt, scene: grunt.tscn with the script swapped in the generated scene): `raise()` /
  `lower()` (hold with the gun up, still neutral: `alert()`, a hit or the squad starting turns him),
  `approach(point)` (a one-point neutral patrol), `hands_up()`, `make_target()` (in `enemies` for the claw without
  waking), `approach_left()`.
- `PlazaStory`: the beats above, Rhett's double (as in the prologue), real-time camera shots, the rage grade.
  Dev only: the user arg `plaza_hold=<beat>` (line, dez, twoshot, scream, execute, fight) runs the story on autoplay
  and holds at that beat, for `tools/capture_screenshot.gd` (`... scene=res://scenes/levels/plaza.tscn plaza_hold=scream`).

## Performance
1080p, `tools/benchmark.gd`, RTX 2070, best of 3 (the GPU was shared with the hotel and club agents' runs the whole
session, so single runs swung 80-250 fps; read the best column):

| View (`at=`) | best fps | runs | primitives |
|---|---|---|---|
| Neon Mile end, through the arch (0,0,8, yaw 0) | 213 | 193 / 211 / 213 | 0.96 M |
| Forecourt at the checkpoint (0,0,-12, 0) | 213 | 190 / 163 / 213 | 0.84 M |
| Square, toward the towers (0,0,-30, 0) | 233 | 233 / 208 / 209 | 0.67 M |
| West garden diagonal (-30,0,-30, -35) | 242 | 242 / 231 / 192 | 0.65 M |
| East garden diagonal (30,0,-26, 35) | 230 | 228 / 210 / 230 | 0.65 M |
| Sign tower, looking back south (0,0,-56, 180) | 248 | 237 / 190 / 248 | 0.52 M |
| Drop-off, looking back (10,0,-80, 150) | 238 | 208 / 238 / 220 | 0.53 M |
| Drop-off toward the hotel (-20,0,-78, 10) | 244 | 229 / 244 / 221 | 0.41 M |
| Square + 12 alert grunts (0,0,-30, `grunts=12`) | 194 | 184 / 194 | CPU-bound (GPU 4.3 ms) |

The arrival views have the least margin (~4.6 ms GPU at best); re-measure on a quiet GPU. Measures taken: Label3D signs use
`alpha_cut` (discard; ~70 labels, some 5 m tall, measured ~1.5 ms of blended overdraw), no lights on the high
screens or the sign tower (they lit nothing), the far skyline is 16 blocks, the skyline has its own batcher.

## Open questions (the user's call)
1. **Dez's execution is scripted** (the player doesn't choose it). Alternative: forced Surge with the X prompt on
   Dez and the player decides (shoot, claw, or nothing and the guards open fire).
2. All lines and the name **Dez** are placeholders; is Dez someone the player should have met (the prologue?)
3. **Garett's armoured truck** is parked at the drop-off (the truck that hit them). Should Rhett react to it?
4. The Plaza's own music/ambience: it reuses `district_explore`/`district_combat` and `amb_city`, plus the fountain
   (`water_lap`), the booth radio and the screens' buzz.
5. Is two fights (square, then the steps) the right length, and is 21 enemies with 2 s of Surge too hard?
6. Statues of **Corvus Silva** on the square: lore OK?
