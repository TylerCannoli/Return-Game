# 09 — Prologue: the government complex ("The Last Job")

**Story (from the user):** the player is a highly trained assassin with powerful cyberware (Surge is part of that cyberware). The first mission: he fights through a government complex to kill a man sitting behind a desk. It is his last job. Then the game cuts to him and his family, where something happens that kickstarts the game. *(The family scene isn't built yet; the mission ends on an end card.)*

**Tower pass (user, 2026-11-02):** "the corporate office needs to have us moving upstairs so the final guy behind the desk is sitting with a view of the city (maybe an elevator to keep it from being too big). I think we also add more enemies since we are going to be much stronger in this section." Rhett is at full power and a legend here (DECISIONS #24/25), so the guards are afraid of him: radio chatter, some grunts break and run, and the target recognises him.

## Look
A sterile, cold palette, distinct from every district area:
- **Complex:** white `#e6f2ff`, ice cyan `#73d9ff`, steel blue `#4073e6`.
- **Executive level:** gold accents `#ffd98c` on the same cold base.
- **Alarm accents:** red `#ff2633`, used for locked doors and alarm strips.
- **Security enemies:** hot orange `#ff7319`. **Executive guards (elite):** gold `#ffcc40`, 90 HP.
- **The target:** a white-gold mannequin, seated, unarmed.

## Layout (north = −Z; the player starts outside to the south)
Two levels joined by a glass elevator. The ground floor is the old complex up to the office floor; the old executive corridor and target office move to the **executive level at y = 60 m**, on top of a tower that rises north of the office floor. The skyline ring is widened and kept lower (22–52 m), so from the top floor you look *down* across the rooftops; a second, taller ring stands far out on the horizon.

### Ground floor (y = 0)
| # | Room | Bounds (x, z) | Character | Fight (waves) | Tiers |
|---|---|---|---|---|---|
| A | **Checkpoint courtyard** (outdoors) | −16…16, 30…62 | Guard booth, barriers, jersey barriers, flagpoles, the facade with the seal; the tower visible beyond | 4 → 5 | grunts |
| B | **Lobby atrium** | −20…20, 0…30, 12 m | Scanner gates, reception, columns, mezzanines on both sides (ramps), the giant seal | 4 → 5 → 5 | grunts + armour; spawns on both mezzanines |
| C | **Security corridor** | −3…3, −24…0 | Glass checkpoint, turnstiles, guard office | 3 → 4 | grunts + armour |
| D | **Server hall** | −18…18, −52…−24 | Rack rows, cold-aisle light, **catwalks** along the east and west walls (2.8 m, ramps at the north end) | 4 → 5 → 6 | + heavies from wave 2; catwalk spawns |
| E | **Office floor** | −52…−18, −52…−20 | Cubicle pods, meeting room, lounge | 5 → 6 | grunts, armour, heavies; flanking spawns |
| H | **Elevator lobby** | −46…−22, −72…−52, 6 m | The tower's ground lobby: marble-gold reception, benches, the glass shaft standing in the room (doors face north) | 4 → 5 | armour + heavies |

### The elevator
A glass cab (5.4 × 5.4 m) in an open steel shaft at x −37…−31, z −66…−60, against the tower's south face. It rises 60 m in about 9 s (world time). The cab's doors face north (into the tower); its south, east and west walls are glass, so after it clears the lobby roof (6 m) the whole complex, the plaza grid and the skyline open up below. Shaft lights (glow bars every 3 m on the shaft columns) stream past, a floor indicator in the cab fills as it climbs, and a ding plays on arrival.

### Executive level (y = 60)
| # | Room | Bounds (x, z) | Character | Fight | Tiers |
|---|---|---|---|---|---|
| U | **Sky lobby** | −52…−16, −84…−66, 6 m | Arrival hall, glass on east and west; gold reception desk, sofas, plants | 4 → 5 (elite) | armour + heavies, gold |
| F | **Executive corridor** | −38…−30, −100…−84, 5 m | Portraits in glowing frames, benches, runner | 3 → 4 (elite) | armour + heavies, gold |
| G | **Target office** | −52…−16, −124…−100, 6 m | Floor-to-ceiling glass on three sides, a balcony beyond the north glass, the desk facing the door with the city behind him; bookshelves, sofa set, flags | — | the target |

Doors between rooms are **locked (red)** until that room's fight is cleared. Then they slide open and turn ice cyan. The elevator's own doors are locked red until the elevator lobby is cleared.

## Mission system
- **`MissionDirector`** (`scripts/missions/mission_director.gd`) runs ordered **`MissionStep`** children. Each step has objective `text`, an optional `waypoint` (Marker3D), and a completion condition: `encounter` (a WaveSpawner is done), `target` (a node died), `condition` (any node whose `is_done()` turns true, polled each frame; used for the elevator ride), or reaching the waypoint when it has none of these. It can also `open` a node with `open()` (a `Door`, or the `Elevator`, which unlocks).
- **Checkpoint resume:** completed steps call `mark_done()` on their encounter and condition (the elevator jumps to the top floor) and `open_instantly()` on what they open.
- **Events:** `GameEvents.objective_changed(text, has_waypoint, waypoint)` and `mission_complete(title, subtitle)`.
- **Steps:**
  1. Breach the checkpoint (A).
  2. Get inside (B).
  3. Push through security (C).
  4. Cross the server hall (D).
  5. Clear the office floor (E).
  6. Secure the elevator lobby (H) → unlocks the elevator.
  7. Take the elevator up (condition: the elevator arrived at the top).
  8. Clear the sky lobby (U).
  9. Take the executive corridor (F).
  10. Eliminate the target (G).
- **End card:** "THE LAST JOB", then "Mission complete · Enter to replay".

## Elevator (`scripts/world/elevator.gd`)
- `Elevator` (Node3D) with a child `Cab` (**AnimatableBody3D**, `sync_to_physics`, group `dynamic`) that carries the player and enemies (CharacterBody3D platform velocity). Cab walls and door leaves are collision shapes on the cab body; visuals are non-colliding NeonBoxes in group `dynamic`.
- `floors: PackedFloat32Array` (cab floor heights), `speed`, `accel`, `door_time`, `locked`. Motion uses the physics delta, which is **world time**, so Surge slows the ride.
- **Ride:** when unlocked and the player has stood in the cab's `RideZone` for `ride_delay`, the doors close, the cab travels to the next floor, the doors open, `arrived(floor)` is emitted. `is_done()` is true once it has reached the last floor (the ride step's condition). `go_to(floor)` drives it directly.
- `open()` unlocks (the doors turn cyan and slide open); `open_instantly()` the same without animation; `mark_done()` parks it at the top, doors open.
- Landing doors: a pair of leaves per floor in the shaft opening, opening and closing with the cab.
- Presentation: the floor indicator (a glow bar in the cab that fills with height, gold on arrival), cab lights, the whirr (`LoopEmitter` with motion gain), the ding on arrival, `ride_lines` radio chatter when it departs.

## Fear of Rhett
- **Radio chatter:** `WaveSpawner.on_start_lines` (and `chatter_speaker`) are subtitled through `Story.say` when an encounter starts, one after another (real time). Empty by default.
- **Fleeing grunts:** `WaveSpawner.flee_chance` (default 0). In the last wave, once the living squad is down to `flee_when_left` or fewer, each plain grunt rolls `flee_chance` and may break: `Grunt.flee()` enters a FLEE state, holsters (arms up, no firing), runs at 1.35× to the navmesh point that is furthest from the player, and despawns once it has been out of the player's sight for 1 s (or after `flee_timeout`). A fleeing grunt **leaves the encounter's alive count immediately**, so it never blocks a clear; shooting it still kills it normally. `Grunt.can_flee` (default false) gates it; the spawner sets it on plain grunts.
- **The target recognises him:** within `talk_distance` (12 m) he speaks (a short exchange with Rhett via `Story.say`), and his hands go up at `notice_distance`.

## Audio
- Ambience zones: `amb_complex` (scene default; also the elevator), `amb_servers` (server hall), `amb_office` (office floor, elevator lobby, sky lobby, corridor, target office).
- Surfaces: tile (lobby, security, server hall, office floor, elevator lobby), metal (mezzanines, catwalks, ramps, the cab), wood (executive level).
- Elevator: `elevator_ding` / `elevator_hum` if they exist, else `door` / `train_rumble`.

## Altitude haze
`scripts/world/altitude_fog.gd` (in the complex): duplicates the scene's Environment and thins the fog as the player climbs (0.025 at ground → 0.0045 at the top), adding height fog below 18 m, so the city reads clearly from the top floor while the streets stay hazy.

## The target
`scenes/enemies/target.tscn`: a seated mannequin (shared `NeonMannequin` builder) behind the desk, facing the door with the north glass behind him. He talks when the player enters the office and raises his hands within 7 m. One hit kills him: he shatters, emits `died`, and the mission completes.

## Build
- **`tools/neon_gen.py`:** the shared generator helpers. `shell()` takes `y0` (a room on an upper floor) and a multi-side `glass_side` (e.g. `"nwe"`); `encounter()` takes `extra` WaveSpawner properties.
- **`tools/gen_complex.py`:** writes `scenes/missions/complex.tscn`. `scenes/missions/prologue.tscn` = complex + player + HUD + Main (the main scene).
- One `NavRegion` bakes both floors (every static collider under the complex root). The cab is parsed where it stands at bake time (the ground floor).

## Testing
- Headless: a scripted run through all 10 steps (teleport, kill each wave, actually ride the elevator) reaches `mission_complete`.
- gdUnit4: `Door` open state; `MissionDirector` advances on encounter clear, condition and target death; the elevator moves between floors, carries a body and slows with `Engine.time_scale`; a fleeing grunt doesn't block an encounter clear.
- GPU captures of every room (the ride and the city view especially); benchmarks at the courtyard, lobby, server hall, elevator and top office (≥ 200 fps at 1080p).
