# 23b — The Zenith Hotel + Garett's penthouse (build notes)

Status: first pass built (branch `feat/hotel`, 2026-11-03). Scene 2 of the Zenith arc (spec 23): it follows the
Plaza (`plaza.tscn` loads `hotel.tscn`) and loads `res://scenes/levels/club.tscn` (the sky bridge + PRISM, built by
the club branch). **All lines (`scripts/hotel/hotel_story.gd`, the chatter in `tools/gen_hotel.py`) and names are
placeholders for the user.**

## Geography
Tower A stands on the north side of the Plaza: x −28..28, z −52..0, the entrance canopy on z 0, the Plaza to the
south (+Z, z 6..116, its fountain ring at (40, 60), the sign tower at (2, 96), the Night Market gate at (40, 118)).
PRISM (Tower B) is at x 60..104 (club levels 118..150, helipad on the roof with Garett's helicopter). The sky bridge
runs from the penthouse's east wall (x 28, y 120, z −24..−16) to PRISM's west face (x 60).
The route climbs five stacked floors; each is its own culled subtree (see Performance).

| # | Space | Height | What happens |
|---|---|---|---|
| 1 | **Lobby** (x −22..22, z −30..0, 14 m) | y 0 | Start just inside the doors (the Plaza fight spilled in: a burning car, a van across the steps, security beacons). The lobby is **held**: six security men in position (reception, the lifts, the fountain, the mezzanine), guests and staff. A beat, then it kicks off (Commotion): the guests run, the holders turn, seven more come out of the mezzanine and staff doors. Grand fountain under a 2.2× chandelier, onyx reception wall "THE ZENITH", lounge with a piano bar, the **guest lifts shut down** ("GUEST LIFTS SUSPENDED - SECURITY LOCKDOWN", red pips), Silva's checkpoint (scanner, turnstiles, luggage-cart barricades), mezzanine gallery with a stair. The sergeant drops a **rifle**. |
| 2 | **Back of house + service lift** | 0 → 36 | Staff corridor (lockers, linen carts, notice board, buzzing tube). The freight cage climbs an enclosed shaft (floor numbers on the wall); radio: they cut the power at twelve. |
| 3 | **Floor 12** (guest floor) | y 36 | L-shaped carpeted corridors (A west, B south) lined with numbered room doors, sconces, coves, the ice machine, a housekeeping cart. **9 men burst out of guest rooms ahead.** Two rooms are open: 1207 (bed, the city through the window) and 1214 (ransacked, a **shotgun** on the bed). Corridor B ends in the scenic-lift lobby: the first sight of the drop. |
| 4 | **The scenic lift** | 36 → 84 | A glass cab on rails up the outside of the south facade (5.5 m/s): the Plaza and the city fall away. Chatter. |
| 5 | **The Aurora** (floor 28, gala restaurant/ballroom, glass S/W) | y 84 | Garett's "Silva Holdings Winter Gala": 16 dressed tables round a dance floor, a stage (piano, speakers, backdrop), the bar on the east wall, a buffet along the west glass, five chandeliers, 18 guests. On arrival security protests, then it kicks off: the guests flee to the kitchen and back doors, **10 come out of the kitchen and stage doors**. |
| 6 | **Service stairs** | 84 → 96 | Three switchback flights in a stairwell behind the Aurora (one dying tube). |
| 7 | **Security** (floor 31, windowless) | y 96 | Security operations: a monitor wall facing two console arcs, the sky-bridge map table, the armoury cage (rifle racks), lockers, a briefing area, cover partitions. **9 of Garett's detail** (gold Silva elites, 90 HP, armour and heavies). Opens Garett's private lift. |
| 8 | **The private lift** | 96 → 120 | A panelled cab. The music fades out as it leaves. |
| 9 | **The penthouse** (x −28..28, z −52..0, 7 m, glass S/W/N) | y 120 | Quiet and empty. Cool palette only (pale, blue, violet lines; moonlight-white light). The lounge faces the **sky bay** (a glass box cantilevered off the south face, glass floor: stand over the drop and look straight down on the Plaza). Fireplace wall with a cold blue flame slot, white grand piano, sculpture, dining under a chandelier by the bridge door, the bar, Garett's study (desk, bookshelves, a screen), the bedroom behind glass. **Rena's bow on the couch**, her soft yellow the only warm colour in the room (with a faint warm glow on the cushion). |
| 10 | **The moment** | | [E] "Her bow": Rhett is locked, looks at it, picks it up ("...Her bow." / "She was here."), a slow third-person wide shot (Rhett's stand-in in duster, tall collar and fedora, holding the bow, the city behind), then the **radio** on the coffee table: PRISM confirms "the package is across", Garett ("Come across the bridge"). Garett's desk screen lights: "CAM 31-B . SKY BRIDGE / TRANSFER LOGGED 23:41 / ZENITH >> PRISM". Flag `hotel_bow_found` → the **bridge door** (violet while sealed) opens. |
| 11 | **The sky bridge** | | Walk out onto the bridge (glass ribs, PRISM's pink door at the far end) → end card "THE ZENITH / PRISM is across the bridge" → `club.tscn`. |

## Combat (DECISIONS #31: one group per area out of doors ahead)
| Area | Group | Out of | Mix |
|---|---|---|---|
| Lobby | 6 holders (`Squad` LobbyHolders, unaware until the kick-off) + 7 (`WaveSpawner`) | 3 mezzanine doors, 2 staff doors, 1 lift-lobby door | amber `ffb020`; armoured, a heavy (drops the rifle) |
| Floor 12 | 9 | 8 guest-room doors (corridors A and B), `route_forward` (−0.7, 0, 0.7) | grunts, armoured, ≤1 heavy |
| The Aurora | 10 | 4 kitchen doors, 2 stage-wing doors | ≤2 heavies |
| Security | 9 | south, west and north doors, `route_forward` (−1, 0, 0.6) | gold elites `ffcc40`, 90 HP, ≤2 heavies |
Total **41**. Radio chatter on every start; plain grunts may flee (0.2–0.25). `CredDrops` drops cred on every kill.
Pickups: the rifle (lobby sergeant), a shotgun (room 1214). `Main.surge_seconds` = 2 (+ the Surge Cell upgrade).

## Mission (`Mission/Director`, title "THE ZENITH")
1. Take back the lobby (`AllDone` holders + group) → opens the staff door.
2. The guest lifts are locked down. Take the service lift (the lift's `is_done`).
3. Clear floor twelve → unlocks the scenic lift.
4. Ride the scenic lift up to the Aurora.
5. Break up Garett's gala → opens the stair door.
6. Take the service stairs up to security (reach).
7. Clear the security floor → unlocks the private lift.
8. Take Garett's lift to the penthouse.
9. Find Rena (`FlagCondition` `hotel_bow_found`) → opens the bridge door.
10. Cross the sky bridge to PRISM (reach) → end card → `club.tscn`.
Every step has a checkpoint; resuming past the moment hides the bow and lights the screen.

## Audio
`Main`: `amb_hotel` bed, `district_explore`/`district_combat` layered. Zones: back of house and the stairs
`amb_complex`, the scenic lift and the bridge `amb_city`, security `amb_servers`, the private lift `amb_office`,
**the penthouse `none`** (silence). The music fades out as Garett's lift leaves and stays out to the end card; the
radio (`radio_loop`, squelches) is the only sound in the penthouse.

## Systems and files
- `tools/gen_hotel.py` → `scenes/levels/hotel_level.tscn` (edit the generator). Its `lift()` builds an `Elevator`
  (glass or panelled cab, doors on local −Z, landings) at any yaw; `door()` places locked leaves at their closed
  positions (±width/4, matching `Door._apply(0)`).
- `scenes/levels/hotel.tscn`: `Main` (next_scene = club, surge 2 s, amb_hotel, district music), level, player
  (pistol; Progression adds bought weapons), HUD, `CredHud`, `HotelStory`.
- `scripts/hotel/hotel_story.gd` (`HotelStory`): the beats above; `make_bow()` builds Rena's bow from the `Bow`
  gear piece as a loose object; the stand-in body for the wide shot; the radio and the desk screen.
- `scripts/hotel/beacon_blink.gd` (`BeaconBlink`): the red/blue security light bars on the Plaza (world time).
- New props, category `hotel2` in `tools/blender/build_props.py`: chandelier (hanging), round_table, dining_chair,
  grand_piano, hotel_bed, nightstand, floor_lamp, luggage_cart, housekeeping_cart, lobby_fountain, sectional_sofa,
  locker_bank, security_console, ice_machine, concierge_podium.
- Reused: Squad, WaveSpawner + SpawnDoor, Commotion + Crowd/CrowdPerson, AllDone/FlagCondition, CredDrops,
  WeaponPickup, Elevator ×3, Door, FireFx, Flicker, CityTraffic, BackdropCull, AltitudeFog, Chatter, Outfit.

## Performance
No occlusion culling, so each floor is a subtree under `Levels/` (and the backdrops under `Outside/Far`, `Outside/Near`)
with its own StaticBatcher, shown only from where it can be seen: a `BackdropCull` per subtree with world AABB rects
(e.g. the Aurora from the Aurora, the top of the scenic-lift ride and the stairwell; the Plaza from the lobby and
every glazed floor; Tower A's exterior only during the scenic ride). In the post-pass every box in those subtrees is
in group `dynamic` (the main batcher skips it); boxes that really move are also in `moving`, which the subtree
batchers exclude. The backdrops batch in big cells (Far 120 m, Near 60 m) to cut draw calls (556 → 268 at the
penthouse). PRISM's body and the buildings round the Plaza are boxes with light bands and fins, not kit facades
(a kit facade that size cost ~1 ms from the penthouse).

### Benchmarks (1080p, `tools/benchmark.gd`, RTX 2070), 2026-11-03
**Caveat:** the GPU was shared with the Plaza and Club agents' captures and benchmarks the whole session (up to three
Godot windows rendering at once). The prologue's 12-grunt lobby reference, 217 fps in docs/rendering.md, measured
**69 fps** in the same window as the run below, so every number here is depressed, by ~2-3x at worst. Re-run on a
quiet GPU before signing off. Fights use `grunts=N` = the area's group size.

See the report table in the commit notes / the hand-off report (first quiet-ish runs: lobby start 235, guest corridor
223, glass ride 221-241, penthouse bay 233).

## Open questions (the user's call)
1. All lines and names (security, the radio, Garett's voice on the radio).
2. Should Garett speak on the radio at all here, or stay silent until PRISM?
3. Does Rhett keep the bow (an inventory/HUD item, a later beat with Rena)?
4. The penthouse is silent (no music): keep, or a soft new cue?
5. Floor count/height: five storeys built (0, 36, 84, 96, 120); more floors would be more fights.
