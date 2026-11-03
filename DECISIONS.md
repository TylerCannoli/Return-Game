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
23. **Surge feel revised (user, 2026-11-02):** time slows for everyone; the player moves at about their normal speed (0.9× real time, `Surge.player_speed_multiplier`) while the world runs at 0.1×, so they're still far faster than enemies. The **dash keeps full speed** in Surge (`dash_speed_multiplier` 1.0), which is what makes it so strong. Supersedes the 1.25× in #8.
24. **Story (user, 2026-11-02):** the villain is **Garett Silva** of the **Silva crime family**, the old boss's son, who had his father killed and wants Rhett back as his weapon; he takes Rhett's daughter **Rena** as leverage. Ending: Rhett gets Rena back and leaves after destroying the syndicate. Area order: Alley → Rail Yard → Market → Nightclub → Plaza → Hotel → Docks (finale). Area bosses use an ability before the player has it; the full story/boss/progression plan is still to be written up for approval.
25. **Arsenal (user, 2026-11-02):** full-auto rifle, close-range shotgun, a strong ranged melee, and grenades whose neon explosions cycle colour (red → magenta → green → blue → orange). In the prologue Rhett is at full power.
26. **Character faces and lines (user, 2026-11-02):** suited/detailed characters (`tools/blender/build_suit_character.py`, spec 20) use the **hybrid** line mode (bright feature edges at 50° plus a faint full wireframe). Faces by role: ordinary enemies and NPCs mix **clean** (nose and hairline only) and **shades** (sunglasses) at random; **sculpted** (brows, eyes, mouth) is kept for special characters (Garett, Rhett in close-ups, bosses). Rena gets a sculpted face with softer, rounder child features. Refines #22 for these characters.
27. **Floors without lines (user, 2026-11-02):** level floors move away from the glowing grid to line-free surfaces, starting with **wet asphalt** (`neon_paving` pattern 1: rough grain plus mirror puddles). Each area becomes a full level (long stall streets, pachinko parlours, back rooms in the market), so the ground's look comes from the lights and props around it. Applied to the district market first (`floor_plane(..., paving=1)`); other areas switch as their levels are rebuilt.
28. **Story details (user, 2026-11-02):** the old boss is **Corvus Silva**. On his deathbed he made a deal with Rhett: one last job, then Rhett is free. That job (the prologue hit) was ordered by **Garett**, but Rhett didn't help him take power. **Garett is in the armoured truck** that hits them: he gets out, walks over to the dazed Rhett and tells him to play by the rules or he'll never see Rena again. **Lieutenants can be killed or spared**; sparing all of them earns a special prize. **Double jump** is in the moveset now (`Player.air_jumps`), and progression may gate it later.

## 2026-11-03 — Prologue opening, music exception, single waves
29. **Prologue music (user, 2026-11-03):** the prologue uses the user-supplied track "Terminal Breach" (`assets/audio/music/terminal_breach.ogg`, 150 BPM, near-silent break from 58.4 s, beat drop at **60.90 s**). This is an explicit exception to "all audio is generated in code" (spec 18); everything else stays generated. Its style (150 BPM half-time, chromatic sub grind, heavy sidechain, dark top) is the reference for future combat music.
30. **Prologue opening (user, 2026-11-03):** Rhett starts inside the lobby, talks to the clerk ("I have an appointment"), is asked his name, answers, the clerk says "Dear god..." and hits the alarm. A short cutscene of enemies filing in is timed so combat starts exactly on the beat drop. The exterior is no longer a playable courtyard, so it becomes a proper city backdrop.
31. **No enemy waves (user, 2026-11-03):** every combat area has one group of enemies, who come out of doors ahead of the player (as in the Alley), not repeated spawn waves.
32. **Rhett's look (user, 2026-11-03):** a long duster with a tall collar, and a fedora. Gear pieces `Duster` (coat body, sleeves, tails on the thighs so they swing with the legs) and `TallCollar` (tools/blender/build_gear.py) plus the existing `Fedora`. Colours match the first-person viewmodel: body in the hand cyan, coat and hat in the sleeve violet. Preview: `scenes/dev/rhett_preview.tscn`.
33. **Chase performance floor (user, 2026-11-03):** the chase may run below the 200 fps bar as long as it stays above **75 fps** at 1080p. It uses that headroom for reflections everywhere and long detail ranges (no pop-in). Every other scene keeps ≥200 fps. The prologue's opening lobby fight stays deliberately hard.
34. **Route after the market (user, 2026-11-03):** Night Market → **Plaza** (Rhett recognises a guard, screams "Where's my daughter?") → **Zenith Hotel**, climbing to **Garett's penthouse**, empty except Rena's bow on the couch → **sky bridge** to the other tower → **PRISM nightclub** on its top floors and roof → Rhett **jumps off the club roof into a helicopter**. Three scenes (spec 23): Plaza; Hotel + penthouse; Sky bridge + club + roof. Supersedes the middle of #24's order; the Rail Yard and the Docks are not placed yet.
