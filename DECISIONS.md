# Decisions

Locked decisions. Changing one requires an explicit, dated entry below.

## 2026-11-02 — initial lock
1. **First-person** perspective.
2. **Surge is a meter ability**, not an always-on rule: hold to slow time to ~0.1x; it drains over ~4 s, and kills refill it.
3. **One district, ~150×150 m**, open layout hosting the story missions.
4. **Keyboard/mouse first**; controller support in Week 5.
5. **Neon blueprint art style** per `docs/reference/` (`art-target.png` primary; `art-target-market.png` and `art-target-interior.png` secondary): black void, glowing edge lines on dark geometry, reflective grid floor, fog, bloom. Each area of the district has its own colour palette (magenta/violet/cyan is one of several; any neon hue is allowed).
6. **Engine:** Godot 4.7.2 (min 4.5), GDScript, Forward+, Jolt physics.

## 2026-11-02 — Week 1 scoping
7. **Week 1 = one room + movement only.** Surge moves to W2. Start small; get a working build.
8. **Surge is pure time dilation.** No Dead Eye-style target marking. While active, the player moves at **1.25× normal speed** (real time) while the world runs at ~0.1x.
9. **Edge lines are generated geometry** (`EdgeLineBuilder` feature-edge prisms), not a screen-space post-process, so they bloom and reflect.
10. **Moveset:** walk, sprint, jump, crouch, **dash (F)**. The dash was added 2026-11-02 at the user's request; no slide.
11. **Asset pipeline:** architecture and blockout are built in Godot (`NeonBox`); characters, the gun and props are made in Blender (scripted), exported as glTF; Mixamo for humanoid animation.

## 2026-11-02 — District approved
12. **District layout and areas** per `docs/district-plan.html` / `docs/specs/08-district.md`: Rail Yard, Zenith Hotel, Nightclub "PRISM" (north); Alley, Plaza, Night Market (middle); Docks & Canal (south). Each has its own palette and a contrasting enemy colour.
13. **Story flow default:** start in the Alley → finale in the Plaza → escape by the Docks.

## 2026-11-02 — Story opening
14. **Player:** a highly trained assassin with powerful cyberware (Surge is cyberware).
15. **Prologue mission "The Last Job":** fight through a multi-room government complex and kill the target behind his desk; his last mission. Then cut to him and his family, where an event kickstarts the game. The prologue is the first playable mission (spec 09).
16. **Inciting incident (from the user):** after the last job, he and his daughter enjoy a day at the park, then drive off having a good time. A huge vehicle hits them and the car rolls; he takes several blows to the head and blacks out. When he wakes, his daughter is gone. Visual and gameplay plan for review: `docs/family-scene-plan.html`.
17. **Names and title:** the player is **Rhett**. Game title **"RHETT TURN HER"**.
18. **Antagonists:** his former employers, the people who let him leave; they take his daughter. The organisation's name and logo are TBD and must be original.
19. **Timing:** six months after the last job; he's a little rusty. The drive home becomes a chase (tail → speed-up → motorcycles over ramps → helicopter → armoured truck crash), with scripted Surge slow-motion beats. Simple first; polish with Blender later.
20. **Surge is on the right mouse button** (was Q), 2026-11-02.
21. **Next up is a style pass with Blender** (pistol + hands first). Known bugs and bare-bones areas (plain walls, a square district rather than a route) are logged and fixed once the style is locked.
22. **Character style (user, 2026-11-02): "angular clean".** Low-poly, even, symmetrical facets (`assets/models/characters/angular_clean.glb`, from `tools/blender/build_angular_character.py --jitter 0`), every polygon edge glowing, dim inner fill, bright silhouette outline. Characters usually wear armour, hats or accessories. Tougher enemies have armour that is shot off piece by piece. The smooth and misshapen variants are kept as alternatives.
