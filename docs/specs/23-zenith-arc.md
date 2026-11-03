# 23 — The Zenith arc: Plaza → Hotel + Penthouse → Sky bridge + PRISM → the roof jump

Status: building (user, 2026-11-03). Follows the Night Market (spec 22), which ends at the Plaza gate.
Three scenes, built in parallel; this file keeps them consistent. Story lines are placeholders for the user.

## The user's brief
> The street leads to the plaza where they try to keep us out of the hotel. In a rage we recognise one of the
> guards and scream "Where's my daughter?" before slaughtering our way up, to Garett's room in the penthouse,
> which is empty except our daughter's bow on the couch. We take a sky bridge to the other tower of the building,
> where the top floors and roof are a nightclub. The last part of the club requires you to jump off the nightclub
> roof into a helicopter. Each area needs the same level of detail as the alley and the market.

## Geography (shared by all three scenes)
- **The Zenith** is two towers on the north side of the Plaza, joined near the top by a glass **sky bridge**.
  - **Tower A (west): the Zenith Hotel.** A grand lobby on the ground floor, guest floors, a service core, and
    **Garett's penthouse** on the top floor (~120 m). The sky bridge leaves from the penthouse level.
  - **Tower B (east): PRISM.** Its top floors and roof are the nightclub. The bridge arrives on the club's upper
    level.
- **The Plaza** is a big formal square in front of the towers, with a fountain ring and a sign tower (district
  plan), gold/white light, and long sightlines. The Night Market's Plaza gate opens onto its south side; the
  Zenith's entrance canopy is on its north side.
- Height and skyline must agree: from the Plaza you see both towers and the bridge high up (lit); from the
  penthouse and bridge you see the Plaza far below and the city; from PRISM's roof, the whole city.

## Palettes (DECISIONS #5/#12, from the district plan)
| Area | Lines | Enemies |
|---|---|---|
| Plaza | gold `ffd36b`, warm white `fff4d6`, cyan `2ee6ff` | red `ff2e3d` |
| Zenith Hotel | violet `8c4dff`, blue `3d7bff`, pale `e8e4ff` | amber `ffb020` |
| PRISM | purple `b026ff`, pink `ff2e9a`, green `4dff6a` | yellow `ffe53d` |
Silva elites (lieutenants' men) stay gold `ffcc40`; Garett's colour is the ivory-red of the chase truck.

## Scenes
1. **Plaza** (`tools/gen_plaza.py` → `scenes/levels/plaza_level.tscn`, `scenes/levels/plaza.tscn`).
   Enter from the market gate. Silva guards hold the square and the hotel steps; civilians and neutrals at the
   edges (market systems: Crowd, neutral grunts, Commotion). The guards try to turn Rhett away. Rhett recognises
   one of them (an old Silva soldier he knew: placeholder name **Dez**), and in a rage screams
   **"WHERE'S MY DAUGHTER?"**. It kicks off: one group per area out of doors ahead (DECISIONS #31), plus the
   ones already standing there. Fight across the square to the hotel entrance → next scene.
2. **Zenith Hotel + penthouse** (`tools/gen_hotel.py` → `scenes/levels/hotel_level.tscn`, `scenes/levels/hotel.tscn`).
   Lobby (grand, reception, lounge, the bank of lifts shut down), up through the building (service stairs / lift
   shaft / atrium balconies; a few distinct floors: a guest corridor, a ballroom or restaurant floor, a security
   floor), each a fight, to **Garett's penthouse**: luxurious, quiet, **empty except Rena's bow on the couch**
   (gear piece `Bow`, her soft yellow `ffe680`-ish, the only colour in the room like the seat belt in the wake
   scene). Interact → Rhett's moment (placeholder lines) → the reason to cross: radio chatter / a sign that
   they moved her across the bridge to PRISM. The penthouse's bridge door → next scene.
3. **Sky bridge + PRISM + the roof** (`tools/gen_club.py` → `scenes/levels/club_level.tscn`, `scenes/levels/club.tscn`).
   Start on the glass sky bridge (enemies at the far end, the city below, wind). Into PRISM's upper level: an
   original multi-level nightclub (dance floor below, balconies and catwalks over it, DJ booth, bars, VIP lounges,
   lasers and strobes on the beat, crowds that panic). Fight down/around and up to the **roof**: a rooftop
   lounge, helipad, Garett's helicopter lifting off. **Rhett jumps off the roof into the helicopter**: a timed
   run and leap with forced Surge slow motion, landing in the open cabin door → end card.

## Shared rules
- Detail bar: the Alley (spec 21) and the Market (spec 22). Dense Blender props, purposeful lighting
  (`docs/rendering.md`), the floor scheme (`floor_plane(paving=1)` outdoors, `sidewalk()` for pavements,
  `interior_floor(kind=...)` inside), FireFx/Flicker, signage, cables, depth.
- Combat: one group per area, out of `SpawnDoor`s ahead (`door_encounter` in gen_alley.py), Squads, executions,
  cred drops (market). The opening fight in each scene should be hard (Rhett is still short on Surge unless the
  player bought the upgrade).
- Performance ≥ 200 fps at 1080p (the chase is the only exception, DECISIONS #33).
- Rhett's look (DECISIONS #32): duster, tall collar, fedora, for any third-person shot.
- Music: reuse slots (`district_explore`/`district_combat` for the Plaza and hotel, `prism_club` in PRISM); new
  tracks are a separate job.
- Placeholders for the user: all dialogue and names (Dez, staff, the club's DJ), and what happens after the
  helicopter (the Docks finale, DECISIONS #24).
