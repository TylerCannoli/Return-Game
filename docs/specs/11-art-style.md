# 11 — Art style + Blender pipeline (style test)

**Goal:** lock the visual style before the full art pass. Known bugs and bare-bones areas (plain walls, a square district rather than a route) wait until then (DECISIONS #21).

## Pipeline
- **Blender 5.2.3, headless and scripted:** `blender -b --factory-startup --python tools/blender/<model>.py -- <out>.glb` (the wrapper is at `~/.local/bin/blender`).
- **Model conventions:** forward is +Y in Blender (−Z in Godot), up is +Z, units are metres. Flat-shaded low poly, with bevels and boolean cuts so the edge builder has real detail to trace. Named objects (`Gun`, `Hand`, `Sleeve`) and empties for attachment points (`Muzzle`, `Eject`). Exported with no materials: Godot applies the neon look.
- **In Godot:** each mesh becomes `NeonParts` (dark faces plus glowing lines). The line mode comes from the style.

## The three candidate styles (pistol + hands)
| Style | Lines | Read |
|---|---|---|
| **A · Blueprint** | Feature edges only (angle > 30°) | Clean, graphic; closest to the art target |
| **B · Wireframe** | Every triangle edge | Busy and "waveform"; shows the topology |
| **C · Hybrid** | Bright feature edges + a faint full wireframe (30 %) | Detailed without the noise |

Screenshots: `docs/screenshots/2026-11-02-style-*.png`. The pistol's `view_style` export switches between them (BOXES = the old placeholder).

## After the user picks
- Apply the chosen line mode to every model (NeonBox walls get the same treatment: style B/C means a subdivided-face option).
- Refine the hand (a proper finger rig for reload and inspect animations), then characters → vehicles → props.
