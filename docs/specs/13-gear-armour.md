# 13 — Gear: shoot-off armour, hats and accessories

**Goal:** characters wear armour, hats and accessories in the "angular clean" style (DECISIONS #22). Tougher enemies wear armour that is **shot off piece by piece**; civilians get variety from hats, bags and clothing hints.

## Model (`tools/blender/build_gear.py` → `assets/models/characters/gear.glb`)
- Fitted to `angular_clean.glb`: every object's origin sits on its pivot's joint (Pelvis (0, 0.98, 0), Chest (0, 1.32, 0), Head (0, 1.74, 0), ShoulderL/R (±0.26, 1.50, 0), HipL/R (±0.11, 0.94, 0), KneeL/R (±0.11, 0.49, 0); Blender Z-up facing +Y).
- Object names: `<Kind>_<Pivot>_<Piece>`. Kind is `Armor` (shoot-off plate), `Acc` (hat/accessory/clothing) or `Glow` (solid light, e.g. the helmet's visor strip; it belongs to the piece of the same name). A piece may have objects on several pivots (the messenger bag: bag on Pelvis, strap on Chest).
- Low poly, even facets, closed solids (so outlines and shatter work), flat shaded.
- **Armour:** `Helmet` (+ `Glow` visor), `ChestPlate`, `BackPlate`, `ShoulderPadL/R`, `ThighPlateL/R`, `KneePlateL/R`.
- **Accessories:** `Cap`, `Beanie`, `Fedora` (+ glowing hat band), `Hood`, `Headphones` (+ glowing cups), `Shades`, `Visor` (glow only), `Backpack`, `Bag`, `Scarf`, `Collar` (jacket collar + lapels), `Tie`, `Skirt`, `Bow`.

## Rendering (`shaders/neon_gear.gdshader`)
- Each piece on each pivot is **one mesh, one draw call**: faces, glowing edge prisms (every polygon edge, like the body) and the inverted-hull outline shell merged into one surface, told apart by vertex colour flags (R = line, G = shell, B = glow). The shell is drawn by discarding its front faces (cull disabled). Meshes are built once and cached (`Outfit`).
- **Armour:** dark metallic faces, edges and outline in a lighter tint of the character colour (`colour.lerp(white, 0.18)`), so it reads as a separate shell over the glowing body.
- **Accessories:** the body's look (dim fill + rim, glowing polygon edges, outline) in an accessory tint (per character; enemies use a lighter colour nudged round the hue wheel, civilians a contrasting pastel).
- Instance uniforms: `line_color`, `glow_color`, `fill` (0 = dark armour, 1 = body-style fill), `flash` (hit flash, shared with the body).

## Gear system (`scripts/enemies/outfit.gd`, `Outfit`)
- `Outfit.attach(pivots, piece, tint, fill) -> Array[Node3D]` adds a piece's meshes under its pivots (they follow the procedural animation).
- `Outfit.attach_armor(pivots, piece, tint, hp_scale) -> ArmorPiece` adds a shoot-off piece.
- `Outfit.random_civilian(rng, child) -> Array[String]` picks a non-clashing set by slot (hat, eyes, back, neck, legs).

## Shoot-off armour (`scripts/enemies/armor_piece.gd`, `ArmorPiece extends Hitbox`)
- An `Area3D` on layer 4 under the piece's pivot, so the pistol's ray treats it as a hitbox. Its box is the piece's bounds grown 2.5 cm and pushed outward to cover the body hitbox behind it (body capsule radius 0.3 m, head sphere 0.17 m); being nearer the shooter, the ray hits the armour first.
- **A shot that hits armour damages the armour only** (no overflow into the body, no head multiplier). `is_head` is false, so a helmet hit shows no headshot marker.
- HP (pistol does 25): Helmet 20 (one shot: protects the head once), ChestPlate 45 and BackPlate 45 (two shots), ShoulderPad 20, ThighPlate 20, KneePlate 15. Heavies scale armour HP ×1.6 (helmet 32, two shots; plates 72, three shots).
- **Hit:** the piece flashes, a metallic `armor_hit` ping, `GameEvents.armor_hit(false)`; the grunt flinches but keeps its telegraph.
- **Break:** the plate itself tumbles off (`ArmorDebris`: flies along the shot and up, spins, bounces on the floor, shrinks away over 1.7 s of world time) with a light burst of its facets (`Shatter`, capped at 28 true-size shards, tinted), a small spark burst, `armor_break` clank, `GameEvents.armor_hit(true)`, then the hit area frees itself; that body area is exposed. If the grunt dies, the remaining armour shatters with the body.
- HUD: a hit marker that landed on armour is drawn in steel blue (`armor_color`), larger on a break.

## Enemy tiers (`Grunt.variant`, passed through by `WaveSpawner`)
| Variant | Gear | Health | Speed |
|---|---|---|---|
| `grunt` | maybe a cap or beanie, sometimes shades/visor; no armour | ×1 (60) | ×1 |
| `armored` | Helmet + ChestPlate | ×1 | ×1 |
| `heavy` | full set (helmet, chest, back, shoulders, thighs, knees), armour HP ×1.6 | ×2 (120) | ×0.75 |
- `WaveSpawner.variant_weights: Dictionary[String, float]` (default `{grunt: 3, armored: 1}`) picks each spawn's tier; `heavy_from_wave` (default 1, 0-based) keeps heavies out of the first wave; at most `max_heavy_per_wave` (1) per wave.

## Civilians, target, daughter
- `StoryNPC.outfit` (explicit list) or a seeded random civilian outfit (`random_outfit`, default on) in a contrasting pastel.
- `MissionTarget`: a suit look (Collar + Tie).
- `Daughter`: a small Bow in her soft yellow.

## Edge cases
- Hits on a broken piece are impossible (it is freed); hits after death are ignored.
- Draw calls: measured with 10 grunts on screen, a heavy adds ~1 draw call over a capped grunt (the merged gear meshes batch), +8 objects each.
- Seated characters (target, NPCs) carry their gear on the pivots, so it follows the pose.
- Missing `gear.glb`: `Outfit` attaches nothing; characters still work.
- Shatter collects armour facets through the `shatter_mesh` metadata (faces only, no edge prisms or shell).

## Testing
- gdUnit4 (`tests/test_armor.gd`): a chest plate absorbs damage without hurting the body, then breaks and frees itself; a helmet stops the first headshot and the second one kills; tiers attach the right pieces and scale health; the spawner's weighted pick.
- Headless validation clean; GPU captures of the tier lineup, civilians, and a plate breaking.
