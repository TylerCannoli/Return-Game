# 23c — Sky bridge + PRISM + the roof jump (spec 23, scene 3)

Status: first pass built (branch `feat/club`, 2026-11-03). Brief and shared rules: `docs/specs/23-zenith-arc.md`.
**All lines (Rhett, the Silva men, Garett) are placeholders for the user**, as are the DJ ("DJ ????"), the VIP
lounge names and what happens after the helicopter (`next_scene` = `district_main.tscn` for now).

## Layout (`tools/gen_club.py` → `scenes/levels/club_level.tscn`)
Everything is ~120 m up. Tower A (the Zenith hotel) is west, Tower B (PRISM) east; forward over the bridge is +X;
the Plaza is far below to the south (+Z).

| Area | Where | What |
|---|---|---|
| **Sky bridge** | x −38..36, y 120 | A 74 m glass tube: faceted portal ribs every 4.8 m, glass sides, a **glass-floored middle strip** (the Plaza and traffic 120 m below), planters and benches (cover), lights fading from the hotel's pale violet to PRISM purple. Silva checkpoint at the far end (barriers, scanner, a work light glaring down the bridge). |
| **Sky door** | x 36..42 | Vestibule: coat check, the PRISM logo wall, ropes, two neutral bouncers. The `SkyDoor` (Door) opens when the bridge is clear. |
| **Upper level** | y 120 | West, north and south balconies around the hall (glass balustrades, rail tables, the upper bar) and a **catwalk** across the hall under the rig. |
| **VIP lounges** | x 50..88, z 20..30 | Three glass lounges (AMETHYST, SILVA, EMERALD) with booths, ice buckets and the city behind full-height windows. The middle one is Garett's lieutenant's. |
| **The hall** | x 42..88, y 112..128 | A 16 m high hall: the **dance floor** (24 × 20 m, `dance_floor` shader on the beat), go-go podiums, the **DJ stage** with a 22 × 12 m **LED wall** (beat-driven shader), speaker stacks and flown arrays, the PRISM BAR (north), the SPECTRUM light bar (south), the lounge booths (west), the truss rig with lasers, moving heads and a mirror ball. |
| **Grand stair** | x 72..86, z 10.5..13.5 | From the south balcony's east end down to the floor. |
| **Back of house** | z −30..−20, y 112 | A service corridor (dying tube lights, pipes) past the kitchen (range fires), the stock room (kegs, roll cages), the security office and the lockers. `BackDoor` opens when the floor is clear. |
| **Stairwell** | x 88.5..96 | Two flights to the roof; `RoofDoor` opens when the back of house is clear. |
| **The roof** | y 128 | West: the infinity pool facing the Plaza, loungers, parasols, fire tables, the SKY BAR cabana and festoon lights. East: the raised **helipad** and the **launch ramp** to a lit gap in the parapet (x 96, z 0..4), chevrons pointing out. Beacons blink on the corners. |
| **The city** | below | The Plaza (fountain ring, sign tower, gold paths, the Zenith's canopy), a street grid with `CityTraffic`, rooftops with neon edges and clutter, hero towers, a far skyline ring and billboards. Its own batcher. |

## Beats (`scripts/club/club_story.gd`, placeholders)
1. **Bridge:** out of the penthouse door. Six Silva men (2 armored, 1 heavy, 3 grunts; yellow `ffe53d`) hold the far
   end, unaware until Rhett is a third of the way over (`BridgeSquad` trigger) or fires. Hard by design (2 s of Surge).
2. **Arrival:** the club in full swing (music, lasers, dancers). Three Silva men are in the upstairs crowd (neutral). On
   the balcony (or within 9 m of the lookout) one recognises Rhett and it kicks off **upstairs** (`UpperCommotion`,
   flag `club_kicked_off`): the upstairs crowd runs, the bouncers run, three more come out of the staff doors ahead.
3. **VIP:** the lieutenant and three Silva elites (gold `ffcc40`) sit calm until Rhett walks in front of the lounges.
4. **The floor:** reaching the floor (or making noise there) kicks it off **downstairs** (`FloorCommotion`): the dancers
   panic for the exits, the house lights come up, the strobe slows, **the DJ plays on**, three Silva men among the
   dancers turn and five come out of the bar's back doors and the stage door.
5. **Back of house:** four out of the kitchen, security office, lockers and stairwell doors (trigger at the corridor).
6. **The roof:** at the roof door Garett's helicopter lifts off the pad and slides out past the ramp, door open toward
   the roof. Three of Garett's guards on the roof fight (optional, not a mission step).
7. **The jump** (below) → the landing → Garett's lines → the helicopter banks away → end card "PRISM".

Encounters: bridge 6, balconies 3 + 3, VIP 4, floor 3 + 5, back of house 4, roof 3 (optional) = 31 armed men
(+ 5 neutral bouncers who flee). Checkpoints at every step (bridge start, sky door, balcony, VIP, the stair top, the
back door, the stairwell, the roof). Cred drops (`CredDrops`); the bridge leader drops a rifle, a floor Silva a shotgun.

## The jump (`scripts/club/jump_assist.gd`, `club_helicopter.gd`)
- `ClubHelicopter`: the chase's `helicopter` VehicleProp in the Silva colours (ivory lines, the red strip). Its left
  cabin door is **open**: this helicopter's hull faces/lines use a cutaway material that discards the doorway (a box in
  the helicopter's own space), so the lit cabin shows: Garett (ivory-red, collar, tie, shades) on the bench facing the
  door, a small yellow figure with a bow beside him (**Rena, placeholder**), a warm cabin light, the slid-open door
  panel, a searchlight sweeping the roof, the rotor loop. States PARKED → `lift_off()` (up, then out, world time) →
  HOVER (bobbing ~8 m beyond the lip, the door floor ~0.5 m below it) → `fly_away()`.
- `JumpAssist` sits on the lip (local −Z = out). Each frame `evaluate()` judges the leap in the lip's space:
  **ASSIST** when airborne within 1.2 m before / 7 m past the lip, inside a 3.2 m lane, moving out at ≥ 5.6 m/s
  (sprint 8.5, walk 5) within 40° of the door, **or** anywhere within 3.6 m of the door (the near-miss catch, e.g. a
  late double jump); **MISS** when 8 m below the lip *out past it*; otherwise NONE.
- The assist: `Surge.force()` slow motion, the player is frozen (`process_mode` disabled, invulnerable) and carried
  along a Bezier arc (`arc_point`, 1.6 m over the higher end) into the cabin over 2.3 real seconds. Camera beat:
  first person turning to the doorway, a **third-person cut** from the Plaza side (Rhett's stand-in in duster, tall
  collar and fedora, posed mid-leap, the helicopter and the city below), back to first person for the door, then the
  landing (thump, a dip, the camera settles on Garett). `is_done()` completes the last mission step → end card.
- **A miss is fair:** falling past the lip fades out and puts Rhett back on the roof checkpoint with a hint ("Sprint up
  the ramp and jump"), no death and no reload; the helicopter waits. Falling off the building anywhere else kills
  (`ClubStory`, y < 100) and reloads the checkpoint.

## Light, sound, atmosphere
- `ClubBeat` (`scripts/club/club_beat.gd`): publishes the `beat` global (world time, **phase-locked to the music's
  real playback position**, so Surge freezes the club but the lights land on the audible beat); the strobe (a flash
  every 2 beats, every 4 after the floor kicks off, hidden between flashes), four laser fans (built at runtime, they
  blink in phrases), four moving heads (spots + additive cone beams), colour pools pulsing, speaker cones, the mirror
  ball, the LED wall (bars, diamonds, a chevron mix by 8-beat sections). `panic()` brings the house lights up so
  enemies stay readable in the strobes.
- `ClubSound`: prism_club from one player on a private `ClubMusic` bus (sent to Music, so Surge's low-pass applies;
  pitch follows the time scale like the old club's speakers). Mixed by area: muffled through the glass on the bridge
  (louder toward the sky door), full in the club, dull in the back of house and stairwell, faint under the wind on
  the roof, gone under the rotor during the leap. **Wind** is a procedural seamless loop (no asset), strong on the
  bridge and roof. Zones: `amb_city` outside, `none` in the club, `amb_servers` behind the scenes.
- `ClubAtmosphere`: thin fog outside with a height haze over the streets (the city reads 120 m down), dense violet
  haze inside the club.
- Lighting follows `docs/rendering.md`: a key light per space with a visible source, accent colours from the
  sources; the hall's show lights are the club's own.

## Performance (1080p, `tools/benchmark.gd`, RTX 2070, 2026-11-03; Market busiest view 215 in the same session)
Bridge 210-211, looking down from the bridge 273, arriving on the upper level 204-212, the dance floor from the balcony
206-211, the floor 221-250, VIP 242, back of house 239, roof 261-262 (helicopter hovering). The fight on the floor with
8 extra alert grunts on top of the full crowd (`grunts=8`, a stress case: in play the crowd has fled by then) 191.
What it took: SSR only outside (`ClubAtmosphere`), crowd bodies drawn to 21 m, 24 dancers, four real bottle shelves
(the rest cheap lit back-bar boxes; a bottle_shelf is ~31k triangles), a lean truss, unshaded glass with no bridge
roof panes, fewer/smaller hall lights (the strobe hidden between flashes), the bridge and roof guards standing calm
without physics until their trigger/a hit/gunfire, the City batcher in 100 m cells.

## New props (`build_props.py`, category `club2`)
moving_head, laser_projector, truss_segment, vip_booth, cocktail_table, ice_bucket, pool_lounger, parasol,
rooftop_fan, gogo_podium, windsock, beacon_mast, keg_rack, roll_cage, fire_table.

## Dev
`club_cp=N` (start at checkpoint N), `club_jump` (run the jump by itself from the roof), `club_leap_t=T` (hold the leap
at progress T, for captures); with the capture tool's `clean` it also hides the HUD.

## Files
`tools/gen_club.py`, `scenes/levels/club_level.tscn`, `scenes/levels/club.tscn`, `scripts/club/` (club_story,
club_beat, club_sound, club_atmosphere, club_helicopter, jump_assist, beacon_blink), `tests/test_club.gd`, the
`club2` props in `tools/blender/build_props.py` + `assets/models/props/`.

## Open questions (the user's call)
1. What follows the helicopter (the Docks?), and where Rena is: placeholder = she's in the cabin with Garett.
2. All lines and names (the DJ, the lieutenant, the lounges).
3. Should the music keep playing through the floor fight (now: yes, the DJ plays on; the house lights come up)?
4. The jump window (5.6 m/s, 40°, 3.6 m catch): forgiving enough? Should a miss cost a life instead of a reset?
5. Wind is synthesised at runtime; move it into `gen_sfx.py` as `amb_wind` when the audio pass comes.
