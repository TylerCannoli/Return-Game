# Decisions

Locked decisions. Changing one requires an explicit, dated entry below.

## 2026-11-02 — initial lock
1. **First-person** perspective.
2. **Surge is a meter ability**, not an always-on rule: hold to slow time to ~0.1x while the player moves near full speed; it drains over ~4 s, and kills refill it.
3. **One district, ~150×150 m**, open layout hosting the story missions.
4. **Keyboard/mouse first**; controller support in Week 5.
5. **Neon blueprint art style** per `docs/reference/` (`art-target.png` primary; `art-target-market.png` and `art-target-interior.png` secondary): black void, glowing edge lines on dark geometry, reflective grid floor, fog, bloom. Each area of the district has its own colour palette (magenta/violet/cyan is one of several; any neon hue is allowed).
6. **Engine:** Godot 4.7.2 (min 4.5), GDScript, Forward+, Jolt physics.
