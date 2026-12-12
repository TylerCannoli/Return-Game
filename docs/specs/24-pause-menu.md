# 24 — Pause menu

**Status:** built (2026-12-12)

## Goal
Pressing **Esc** anywhere in the game pauses it and opens a small neon menu in the HUD/shop style.
Esc again (or RESUME) goes straight back into the game.

## Behaviour
- **Autoload `PauseMenu`** (`scenes/ui/pause_menu.tscn` → `scripts/ui/pause_menu.gd`), a `CanvasLayer`
  on layer 100 (above the HUD, the `Story` overlay and the shop on 20), `PROCESS_MODE_ALWAYS`. It works
  in every scene, story scenes included, with no per-scene setup.
- **Opens** on `ui_cancel` (Esc) in `_unhandled_input`, only when the tree is not already paused. So it
  does not open over the shop (which handles Esc itself and pauses the tree) or the mission end card.
- **Freezing the world:** `Main` sets its scene root to `PROCESS_MODE_ALWAYS`, so `get_tree().paused`
  alone would not stop the scene's nodes. On open the menu remembers the current scene's
  `process_mode`, sets it to `PAUSABLE`, then pauses the tree (which also stops physics). Resume restores
  the old mode. Nodes that are explicitly `ALWAYS` (HUD, cred HUD, `Story`, the audio autoloads) keep
  running, which is what we want: music and ambience keep playing, ducked by 8 dB on the Master bus.
- **Mouse:** visible while open. On resume the mouse is re-captured **one frame later**, so the click on
  RESUME can't also fire the gun (weapons only fire with a captured mouse).
- `Player` and `SeatedCamera` no longer free the mouse on Esc themselves; the menu does it.

## Options
| Item | Action |
|---|---|
| RESUME | Close and unpause. |
| RESTART CHECKPOINT | `Main.restart()` if the scene is a `Main` (keeps `MissionDirector.checkpoint`), else reloads the scene. |
| QUIT TO DESKTOP | `get_tree().quit()`. |

Keys: W/S or arrows to choose, E/Enter/Space to pick, Esc to resume. Mouse: hover picks, click activates.

## Known limits
- Story scripts pace dialogue with real-time timers (`create_timer(..., process_always = true)`), so a
  subtitle that is on screen when you pause keeps counting down behind the menu. Gameplay, enemies,
  physics and the player are frozen.
