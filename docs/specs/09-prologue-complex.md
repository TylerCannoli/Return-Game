# 09 — Prologue: the government complex ("The Last Job")

**Story (from the user):** the player is a highly trained assassin with powerful cyberware (Surge is part of that cyberware). The first mission: he fights through a government complex to kill a man sitting behind a desk. It is his last job. Then the game cuts to him and his family, where something happens that kickstarts the game. *(The family scene isn't built yet; the mission ends on an end card.)*

## Look
A sterile, cold palette, distinct from every district area:
- **Complex:** white `#e6f2ff`, ice cyan `#73d9ff`, steel blue `#4073e6`.
- **Alarm accents:** red `#ff2633`, used for locked doors and alarm strips.
- **Security enemies:** hot orange `#ff7319`. **Executive guards (elite):** gold `#ffcc40`, 90 HP.
- **The target:** a white-gold mannequin, seated, unarmed.

## Layout (one floor; north = −Z; the player starts outside to the south)
| # | Room | Bounds (x, z) | Character | Fight |
|---|---|---|---|---|
| A | **Checkpoint courtyard** (outdoors) | −16…16, 30…62 | Guard booth, vehicle barriers, concrete jersey barriers, flagpoles, the building facade with the seal | 3 → 3 |
| B | **Lobby atrium** | −20…20, 0…30, 12 m tall | Security scanner gates, reception, columns, a mezzanine on both sides reached by ramps, a giant seal on the north wall | 3 → 4 |
| C | **Security corridor** | −3…3, −24…0 | Narrow, with a glass checkpoint and turnstiles; a guard office behind a window | 2 → 3 |
| D | **Server hall** | −18…18, −52…−24 | Rows of server racks with blinking LEDs, cold-aisle cyan lighting | 3 → 4 |
| E | **Office floor** | −52…−18, −52…−20 | A grid of cubicles, glass meeting rooms, a printer, a water cooler | 4 → 4 |
| F | **Executive corridor** | −37…−31, −82…−52 | Long and quiet: portraits (glowing frames), benches, plants | 2 elite → 2 elite |
| G | **Target office** | −48…−20, −104…−82 | Big desk, a window wall onto the city, bookshelves, flags, a sofa set; **the target** | — |

Doors between rooms are **locked (red)** until that room's fight is cleared. Then they slide open and turn ice cyan.

## Mission system
- **`MissionDirector`** (`scripts/missions/mission_director.gd`) runs ordered **`MissionStep`** children. Each step has objective `text`, an optional `waypoint` (Marker3D), and a completion condition: `encounter` (a WaveSpawner is done) or `target` (a node died). It can also `open` a `Door` on completion.
- **Events:** `GameEvents.objective_changed(text, has_waypoint, waypoint)` and `mission_complete(title, subtitle)`.
- **HUD:** the objective line (top left), a waypoint diamond with distance (clamped to the screen edge when off-screen), and the end card (fade to black + title).
- **Steps:**
  1. Breach the checkpoint (A).
  2. Get inside (B).
  3. Push through security (C).
  4. Cross the server hall (D).
  5. Clear the office floor (E).
  6. Take the executive corridor (F).
  7. Eliminate the target (G).
- **End card:** "THE LAST JOB", then "Mission complete · Enter to replay". This is a placeholder until the family scene exists.

## The target
`scenes/enemies/target.tscn`: a seated mannequin (shared `NeonMannequin` builder) behind the desk. He raises his hands when the player comes within 7 m. One hit kills him: he shatters, emits `died`, and the mission completes.

## Build
- **`tools/neon_gen.py`:** the shared generator helpers, extracted from `gen_district.py` (the district output must not change).
- **`tools/gen_complex.py`:** writes `scenes/missions/complex.tscn`. `scenes/missions/prologue.tscn` = complex + player + HUD + Main, and becomes the **main scene** (the story starts here). The district stays playable via `scenes/district_main.tscn`.

## Testing
- Headless: a scripted run through all 7 steps (teleport, kill each wave) reaches `mission_complete`; every door opens in order.
- gdUnit4: `Door` open state; `MissionDirector` advances on encounter clear and on target death.
- GPU captures of every room; a benchmark.
