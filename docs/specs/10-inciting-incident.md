# 10 — Inciting incident: park → chase → crash → wake

**Story (from the user):** six months after the last job, Rhett has been home a while and is a little rusty. A nice day at the park with his daughter; driving home, they're tailed, then chased: motorcycles jump overhead from ramps, a helicopter cuts off the road. Then a huge armoured vehicle hits them, the car rolls, he takes several blows to the head and blacks out. He wakes up, and his daughter is gone. She was taken by **his former employers, the people who said he could leave**. Title: **"RHETT TURN HER"**.
Visual plan: `docs/family-scene-plan.html` (the drive is now a chase). Simple first; visuals get pushed further in the Blender pass.

## Placeholders until the user decides
- The daughter's name and age: she's "kiddo" in dialogue, about 7.
- The former employers' name and logo are TBD. Their vehicles are matte black with a single red light strip.

## Scenes
| Scene | File | Mode |
|---|---|---|
| Park | `scenes/story/park.tscn` (`tools/gen_park.py`) | Playable, unarmed: swing (E ×3), ice cream (E), walk to the car (E) |
| Chase + crash | `scenes/story/chase.tscn` (`tools/gen_chase.py`) | On rails, mouse look from the driver's seat; scripted forced-Surge moments |
| Wake | `scenes/story/wake.tscn` | Playable, stumbling, colour drained except her yellow; ends on the title card, then the district |

## Story tools (reused by every later cutscene)
- **`StoryScript`** (`scripts/story/story_script.gd`): a base class for scene sequences with awaitable helpers: `say()`, `wait()`, `fade()`, `prompt_interact()`, `objective()`, `title()`.
- **HUD story mode:** hides the combat HUD and shows subtitles (speaker + line), the "[E] …" prompt, full-screen fades, the title card, and a colour-grade layer (desaturate everything except a kept hue).
- **`Surge.force(seconds)`:** a scripted slow-motion that ignores the meter (cinematic beats).
- **Player:** `armed` (pistol hidden/disabled) and `stagger` (slow, swaying movement for the wake scene). New input: `interact` = E.

## The chase timeline (seconds)
| Time | Beat |
|---|---|
| 0 | Calm drive at golden hour; radio; dialogue |
| 14 | A black SUV appears behind. "…We've got company." |
| 19 | Rhett floors it (14 → 34 m/s); the radio cuts; engine roar |
| 25 | Two motorcycles launch from a roadside ramp and arc over the car: forced Surge for 2.5 s |
| 33 | A helicopter drops in low across the road ahead: forced Surge for 1.5 s; the car swerves |
| 41 | The intersection: an armoured truck from the right; forced Surge for 3 s (headlights, she reaches for him) |
| 44 | Impact → rollover (2.5 turns); three head hits (white flash + screen cracks + colour drain); black, ringing |

## Daughter
A child-scale `NeonMannequin` (×0.62) in soft yellow `#ffe680`. She follows Rhett, runs ahead to points of interest, sits on the swing, holds an ice cream, and rides in the back seat.

## Testing
- Headless: each scene's StoryScript runs start to finish with interactions auto-confirmed (a `debug_autoplay` flag); the scene transitions fire.
- GPU captures of the key frames.
