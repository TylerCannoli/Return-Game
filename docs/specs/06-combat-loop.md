# 06 — Combat loop (W2)

**Goal:** a complete, replayable ~2-minute fight in the test room: waves of grunts, player health, death and restart, and a room-clear state.

## Pieces
| Piece | Path | Role |
|---|---|---|
| `Main` | `scripts/main.gd` on `scenes/main.tscn` | Game flow. Player death → "YOU DIED" → restart after 2.5 s real time. Room clear → "ROOM CLEAR · press Enter". Restart = `Surge.reset()` + reload the scene. |
| `WaveSpawner` | `scenes/world/wave_spawner.tscn` + `scripts/world/wave_spawner.gd` | Spawns grunts at `Marker3D` children, preferring points far from the player. Waves `[2, 3, 4]`, 1.5 s before the first, 2.5 s between waves. Emits `GameEvents.wave_changed` / `room_cleared`. |
| Player health | `scripts/player/player.gd` | 100 HP, regen 12/s after 4 s without damage. On death input stops and the camera drops and tilts. |
| HUD | `scripts/ui/hud.gd` | Health bar (bottom left), damage vignette flash (real time), a damage-direction arc around the crosshair, a wave banner, and centre messages. |

## Rules
- A wave starts when the previous wave is fully dead, after the delay. Wave N spawns `waves[N]` grunts at once, each with a spark burst at its spawn point.
- Spawn point choice: sort by distance from the player, descending, and take the furthest. Never spawn within 6 m of the player.
- While dead: no movement, no firing, no Surge (Surge is reset).
- Debug refill (K) only works in debug builds (`OS.is_debug_build()`).
- The Surge showcase (bolt emitter, spinners) is removed now that real enemies exist.

## Testing
- Headless scene check: killing every grunt advances waves 1→3 and then emits `room_cleared`; player damage to 0 emits `player_died`.
- By hand: a full run in the editor.
