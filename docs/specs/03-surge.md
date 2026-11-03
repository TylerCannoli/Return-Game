# 03 — Surge (time dilation)

**Goal:** the signature mechanic. Hold the right mouse button: the world slows to ~0.1x and the player moves at **~0.9× normal speed** in real time (revised 2026-11-02, DECISIONS #23). The dash keeps full speed. It runs on a meter that drains over ~4 s and refills on kills. Pure time dilation, no target marking (DECISIONS #8).

## Pieces
| Piece | Path | Role |
|---|---|---|
| `SurgeMeter` | `scripts/surge/surge_meter.gd` | Pure logic (`RefCounted`): meter value, activation rules, drain, refill, lockout. No engine calls, so it is unit-tested. |
| `Surge` autoload | `scripts/autoload/surge.gd` | Owns a `SurgeMeter`, reads input, eases `Engine.time_scale`, emits signals, exposes `blend` (0 = normal, 1 = full Surge) and `player_time_scale()`. Anything can call `Surge.add_kill()`. |
| Screen effect | `shaders/surge_screen.gdshader` on `scenes/ui/hud.tscn` | Vignette, chromatic fringe, slight desaturation and a cool tint, driven by `blend`. |
| HUD | `scenes/ui/hud.tscn` + `scripts/ui/hud.gd` | Crosshair dot and a neon meter bar (bottom centre). The bar flashes when the meter is locked out. |
| Slow-mo showcase | `scenes/world/bolt_emitter.tscn`, `bolt.tscn`, `spinner.gd` | Harmless glowing bolts fired down the alley and spinning blocks, so the slow-down is visible before enemies exist. |

## Input
- `surge`: **right mouse button** (hold). Changed from Q on 2026-11-02 at the user's request.
- `debug_surge_refill`: **K** (refills the meter; stands in for kills until W2 combat).

## Rules (all timing in **real** seconds)
- Meter range 0..1; starts full.
- **Activate:** hold `surge` while the meter is ≥ `min_to_activate` (0.15) and not locked out.
- **While active:** drains at `1 / drain_duration` per real second (`drain_duration` = 4.0).
- **Deactivate:** release the key, or the meter hits 0.
- **Empty:** hitting 0 starts a lockout. It ends once the key has been released **and** `empty_cooldown` (0.5 s) has passed. This stops held-key flicker.
- **Refill:** `add_kill()` adds `refill_per_kill` (0.25), clamped to 1. It works while active, so chaining kills extends Surge.
- `passive_regen_per_sec` defaults to 0 (kills only, per the brief). It exists for tuning.

## Time scaling
- `Engine.time_scale` eases toward `world_time_scale` (0.1) with a time constant of `ease_in` (0.08 s), and back to 1.0 with `ease_out` (0.2 s). It uses real delta measured with `Time.get_ticks_usec()`, because the frame `delta` is itself scaled.
- `blend = (1 − time_scale) / (1 − world_time_scale)`, clamped to 0..1, so effects follow the actual time scale.
- Audio: superseded by spec 07. World sounds pitch down and get muffled with `blend`; player sounds stay crisp.

## How the player escapes the slow-down
Physics still ticks 60 times per real second, but each tick's `delta` is scaled by `Engine.time_scale` (k).
- The player runs its own clock: `player_dt = delta × f`, where `f = Surge.player_time_scale() = m / k` and `m = lerp(1, player_speed_multiplier, blend)` (1.25 at full Surge).
- All player logic (acceleration, gravity, jump, coyote/buffer timers) uses `player_dt` and a "player-time" velocity `v_p`.
- Before `move_and_slide()`: `velocity = v_p × f`, so the engine's scaled step moves the player `v_p × m × real_dt`.
- After the move, the slid velocity is converted back: `v_p = velocity / f`.
- Result: in real time the player runs, jumps and falls exactly like normal, ×1.25, while the world crawls.
- Mouse look is event-based and unaffected. FOV easing and the HUD use real time.

## Signals
`surge_started`, `surge_ended`, `meter_emptied`, `meter_changed(value: float)`.

## Edge cases
- Pausing or the window losing focus: real delta is capped at 0.1 s so a hitch can't drain the meter in one frame.
- Scene reload: the autoload resets `Engine.time_scale` to 1 in `_exit_tree` and on `reset()`.
- Holding Q with an empty meter does nothing until released.

## Testing
- **gdUnit4** `tests/test_surge_meter.gd`: activation threshold, 4 s full drain, empty → lockout → release + cooldown, kill refill and clamp, refill while active, passive regen.
- Headless validation is clean.
- Feel is checked by hand: bolts visibly crawl, the player moves 1.25× faster, and jump arcs look normal-speed to the player.
