# 10 — Inciting incident: park → chase → crash → wake

**Story (from the user):** six months after the last job, Rhett has been home a while and is a little rusty. A nice day at the park with his daughter; driving home, they're tailed, then chased: motorcycles jump overhead from ramps, a helicopter cuts off the road (forcing a hard left). Then a huge armoured vehicle hits them, the car rolls, he takes several blows to the head and blacks out. He wakes up, and his daughter is gone. She was taken by **his former employers, the people who said he could leave**. Title: **"RHETT TURN HER"**.
Visual plan: `docs/family-scene-plan.html` (the drive is now a chase). Simple first; visuals get pushed further in the Blender pass.

## Placeholders until the user decides
- The daughter's name and age: she's "kiddo" in dialogue, about 7.
- The former employers' name and logo are TBD. Their vehicles are matte black with a single red light strip.

## Scenes
| Scene | File | Mode |
|---|---|---|
| Park | `scenes/story/park.tscn` (`tools/gen_park.py`) | Playable, unarmed: swing (E ×3), ice cream (E), walk to the car (E) |
| Chase + crash | `scenes/story/chase.tscn` (`tools/gen_chase.py`) | On rails, mouse look from the driver's seat; scripted forced-Surge moments; shanty town → downtown |
| Wake | `scenes/story/wake.tscn` | Playable, stumbling, colour drained except her yellow; ends on the title card, then the district |

## Story tools (reused by every later cutscene)
- **`StoryScript`** (`scripts/story/story_script.gd`): a base class for scene sequences with awaitable helpers: `say()`, `wait()`, `fade()`, `prompt_interact()`, `objective()`, `title()`.
- **HUD story mode:** hides the combat HUD and shows subtitles (speaker + line), the "[E] …" prompt, full-screen fades, the title card, and a colour-grade layer (desaturate everything except a kept hue).
- **`Surge.force(seconds)`:** a scripted slow-motion that ignores the meter (cinematic beats).
- **Player:** `armed` (pistol hidden/disabled) and `stagger` (slow, swaying movement for the wake scene). New input: `interact` = E.

## The chase timeline (seconds)
World time (forced Surge slows it, so these are the profile's times; `ChaseDirector`).
The car follows a fixed path: north (-Z) up the main road in the right lane, a hard
left (radius 10 m) into the side street at z = -880, then west to the cross street at
x = -48. Speed: 14 m/s cruise, floored to 34 m/s, braked to 16 m/s for the turn,
then up again at 7 m/s². The truck's timing is solved from the profile, so the impact
always lands at the cross street.

| Time | Distance | Beat |
|---|---|---|
| 0 | 0 m | Calm drive out of the park into the **shanty town**: stacked corrugated shacks both sides, tenements behind, cables, laundry, signs, fires in drums, market awnings. Her song on the radio. |
| 13 | 182 m | A black SUV appears behind. 15: "…We've got company." |
| 18.5 | 259 m | Rhett floors it (14 → 34 m/s); the radio cuts; engine roar, chase music |
| 21.6 | 341 m | Two motorcycles, **Silva elites in gold heavy armour**, come up the right shoulder past the car |
| 25.0 | 455 m | They hit the **road-works ramp** on the right shoulder (steel plate on trestles, barriers, cones, work light; lip at (4.8, 1.6, -480), angled 18° left) and jump the shanty market-lane junction; forced Surge 2.5 s at 25.3. They land in the left lane ahead (~27 m on), and the lead rider turns and aims a pistol back at the car while they pull away (gone by ~29.7). |
| 25–30 | | The shanty gives way to mid-rise shops with shacks on their roofs (from z -560), then the **downtown canyon** (from z -700): towers 30–95 m right at the kerb, two overpasses (z -735, -805), billboards, vertical signs |
| 32.5 | 761 m | The helicopter comes down the canyon from ahead, nose and searchlight on the car |
| 35.8–36 | 830 m | It **settles low in the main road just past the side street** (5 m up), blocking it; forced Surge 1.6 s on it. 34.6: "Daddy, the light!" |
| 36.45 | 844 m | Stand on the brakes (nose dives): **tyre screech** (`tyre_screech`), "Hang on!" |
| 37.6–38.5 | 872–888 m | The **hard left** into the side street at 16 m/s: body roll, the camera looks into the turn. The helicopter climbs straight up out of the canyon, its light following. |
| 38.8 | 896 m | Flooring it again. "Almost clear. Almost—" |
| 39.9 | 916 m | The armoured truck comes out of the cross street's north arm: forced Surge 3 s; she reaches for him; "DAD!" Through its windscreen: the driver and **Garett Silva** in the passenger seat. |
| 40.3 | 928 m | It T-bones the passenger side → 2.5 rolls, shoved 13 m south into the cross street's south arm; three head hits (white flash + screen cracks + colour drain); black, ringing |

The wake scene puts the wreck where the roll ends (`ChaseDirector.IMPACT_POS + ROLL_OFFSET`,
on its roof at (-51.2, 1.5, -868.8)); her yellow trail runs down the south arm, where the
truck stopped (Garett walking over is a later beat). Trail bits, debris and skid marks
sit on the ground (y ≈ 0), not at the wreck's origin height.

### Set pieces and people
- `tools/gen_chase.py` owns the layout; the numbers it shares with `ChaseDirector`
  (ramp, side street, cross street) are listed in both files' headers. Buildings line
  every street the camera sees, and every road ends in a building.
- Shanty props (`build_props.py`, category "shanty"): `shanty_shack`, `shack_stack`,
  `water_tank`, `satellite_dish`, `tarp_awning`, `corrugated_wall`.
- People in vehicles: `VehicleCrew` (`scripts/story/vehicle_crew.gd`) seats NeonMannequins
  with Outfit gear by rigid-pivot posing (riders tucked on the bars, one turning to aim;
  the truck's driver on the wheel, Garett leaning on the dash). It is the one place to swap
  for the skeleton/animation system. The armoured truck's cab is hollow with real glass and
  `DriverSeat` / `PassengerSeat` empties (spec 15).
- The daughter is reparented under the car's `BackSeat` marker (`Daughter.sit_on`), so she
  moves on the same frame as the car. (She used to copy the seat's transform in
  `_physics_process`, a tick behind the car, which updates in `_process`; in Surge,
  physics ticks only ~6 times per real second, so she visibly lagged and jittered.)
- Performance: the chase environment (`chase_environment.tres`, the park look without SSR)
  and the level's StaticBatcher ranges (props 60 m, kit 65 m) keep it ≥200 fps at 1080p.

## Daughter
A child-scale `NeonMannequin` (×0.62) in soft yellow `#ffe680`. She follows Rhett, runs ahead to points of interest, sits on the swing, holds an ice cream, and rides in the back seat.

## Testing
- Headless: each scene's StoryScript runs start to finish with interactions auto-confirmed (a `debug_autoplay` flag); the scene transitions fire.
- GPU captures of the key frames.
