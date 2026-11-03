# 21 — The Alley (first finished area)

Status: building (user brief 2026-11-02). Replaces the district grid as the first playable area after the wake scene.
Area order (DECISIONS #24) puts the Rail Yard second; the user's brief for this level ends in a tunnel to the
**market district**, so the tunnel exit currently loads `district_main.tscn` until the next level exists.

## The brief (user, 2026-11-02)
> You go through a dark alley, enemies waiting and you have no gun. The game teaches you the claw: on an
> unarmoured opponent press X instead of V for an execution, where you stick it through them and they slowly
> shatter and fall around your weapon. Rhett picks up the pistol, fights his way out of the alley into the next
> street, which has cars driving across it fast that will kill. Fight across to the other side, then through a
> tunnel into the market district. Take great care: this is one of the finished areas.

## Flow
| # | Space | Beat | Teaches |
|---|-------|------|---------|
| 1 | **Dead end** (start, z 0) | Rhett drops in from the wake chase: fence behind him, her yellow trail on the wet ground leads in. No gun. | Movement, the dark |
| 2 | **Narrow alley** (north leg) | A lone thug with a pipe on the phone, back turned. | V = claw strike; X = execution on an unaware / unarmoured enemy |
| 3 | **Kitchen courtyard** (east leg) | Two thugs (pipe, knife) rush; a gunman at the burning barrel on the loading dock shoots. He drops the **pistol**. | Close the gap with cover, claw under fire, pick up the pistol (E) |
| 4 | **Fire-escape alley** (north leg 2) | Gunmen on the ground and a fire-escape balcony; an armoured enemy in wave 2. A gate opens on the clear. | Pistol, reload, Surge (short), armour must break before an execution |
| 5 | **The street** | Four lanes of fast traffic (cars kill player and enemies). Gunmen on the median and far sidewalk. | Timing, Surge to cross, cars as hazards |
| 6 | **Underpass tunnel** | Strip-lit tunnel; ambush from maintenance alcoves. Warm market light at the far end. | Everything together |
| 7 | **Tunnel mouth** | Exit trigger → end card "THE ALLEY" → next scene. | — |

Rhett's Surge is short here (2 s meter; the crash damaged it, story plan). `Main.surge_seconds` sets it per scene.

## Execution (X)
- **Who:** a `Grunt` that is alive, has **no intact armour** (`armor_pieces()` empty) and is not already being
  executed, within 2.6 m (flat), inside a 50° cone of the camera, with clear line of sight.
- **Armoured** target in range: the HUD flashes "BREAK THE ARMOUR" and nothing happens (dry sound).
- **Prompt:** when a target is valid, the HUD shows `X  EXECUTE` under the crosshair and the target's outline brightens.
- **Sequence** (player time, ~1.9 s): snap to 1.1 m in front of the target and turn to face its chest (0.18 s) →
  the claw drives through the chest (stab sound, shake, sparks); the target is impaled and frozen →
  the body cracks outward from the wound and its facets peel away and fall around the blade (slow shatter) →
  the claw pulls free. Player movement and look are locked and the player takes no damage during it.
- **Reward:** +30 health and a full Surge refill (vs 25% for a normal kill), so executions are worth the risk.
- **Slow shatter:** `Shatter.spawn_slow()`: every facet holds in place until a crack front reaches it
  (delay grows with distance from the wound, 0.1–1.3 s, plus jitter). The front flashes facets brighter as it
  passes; released facets drop with little speed (gravity, slight outward drift), bounce and fade.

## Enemies
- `Grunt.weapon_kind`: `"gun"` (default), `"pipe"` or `"knife"`. Melee thugs chase on the navmesh (faster,
  4.2 m/s), wind up a telegraphed swing (weapon glows white, 0.45 s; knife 0.3 s), and hit for 22 (knife 16) if the
  player is still within 2.1 m and in front. Getting hit by the claw interrupts a windup.
- `Grunt.unaware`: starts idle (on the phone/smoking pose, facing `rotation.y`) until it sees the player (front cone
  110°, 14 m, LOS), hears a shot within 18 m, gets hit, or the player comes within 1.6 m. Crouching halves the hearing
  and touch range.
- `Grunt.drops`: weapon name spawned as a `WeaponPickup` where it dies (the courtyard gunman drops `"pistol"`).
- **`Squad`** (`scripts/world/squad.gd`): hand-placed grunts as children, an optional `Trigger`, chatter lines. It
  implements the encounter interface (`start`, `is_done`, `mark_done`) and emits `encounter_started/cleared`, so a
  `MissionStep` can wait on it like a `WaveSpawner`. When one member is alerted, the rest follow after 0.5 s.

## Spawning (user, after the first playtest)
- **Enemies always come from in front, one wave per area, out of doors.** The fire escape, the street and the
  tunnel each have one wave (5, 6, 6) that files out of `SpawnDoor`s: inaccessible doors on the walls ahead
  (side doors and a balcony door, the far-side shopfronts, the tunnel's maintenance doors). The leaf slides into
  the wall, the lamp turns amber, an enemy steps out to a point in front, the door shuts. `WaveSpawner.stagger`
  spaces them (0.7–0.9 s); `route_forward` + `min_ahead` keep spawn points ahead of the player.
- The smoker and the courtyard are hand-placed (they are waiting for you, part of the story).
- **Traffic-aware AI:** enemies never pick a spot in a lane (`TrafficLane.on_road`), wait at the kerb when a car
  is coming, and jump out of a lane when one is about to hit them (`TrafficLane.escape_from`). The exception: an
  enemy mid-aim at Rhett holds its ground and can be run over.

## Pistol pickup
- `WeaponPickup` (`scripts/combat/weapon_pickup.gd`): a slowly turning, glowing pistol above the ground. Within 1.8 m
  the HUD shows `E  TAKE PISTOL`; E gives it. `Arsenal.give(name)` keeps every weapon node (disabled) so weapons can be
  added mid-level; `Player.loadout` is updated. Pickup has `is_done()` so a `MissionStep` can wait on it.

## Traffic
- `TrafficLane` (`scripts/world/traffic_lane.gd`): a `Node3D` lane along its local −Z from `length` metres. Spawns a
  random vehicle (`suv`, `family_car` in random neon colours, `motorcycle`, rarely `armored_truck`) every
  `interval` (random range) at `speed` (random range, 22–32 m/s) in **world time**, so Surge makes crossing possible.
- Each car is an `Area3D` kill box: player → `take_damage(999)`; grunts → shattered by the impact. Plays `car_pass`
  (doppler whoosh, positional) as it passes, a `horn` sometimes when the player is in its lane ahead.
- Headlights: emissive light bars plus a soft projected cone on the asphalt, visible before the car arrives; the
  lane ends hide in road tunnels on both sides.
- Lanes start with cars already on them (`prewarm`), and `MissionDirector` checkpoints restart traffic cleanly.

## Look
- Wet asphalt floors (`paving = 1`) outdoors; puddles mirror the signs. Grid sidewalks with kerbs along the street, a `service` grid variant in the tunnel (docs/rendering.md).
- Alley: very dark. Magenta / violet / cyan neon from the district palette, but sparse: a few signs, flickering
  tubes, fire-escape ladders, AC units, cables, steam vents, dumpsters, trash bags, laundry lines, a burning barrel
  (orange, the courtyard's key light). Enemies orange (`ff5a1a`).
- Street: sodium amber streetlights and white/red vehicle lights; enemies magenta for contrast.
- Tunnel: cold teal strip lights, some dead; the far mouth glows market gold/cyan (lanterns, a `NIGHT MARKET` sign).

## Files
- `tools/gen_alley.py` → `scenes/levels/alley_level.tscn` (edit the generator, not the scene).
- `scenes/levels/alley.tscn`: `Main` (music, ambience, `surge_seconds = 2`, `next_scene`), level, player
  (`loadout = []`), HUD, `AlleyStory` (`scripts/story/alley_story.gd`: lines and tutorial prompts).
- New systems: `Squad`, `TrafficLane`, `WeaponPickup`; `Grunt` (melee, unaware, drops, impale), `Shatter.spawn_slow`,
  `Arsenal` execution and `give()`, `Player.look_locked` / `invulnerable`, HUD prompt. Input action `execute` (X).
- Audio: `car_pass` (variants), `horn`, `execute_stab`, `execute_shatter`, `pickup`.
- `wake_story.gd` → loads the alley instead of the district.

## Open (the user's call)
- Story lines in the alley (the thug's phone call, Rhett's lines) are placeholders.
- Whether Garett makes contact here (the user: "don't know yet").
- The tunnel leads to the market as briefed; the plan's Rail Yard is second in DECISIONS #24.
