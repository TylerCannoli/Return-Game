# 07 — Placeholder audio (W2) — SUPERSEDED by 18-sound-design.md

**Goal:** combat shouldn't be silent. Procedurally synthesised placeholder SFX until the real audio pass (W4). They are cheap to regenerate and easy to replace one by one.

## Generation
`tools/gen_sfx.py` (pure Python, seeded, deterministic) writes 22.05 kHz mono 16-bit WAVs to `assets/audio/sfx/`:
`pistol`, `reload`, `dry_fire`, `hit`, `kill`, `enemy_shot`, `telegraph`, `hurt`, `surge_in`, `surge_out`, `spawn`, `clear`.
Replace any file with a real sound of the same name. No code changes needed.

## Playback: `Sfx` autoload (`scripts/autoload/sfx.gd`)
- `Sfx.play(name, volume_db, pitch_variation)`: non-positional, on the **Player** bus (your gun, UI, Surge cues).
- `Sfx.play_at(name, position, volume_db, pitch_variation)`: positional `AudioStreamPlayer3D` on the **World** bus (enemy shots, shatters, spawns).
- Two buses are created at runtime: `World` and `Player`, both sending to Master.

## Surge and audio
- **World** sounds started during Surge play at `pitch = lerp(1, 0.55, blend)`. The World bus also gets a low-pass whose cutoff eases 20 kHz → 900 Hz with `Surge.blend`. The world sounds slow and muffled.
- **Player** sounds stay crisp: your shots punch through the slow-down.
- This replaces the earlier `AudioServer.playback_speed_scale` stand-in from spec 03, which slowed every sound, including the Surge cue itself.
