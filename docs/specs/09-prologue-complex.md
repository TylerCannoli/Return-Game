# 09 — Prologue: the government complex ("The Last Job")

**Story (from the user):** the player is a highly trained assassin with powerful cyberware (Surge is part of that cyberware). The first mission: he fights through a government complex to kill a man sitting behind a desk. It is his last job (DECISIONS #15; ordered by Garett through Corvus' deathbed deal, #28, never said here). Then the game cuts to him and his family (park → chase → wake).

**Tower pass (user, 2026-11-02):** the target sits at the top of a tower with the city behind him, reached by a glass elevator; more enemies, since Rhett is at full power. The guards fear him: radio chatter, some break and run, the target recognises him.

**Opening rework (user, 2026-11-03, DECISIONS #29–31):** Rhett walks into the lobby and tells the clerk he has an appointment; asked his name he answers "Rhett", the clerk says "Dear god..." and hits the alarm; a short cutscene of guards filing in is timed so combat starts exactly on the beat drop of "Terminal Breach". No more enemy waves: one group per area out of doors ahead (as in the Alley, spec 21). The exterior is no longer playable; it becomes a city backdrop seen from the lobby glass, the elevator and the 60 m executive level. The interior gets the Alley/chase level of detail.

## Flow
| # | Step (objective) | Where | Beat |
|---|---|---|---|
| 1 | Check in at reception | Lobby (start just inside the doors, weapons concealed) | Rhett: "Last one." Walk to the grand desk, `E` talks to the receptionist (dialogue below). "Dear god..." → he slaps the panic button → **alarm cutscene** (12.8 s, song-synced) → control returns on the drop. Step completes on the drop (`PrologueStory.is_done()`). |
| 2 | Clear the lobby | Lobby | 12 guards (LobbyGuard) already in position on the floor and both mezzanines open fire, released over ~1.6 s, with a 1.4 s Surge burst on the drop. Tutorial card "Full power." Cleared → the klaxon fades, the red lights keep pulsing low, Rhett: "Still on schedule." Opens door B. |
| 3 | Push through security | Security corridor + guard office | 6 out of side doors and the guard office. Opens door C. |
| 4 | Cross the data hall | Server hall | 12 (heavies) out of 4 north doors and 4 catwalk doors. Opens door D (west). |
| 5 | Clear the office floor | Office floor | 12 out of 3 west and 2 north doors (forward = −X). Opens door E. |
| 6 | Secure the elevator lobby | Elevator lobby | 9 (armour, heavies) out of 4 doors. Unlocks the elevator. |
| 7 | Take the elevator up | The glass elevator | 60 m ride over the city, radio chatter. |
| 8 | Clear the sky lobby | Sky lobby (y 60) | 10 gold elites (90 HP) out of 4 north doors. Opens door F. |
| 9 | Take the executive corridor | Executive corridor | 6 elites out of 4 side doors. Opens door G. |
| 10 | Keep the appointment | Target office | The target talks, raises his hands; one hit kills him → end card "THE LAST JOB". |

Every encounter is **one** WaveSpawner wave (`stagger` 0.5–0.7 s, `route_forward` + `min_ahead`, SpawnDoors on the walls ahead) except the lobby, whose single wave is started by the story. Total 67 enemies (was 10 multi-wave encounters). Fear: chatter on start and `flee_chance` 0.3–0.4 as before; the HUD shows "N LEFT" (no wave banner for single-wave encounters).

### The lobby dialogue (placeholder lines, the user's call)
RECEPTIONIST: Good evening, sir. I'm afraid we're closed to visitors after eight. / RHETT: I have an appointment. / RECEPTIONIST: At this hour? With whom? / RHETT: The Deputy Minister. Top floor. It was made a long time ago. / RECEPTIONIST: I... don't see anything on tonight's schedule, sir. / RHETT: You wouldn't. He doesn't write this kind down. / RECEPTIONIST: Of course. And your name, sir? / RHETT: Rhett. / *(he freezes)* / RECEPTIONIST: Dear god...

### The alarm cutscene (song time; the song starts on the button press at 48.10 s)
| Song s | Beat |
|---|---|
| 48.10 | Button: Terminal Breach starts hard at 48.10 (a phrase start, 8 bars before the drop), klaxon (`alarm_loop`, two tones on the 150 BPM beat), house lights drop to 25 %, red AlarmLights / Beacons / AlarmStrips pulse on the beat, objective cleared. |
| 48.55 | The clerk ducks (hands up) and runs round the feature wall to the staff side; gone. |
| 48.80 | Entrance shutters slam down one after another; the LobbyEncounter starts: 12 guards file out of 10 SpawnDoors (6 ground, 4 mezzanine) every 0.5 s and walk to the nearest free LobbyPost, guns up, never firing. Radio: "All units, lobby! It's him! It's RHETT!" … |
| 49.40 | Shot A: wide high angle from over the entrance, drifting in (Rhett's stand-in body at the desk). |
| 53.70 | Shot B: low over-the-shoulder from behind Rhett: the feature wall, guards behind the desk and on both mezzanines. |
| 57.95 | The near-silent break: back in first person, looking at the guards. COMMAND: "All units: weapons free on my mark." |
| 59.80 | RHETT: "Mark." |
| **60.90** | **The drop: control returns** (look, move, weapons drawn, damage on), guards released, Surge burst. |

## Music sync (`scripts/story/prologue_story.gd`, `Music.play_song`)
- `Music.play_song(slot, from_seconds, fade, jump_from, jump_to)` plays a one-off track from an offset; `Music.song_position()` returns `get_playback_position() + AudioServer.get_time_since_last_mix() − AudioServer.get_output_latency()` (Godot's sync recipe), or a real-time stand-in clock when nothing is audible (headless, missing file). Every cutscene beat waits on `song_position()`, never on a timer, so a frame hitch can't push the drop off the beat (it can only make the frame that reacts late).
- Offset = `DROP − CUTSCENE` = 60.90 − 12.80 = 48.10 s. Measured on the Windows build with audio: control returned at song 60.902–60.914 s (error +2 to +14 ms, one frame at most).
- **After the drop** the song plays on through the mission; at 171.50 s (the start of the ending's last break) it seeks back to 57.95 s (the first break), so the whole post-drop body (113.55 s) repeats and every loop lands on the drop again. The old `prologue_explore`/`prologue_combat` pair is no longer used: one track carries the mission, as the user asked.
- **Checkpoints:** the song persists across death reloads (`PrologueMain` keeps it). Dying in the lobby fight replays a short version: guards snap back to their posts, the song rewinds to 56.75 s, "weapons free on my mark" / "Mark." and the fight restarts on the drop. Dying later keeps the song going (if it stopped, it restarts at the break, 3 s before a drop).
- Surge doesn't slow music (the Music bus only gets the Surge low-pass), consistent with every other scene.

## Layout (north = −Z)
| # | Room | Bounds (x, z) | Dressing |
|---|---|---|---|
| B | Lobby atrium, 12 m | −20…20, 0…30 | South wall all glass (slim mullions) onto the avenue; glass entrance portal; **grand desk** (7 m faceted arc, glow bands, seal, monitors) under a ring chandelier; feature wall with "CIVIC TOWER" lettering, seal, two screens and fins; security line (scanners, turnstiles) in front of door B; sculptures, kiosks, queue posts, mezzanine offices, banners, pendants; warm key spot on the desk, cool fills. Alarm FX in `LobbyFx` (HouseLights, AlarmLights, Beacons, AlarmStrips, Shutters). |
| C | Security corridor + guard office | −3…3 / 3…10 | Scanner, turnstiles, monitor wall, gun rack, lockdown screen, red buzz tube. |
| D | Data hall | −18…18, −52…−24 | 112 `server_rack_lite` in 4 rows (own batcher, culled), CRAC units, NOC screens, aisle floor strips, catwalks, cyan key lights, red alarm tube. |
| E | Office floor | −52…−18, −52…−20 | 15 cubicle pods (own batcher, culled), glass meeting room with conference table and screen, lounge, kitchenette, pendants, dying tube. |
| H | Elevator lobby | −52…−16, −72…−52 | Gold: reception counters, sculptures, screens, "EXECUTIVE LIFT 60" sign, pendants, the glass shaft. |
| U | Sky lobby (y 60) | −52…−16, −84…−66 | Glass W/E (slim gold mullions), lounges facing the city, bookshelves, screens, sculpture. |
| F | Executive corridor | −38…−30, −100…−84 | Runner, portraits, dying tube. |
| G | Target office | −52…−16, −124…−100 | Glass N/W/E, `exec_desk` + `exec_chair`, bookshelves along the south wall, conference table, sofa set, flags, balcony. |

New Blender props (category `complex2`): grand_desk, security_scanner, turnstile, monitor_wall, linear_pendant, exec_desk, exec_chair, bookshelf, lobby_sculpture, crac_unit, conference_table, wall_display, kiosk, stanchion, server_rack_lite. Floors stay the glowing grid with per-room colours and cell sizes; the outdoor ground is wet asphalt (`paving = 1`), sidewalks a dark grid. Signs are `Label3D` with HDR colour.

## The city backdrop (non-walkable, no collision)
- A street grid around the complex block (roads every 64 m, 16 m wide); blocks split into 1–4 buildings. Heights are set by distance from the executive level so you **look down** across rooftops (neon roof edges, clutter, helipads, roof signs) out to ~330 m, with four hero towers framing the views, a dense skyline beyond, a far ring of silhouettes with beacons, a 290 m landmark due north and four hologram billboards.
- **CityTraffic** (`scripts/world/city_traffic.gd`): every road has 4 lanes of glowing car streaks (head-light white one way, tail-light red the other, a few neon) in one MultiMesh moved in the vertex shader from `world_time` (no CPU, Surge slows it), plus a MultiMesh of sodium street lamps.
- **The front avenue** (seen through the lobby glass): real `TrafficLane` cars, crosswalk, signals, lamp posts, bollards, and shopfronts with signs across the road.
- **AltitudeFog** thins the fog to 0.0075 at the top with a light street haze, so distance reads in layers.

## Performance: culling
No occlusion culling, so geometry renders through walls. `BackdropCull` (`scripts/world/backdrop_cull.gd`) hides whole subtrees, each with its own StaticBatcher (kept out of the main one via group `dynamic`):
- `City/North` (everything but the avenue) shows only above 4.5 m (the ride, the executive level); `City/South` (the avenue and the blocks across it) also shows from the lobby.
- `RackCull`: the data hall racks show from the security corridor, the hall and the office floor; `PodCull`: the office pods from the offices, the hall and the elevator lobby.

## Systems
- **MissionDirector / MissionStep** as before (step 1's condition is the `Story` node; checkpoint resume calls its `mark_done()`).
- **PrologueStory** (`scripts/story/prologue_story.gd`, the `Story` node in complex.tscn): dialogue, alarm FX (lights pulse on the song's beat), shutters, cameras (`shot_a`/`shot_b`: from, look-at, to), Rhett's stand-in body for third-person shots (`RHETT_COLOR`, a pale coat), guard posts, the drop, the song and checkpoint handling. `drop_error` holds the measured offset.
- **Clerk** (`scripts/story/clerk.gd`): suit, tie, headset; `talk()`, `shock()`, `press_alarm()` (reach clip, `alarm_button` sound, `pressed` signal), `flee()` along `escape_path` with hands up.
- **LobbyGuard** (`scripts/story/lobby_guard.gd`, `scenes/missions/lobby_guard.tscn` inherits grunt.tscn): while `held` it walks out of its door to `post` (navmesh) and holds an aim pose without telegraphing or firing; `release()` makes it an ordinary Grunt (AIM if it can see Rhett). Shooting it early releases it.
- **PrologueMain** (`scripts/story/prologue_main.gd`): Main without scene music (the story owns it).
- **Elevator, AltitudeFog, MissionTarget, fear (chatter, fleeing)** unchanged.

## Audio
- Ambience: `amb_hotel` in the lobby (quiet, no music during the talk), `amb_complex` default, `amb_servers` in the data hall, `amb_office` upstairs.
- New SFX: `alarm_loop` (two-tone klaxon on the 150 BPM beat, 3.2 s loop), `alarm_button`.
- Music: `terminal_breach.ogg` (user-supplied, DECISIONS #29).

## Testing
- `tests/test_prologue.gd`: the offset lands on a bar and on the drop; the song clock starts at the offset and jumps back; a held LobbyGuard aims but never fires until released; the backdrop culling rects.
- A scripted headless run (autoplay story, kill each group via HeadHitbox, ride the elevator) reaches `mission_complete`; drop error on the stand-in clock +2–6 ms. Resuming at checkpoint 1 replays the short lobby restart.
- GPU captures of each room and the cutscene; benchmarks at the lobby, the 12-guard fight, the data hall, the offices, the elevator lobby and the executive level.
