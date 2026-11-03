"""Generates scenes/levels/plaza_level.tscn: the Plaza in front of the Zenith (spec 23, notes in 23a).

Run from the project root:  PYTHONDONTWRITEBYTECODE=1 python3 tools/gen_plaza.py
Re-running overwrites the scene, so edit this file, not the .tscn.

Route (forward is -Z):
  MI  the end of the Neon Mile  x -7..7,    z 26..0      arrive from the market (spawn z 12)
  GA  the Plaza gate (arch)     x -7..7,    z 0..-8      through the south frontage
  FC  the forecourt             x -56..56,  z -8..-22    civilians; the Silva checkpoint line at z -22
  SQ  the square                x -56..56,  z -22..-84   fountain ring (0,-44), sign tower (0,-66), statues,
                                                         planters, lamp rows, kiosks; side facades W/E
  DO  the drop-off              z -84..-96               limos, the Silva convoy, the armoured truck
  TE  the terrace + entrance    z -96..-108              the hotel canopy + steps (x -44..-24), PRISM's door
  ZE  the Zenith (backdrop)     z -108..-142             Tower A (hotel, W) and Tower B (PRISM, E), the podium,
                                                         the lit sky bridge at y ~118 (non-walkable)
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import neon_gen  # noqa: E402

neon_gen.init(2323)
from neon_gen import *  # noqa: E402,F401,F403
import neon_props  # noqa: E402
from neon_props import prop  # noqa: E402

DIRECTOR = S.ext_res("Script", "res://scripts/missions/mission_director.gd")
STEP = S.ext_res("Script", "res://scripts/missions/mission_step.gd")
SQUAD = S.ext_res("Script", "res://scripts/world/squad.gd")
GRUNT = S.ext_res("PackedScene", "res://scenes/enemies/grunt.tscn")
GUARD = S.ext_res("Script", "res://scripts/plaza/plaza_guard.gd")
FIRE = S.ext_res("Script", "res://scripts/world/fire_fx.gd")
FLICKER = S.ext_res("Script", "res://scripts/world/flicker.gd")
VEHICLE = S.ext_res("Script", "res://scripts/props/vehicle_prop.gd")
SPAWN_DOOR = S.ext_res("Script", "res://scripts/world/spawn_door.gd")
CROWD = S.ext_res("Script", "res://scripts/world/crowd.gd")
PERSON = S.ext_res("Script", "res://scripts/world/crowd_person.gd")
COMMOTION = S.ext_res("Script", "res://scripts/market/commotion.gd")
FLAG = S.ext_res("Script", "res://scripts/market/flag_condition.gd")
ALLDONE = S.ext_res("Script", "res://scripts/market/all_done.gd")
DROPS = S.ext_res("Script", "res://scripts/market/cred_drops.gd")

# --- Palettes (spec 23: the Plaza) ------------------------------------------------------
GOLD, CREAM, CYAN = hexc("ffd36b"), hexc("fff4d6"), hexc("2ee6ff")
RED = hexc("ff2e3d")              # Silva men on the Plaza
BYSTANDER = hexc("e8dcc0")        # hotel staff / private security: bone white
WARM = hexc("ffc27a")
STONE = hexc("b8a888")            # warm stone lines for the square's furniture
FACADE = hexc("8a7ab0")           # the facades round the square (as the market's glimpse)
FACADE2 = hexc("7a6a9a")
HOTEL_V, HOTEL_B, HOTEL_P = hexc("8c4dff"), hexc("3d7bff"), hexc("e8e4ff")   # Tower A (the hotel palette)
PRISM_P, PRISM_K, PRISM_G = hexc("b026ff"), hexc("ff2e9a"), hexc("4dff6a")  # Tower B (the club palette)
TOWER = hexc("c8b8ff")
IVORY = hexc("f0d6c8")            # Garett's colour: the ivory-red of the chase truck
VIOLET, HOTPINK = hexc("b026ff"), hexc("ff2e9a")
WALL_MILE = hexc("5a3a8c")
WHITE = hexc("e6ecff")
AMBERW = hexc("ffb347")

FACE_N, FACE_S, FACE_W, FACE_E = 0, 180, 90, -90  # prop yaw: front faces -Z / +Z / -X / +X
R = neon_gen.rng
PR = random.Random(2324)  # people (kept apart so layout tweaks don't reshuffle the crowd)

S.node("Plaza", "Node3D", parent=None, groups=["navigation_source"])
for g in ("Floors", "Ground", "Buildings", "Dressing", "Signs", "Lights", "People", "Waypoints",
          "Checkpoints", "Encounters", "Zones", "Mission", "Story"):
    group(g)
# The skyline is drawn far away and huge: its own group, kept out of the main batcher's
# short ranges (the towers must read from everywhere on the square).
S.node("Skyline", "Node3D", parent=".", groups=["dynamic"])


# --- Helpers (from gen_market.py) -----------------------------------------------------------
def bldg(x0, x1, z0, z1, h, faces, col=FACADE, style="shop", accent=GOLD, lit=0.4, parent="Buildings"):
    kit(parent, "Bldg", ((x0 + x1) / 2, 0, (z0 + z1) / 2), (x1 - x0, h, z1 - z0), col, style,
        faces=faces, accent=accent, lit=lit)


def row(x0, x1, z0, z1, along, faces, heights=(10, 16), seg=(6, 10), first=0, last=0, **kw):
    a0, a1 = (x0, x1) if along == "x" else (z0, z1)
    p = a0
    pieces = []
    while p < a1 - 0.5:
        ln = min(R.uniform(*seg), a1 - p)
        if a1 - (p + ln) < 3:
            ln = a1 - p
        pieces.append((p, p + ln))
        p += ln
    for i, (a, b) in enumerate(pieces):
        f = faces | (first if i == 0 else 0) | (last if i == len(pieces) - 1 else 0)
        h = R.uniform(*heights)
        if along == "x":
            bldg(a + 0.1, b - 0.1, z0, z1, h, f, **kw)
        else:
            bldg(x0, x1, a + 0.1, b - 0.1, h, f, **kw)


def omni(parent, pos, color, energy=1.0, rng_=8.0, atten=1.2):
    return S.node("Light", "OmniLight3D", parent=parent, props={
        "transform": xf(pos), "light_color": f"Color({fmt(color)}, 1)", "light_energy": energy,
        "omni_range": rng_, "omni_attenuation": atten, "shadow_enabled": "false", "light_volumetric_fog_energy": 0.0})


def spot(parent, pos, rot, color, energy=1.5, rng_=12.0, angle=35.0):
    return S.node("Spot", "SpotLight3D", parent=parent, props={
        "transform": xf(pos, rot), "light_color": f"Color({fmt(color)}, 1)", "light_energy": energy,
        "spot_range": rng_, "spot_angle": angle, "shadow_enabled": "false"})


def flicker(parent, name, pattern="buzz"):
    return S.node(name, "Node3D", parent=parent, props={"script": f'ExtResource("{FLICKER}")',
                                                        "pattern": f'"{pattern}"'})


def steam(parent, pos, radius=0.3):
    S.node("Steam", "Node3D", parent=parent, props={"transform": xf(pos), "script": f'ExtResource("{FIRE}")',
                                                    "kind": '"steam"', "radius": radius})


def vehicle(parent, model, pos, yaw, color, col_size=None):
    S.node(model.capitalize().replace("_", ""), "Node3D", parent=parent, props={
        "transform": xf(pos, (0, yaw, 0)), "script": f'ExtResource("{VEHICLE}")',
        "model": f'"{model}"', "line_color": f"Color({fmt(color)}, 1)"})
    if col_size:
        collider("VehicleCol", parent, (pos[0], col_size[1] / 2, pos[2]), col_size, rot=(0, yaw, 0))


def marker(parent, name, pos, yaw=0.0):
    return S.node(name, "Marker3D", parent=parent, props={"transform": xf(pos, (0, yaw, 0))})


def cable(parent, a, b, sag=0.6, color=(0.3, 0.3, 0.4), segs=6):
    pts = []
    for i in range(segs + 1):
        t = i / segs
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t),
                    a[2] + (b[2] - a[2]) * t))
    for p, q in zip(pts, pts[1:]):
        mid = tuple((p[i] + q[i]) / 2 for i in range(3))
        dx, dy, dz = q[0] - p[0], q[1] - p[1], q[2] - p[2]
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        yaw = math.degrees(math.atan2(-dx, -dz))
        pitch = math.degrees(math.atan2(dy, math.hypot(dx, dz)))
        box(parent, "Cable", (mid[0], mid[1] - 0.015, mid[2]), (0.03, 0.03, ln), color,
            rot=(pitch, yaw, 0), collide=False, thickness=0.004)


def sign(parent, text, pos, yaw, color, size=1.0, energy=1.5, outline=True):
    """Glowing text (Label3D, unshaded) like a neon tube sign; faces +Z rotated by yaw."""
    c = tuple(v * energy for v in color)
    props = {"transform": xf(pos, (0, yaw, 0)), "text": f'"{text}"', "font_size": 96,
             "pixel_size": round(0.006 * size, 5), "modulate": f"Color({fmt(c)}, 1)", "shaded": "false",
             "double_sided": "false", "outline_size": 18 if outline else 0,
             "outline_modulate": f"Color({fmt(tuple(v * 0.35 for v in color))}, 1)",
             "texture_filter": 4, "render_priority": 1, "alpha_cut": 1}
    # alpha_cut 1 (discard): opaque pass, no blending; the plaza has ~70 labels, some 5 m tall, and blended
    # labels cost ~1.5 ms of overdraw here.
    return S.node("Sign", "Label3D", parent=parent, props=props)


def sign_board(parent, text, pos, yaw, color, w, h, frame=None, size=1.0, light=True, energy=1.5):
    """A framed sign board on a wall: dark panel, glowing border, glowing text; pos = centre."""
    rad = math.radians(yaw)
    fx, fz = math.sin(rad), math.cos(rad)
    rx, rz = math.cos(rad), -math.sin(rad)
    frame = frame or color
    box(parent, "Board", (pos[0], pos[1] - h / 2, pos[2]), (w, h, 0.12), tuple(v * 0.5 for v in frame),
        rot=(0, yaw, 0), collide=False, panel=0.0)
    for s in (-1, 1):
        box(parent, "BoardEdge", (pos[0] + rx * s * w / 2 + fx * 0.07, pos[1] - h / 2, pos[2] + rz * s * w / 2 + fz * 0.07),
            (0.05, h, 0.04), frame, rot=(0, yaw, 0), glow=True, collide=False)
        box(parent, "BoardEdge", (pos[0] + fx * 0.07, pos[1] + (h / 2 - 0.05 if s > 0 else -h / 2), pos[2] + fz * 0.07),
            (w, 0.05, 0.04), frame, rot=(0, yaw, 0), glow=True, collide=False)
    sign("Signs", text, (pos[0] + fx * 0.1, pos[1], pos[2] + fz * 0.1), yaw, color, size, energy)
    if light:
        omni("Lights", (pos[0] + fx * 1.2, pos[1], pos[2] + fz * 1.2), color, 0.8, 6)


def screen(parent, text, sub, pos, yaw, w, h, color, accent, size=1.0, light=True):
    """A giant advertising screen: a dark bezel, a dim glowing panel with scan bands, headline + sub line."""
    rad = math.radians(yaw)
    fx, fz = math.sin(rad), math.cos(rad)
    box(parent, "ScreenBezel", (pos[0], pos[1] - h / 2 - 0.2, pos[2]), (w + 0.4, h + 0.4, 0.25), tuple(v * 0.4 for v in color),
        rot=(0, yaw, 0), collide=False, panel=0.0)
    box(parent, "ScreenPanel", (pos[0] + fx * 0.14, pos[1] - h / 2, pos[2] + fz * 0.14), (w, h, 0.02),
        tuple(v * 0.18 for v in color), rot=(0, yaw, 0), glow=True, collide=False)
    for k in range(3):  # scan bands
        y = pos[1] - h * (0.2 + 0.3 * k)
        box(parent, "ScreenBand", (pos[0] + fx * 0.16, y, pos[2] + fz * 0.16), (w, 0.06, 0.01),
            tuple(v * 0.45 for v in accent), rot=(0, yaw, 0), glow=True, collide=False)
    sign("Signs", text, (pos[0] + fx * 0.2, pos[1] - h * 0.38, pos[2] + fz * 0.2), yaw, color, size * 1.0, 1.8)
    if sub:
        sign("Signs", sub, (pos[0] + fx * 0.2, pos[1] - h * 0.72, pos[2] + fz * 0.2), yaw, accent, size * 0.45, 1.5)
    if light:
        omni("Lights", (pos[0] + fx * 3.0, pos[1] - h / 2, pos[2] + fz * 3.0), color, 0.9, 10)


def lines(*ls):
    return "Array[String]([" + ", ".join(f'"{l}"' for l in ls) + "])"


def squad(name, alert_lines, speaker="SILVA", parent="Encounters", trigger=None):
    props = {"script": f'ExtResource("{SQUAD}")', "on_alert_lines": lines(*alert_lines),
             "chatter_speaker": f'"{speaker}"'}
    path = f"{parent}/" + S.node(name, "Node3D", parent=parent, props=props)
    if trigger:
        pos, size = trigger
        trig = S.node("Trigger", "Area3D", parent=path, props={"transform": xf(pos)})
        shape = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt(size)})"})
        S.node("Shape", "CollisionShape3D", parent=f"{path}/{trig}", props={"shape": f'SubResource("{shape}")'})
    return path


def guard(parent, name, pos, yaw, color=RED, kind="gun", variant="grunt", pose="guard", accessories=None,
          patrol=None, bystander=False, script=True):
    """A Silva man on the Plaza: a PlazaGuard (neutral until it kicks off; can raise its gun and hold)."""
    props = {"transform": xf(pos, (0, yaw, 0)), "faction_color": f"Color({fmt(color)}, 1)",
             "variant": f'"{variant}"', "weapon_kind": f'"{kind}"', "idle_pose": f'"{pose}"', "neutral": "true"}
    if script:
        props["script"] = f'ExtResource("{GUARD}")'
    if bystander:
        props["bystander"] = "true"
    if patrol:
        props["patrol"] = "PackedVector3Array(" + ", ".join(fmt((x, 0, z)) for x, z in patrol) + ")"
    if accessories is not None:
        props["accessories"] = "Array[String]([" + ", ".join(f'"{a}"' for a in accessories) + "])"
    return S.node(name, parent=parent, instance=GRUNT, props=props)


def spawn_door(enc, name, pos, yaw, width=1.6, walk_out=2.4, frame=GOLD, leaf=hexc("6a6a8a")):
    path = f"{enc}/" + S.node(name, "Marker3D", parent=enc, props={
        "transform": xf(pos, (0, yaw, 0)), "script": f'ExtResource("{SPAWN_DOOR}")',
        "width": width, "walk_out": walk_out})
    h = 2.4
    box(path, "Dark", (0, 0, 0.32), (width, h, 0.2), (0.04, 0.03, 0.06), collide=False)
    box(path, "Leaf", (0, 0, 0.06), (width, h, 0.08), leaf, panel=0.35, collide=False, dynamic=True)
    for x in (-width / 2 - 0.06, width / 2 + 0.06):
        box(path, "Jamb", (x, 0, 0.0), (0.12, h + 0.12, 0.16), frame, collide=False)
    box(path, "Lintel", (0, h, 0.0), (width + 0.24, 0.12, 0.16), frame, collide=False)
    box(path, "Lamp", (0, h + 0.22, -0.05), (0.5, 0.08, 0.08), hexc("ff2633"), glow=True, collide=False, dynamic=True)


def door_encounter(area, count, color, doors, trigger=None, stagger=0.8, **kw):
    """One group of `count` enemies that file out of `doors` [(name, pos, yaw, walk_out)] ahead.
    trigger = (pos, size) of a Trigger volume; None = started by the Commotion (trigger far under the floor)."""
    extra = kw.pop("extra", {})
    extra.update({"stagger": stagger, "route_forward": "Vector3(0, 0, -1)", "min_ahead": 6.0,
                  "first_delay": 1.0})
    tpos, tsize = trigger if trigger else ((0, -50, 0), (1, 1, 1))
    encounter(area, [count], color, tpos, tsize, [], extra=extra, **kw)
    enc = f"Encounters/{area}Encounter"
    for name, pos, yaw, walk in doors:
        spawn_door(enc, name, pos, yaw, walk_out=walk)
    return enc


def stairs(parent, x0, x1, z_low, z_high, h, color, steps=None, surface="concrete"):
    """A visual flight of steps rising from z_low (y 0) to z_high (y h), with a walkable ramp."""
    run = abs(z_high - z_low)
    n = steps or max(4, int(h / 0.18))
    dz = (z_high - z_low) / n
    for i in range(n):
        z = z_low + dz * (i + 0.5)
        box(parent, "Step", ((x0 + x1) / 2, 0, z), (x1 - x0, h * (i + 1) / n, abs(dz)), color, collide=False,
            panel=0.0, surface=surface)
    ang = math.degrees(math.atan2(h, run))
    sgn = -1 if z_high > z_low else 1
    collider("StairRamp", parent, ((x0 + x1) / 2, h / 2 - 0.08, (z_low + z_high) / 2),
             (x1 - x0, 0.2, math.hypot(run, h)), rot=(sgn * ang, 0, 0), surface=surface)


def hsv(h, s, v):
    import colorsys
    return colorsys.hsv_to_rgb(h, s, v)


def color_civ():
    return hsv(PR.random(), PR.uniform(0.25, 0.55), 1.0)


# =======================================================================================
# GROUND + FLOORS
# =======================================================================================
collider("Ground", "Ground", (0, -0.5, -60), (150, 1, 190), surface="concrete")
floor_plane("MileEnd", -7, 7, 0, 26, VIOLET, HOTPINK, paving=1, surface="concrete")
floor_plane("GateFloor", -7, 7, -8, 0, GOLD, CREAM, paving=1, surface="concrete")
floor_plane("SquareFloor", -56, 56, -96, -8, GOLD, CREAM, paving=1, surface="concrete")
# The processional walk: a pale stone strip from the gate to the fountain (a sidewalk grid: it is a walkway).
sidewalk("Processional", -4, 4, -33, -8, CREAM, GOLD, energy=0.32, cell=2.0)
sidewalk("ProcessionalN", -4, 4, -84, -74, CREAM, GOLD, energy=0.32, cell=2.0)
# Pavements under the arcades along the facades.
sidewalk("WalkW", -56, -50, -84, -8, GOLD, CREAM, energy=0.35, cell=1.5)
sidewalk("WalkE", 50, 56, -84, -8, GOLD, CREAM, energy=0.35, cell=1.5)
sidewalk("WalkS_W", -56, -7, -10, -8, GOLD, CREAM, energy=0.35, cell=1.5)
sidewalk("WalkS_E", 7, 56, -10, -8, GOLD, CREAM, energy=0.35, cell=1.5)
# The terrace in front of the towers (kerb on the drop-off road).
sidewalk("Terrace", -56, 56, -108, -96, CREAM, HOTEL_P, kerb="s", kerb_color=GOLD, energy=0.4, cell=1.5)

# =======================================================================================
# MI + GA: the end of the Neon Mile and the Plaza gate
# =======================================================================================
row(-20, -7, 0, 26, "z", PX, heights=(12, 18), col=WALL_MILE, accent=HOTPINK, lit=0.35)
row(7, 20, 0, 26, "z", NX, heights=(12, 18), col=WALL_MILE, accent=VIOLET, lit=0.35)
collider("MileStop", "Ground", (0, 3.0, 26.5), (14.0, 6.0, 0.5))
box("Buildings", "MileBack", (0, 0, 27.0), (14.0, 14.0, 0.4), (0.04, 0.03, 0.06), collide=False)
for x, z, txt, col in ((-7.0, 18.0, "CLUB ECHO", CYAN), (7.0, 16.0, "NOODLES", hexc("ff7a3d")),
                       (-7.0, 8.0, "LUCKY", HOTPINK)):
    prop("Signs", "neon_sign_vertical", (x, 6.0, z), rot=(0, FACE_E if x < 0 else FACE_W, 0), color=col, glow=col,
         scale=1.4)
    if z > 10:
        omni("Lights", (x + (1.4 if x < 0 else -1.4), 3.8, z - 1.0), col, 0.9, 9)
for z in (21.0, 13.0, 5.0):
    cable("Dressing", (-7.0, 7.4 + R.uniform(-0.4, 0.4), z), (7.0, 7.4 + R.uniform(-0.4, 0.4), z - 1.5), 0.7,
          color=(0.3, 0.25, 0.4))
prop("Dressing", "string_lights", (0, 6.6, 9.0), color=HOTPINK, glow=VIOLET, scale=3.4)
prop("Dressing", "street_bin", (6.2, 0, 10.0), color=VIOLET)
prop("Dressing", "trash_bags", (-6.1, 0, 15.0), rot=(0, 30, 0), color=hexc("7a5a6a"))
vehicle("Dressing", "motorcycle", (5.6, 0, 19.0), 12, hsv(0.85, 0.6, 1.0))

# South frontage of the square (faces the square: -Z), the arch passage between, two dark alleys.
row(-56, -42, -8, 0, "x", NZ, heights=(16, 22), col=FACADE, accent=GOLD, lit=0.45)
row(-38, -7, -8, 0, "x", NZ, heights=(16, 24), col=FACADE, accent=GOLD, lit=0.45, last=PX)
row(7, 38, -8, 0, "x", NZ, heights=(16, 24), col=FACADE, accent=GOLD, lit=0.45, first=NX)
row(42, 56, -8, 0, "x", NZ, heights=(16, 22), col=FACADE, accent=GOLD, lit=0.45)
for x in (-40.0, 40.0):  # alley mouths (crowd exits): dark, a wall lamp, a closed end
    box("Buildings", "AlleyEnd", (x, 0, 2.0), (4.0, 10.0, 0.4), (0.06, 0.05, 0.08))
    prop("Dressing", "wall_lamp", (x + (1.95 if x < 0 else -1.95), 3.2, -3.0),
         rot=(0, FACE_W if x < 0 else FACE_E, 0), color=FACADE2, glow=WARM)
    omni("Lights", (x, 3.0, -4.0), WARM, 0.6, 6)
    prop("Dressing", "trash_bags", (x - 1.0, 0, -1.0), rot=(0, 40, 0), color=FACADE2)
# The arch (as glimpsed from the market): pillars, lintel, sign both ways, a lantern string.
for x in (-6.0, 6.0):
    box("Dressing", "PlazaPillar", (x, 0, -4.0), (1.2, 10.0, 1.2), GOLD, panel=0.5)
    box("Dressing", "PillarLight", (x, 0.1, -4.62), (0.8, 9.0, 0.04), GOLD, glow=True, collide=False)
box("Dressing", "PlazaLintel", (0, 9.0, -4.0), (13.2, 1.6, 1.2), GOLD, panel=0.3)
sign("Signs", "THE PLAZA", (0, 9.8, -3.35), 0, GOLD, size=1.8)
sign("Signs", "NIGHT MARKET", (0, 9.8, -4.65), 180, GOLD, size=1.2)
for k in range(9):
    prop("Dressing", "lantern", (-4.8 + k * 1.2, 8.6 - 0.5 * math.sin(math.pi * k / 8), -4.0),
         color=GOLD, glow=hexc("ff8a5a"), scale=0.7)
omni("Lights", (0, 7.0, -1.5), GOLD, 1.5, 13)
for x in (-6.0, 6.0):
    prop("Dressing", "lamp_post", (x, 0, 1.5), color=hexc("8a7a6a"), glow=GOLD)

# =======================================================================================
# The facades round the square (W and E), with a side street on each side (crowd exits)
# =======================================================================================
row(-68, -56, -70, -8, "z", PX, heights=(18, 28), col=FACADE, accent=GOLD, lit=0.5, last=PZ)
row(-68, -56, -96, -78, "z", PX, heights=(20, 30), col=FACADE2, accent=CREAM, lit=0.5, first=NZ)
row(56, 68, -70, -8, "z", NX, heights=(18, 28), col=FACADE, accent=GOLD, lit=0.5, last=PZ)
row(56, 68, -96, -78, "z", NX, heights=(20, 30), col=FACADE2, accent=CREAM, lit=0.5, first=NZ)
for x in (-62.0, 62.0):  # the side streets: a short dark run with a lamp, then a closed end
    floor_plane(f"SideSt{'W' if x < 0 else 'E'}", x - 6, x + 6, -78, -70, GOLD, CREAM, paving=1, surface="concrete")
    box("Buildings", "SideEnd", (x + (-6.2 if x < 0 else 6.2), 0, -74.0), (0.4, 12.0, 8.0), (0.06, 0.05, 0.08))
    prop("Dressing", "lamp_post", (x, 0, -71.0), color=hexc("8a7a6a"), glow=WARM)
    omni("Lights", (x, 4.2, -72.0), WARM, 1.0, 9)
# Arcade canopies along the facades (a strip of awning with downlights), the shop signs.
for x in (-55.6, 55.6):
    sgn = 1 if x < 0 else -1
    for z0, z1 in ((-10, -38), (-42, -68)):
        box("Dressing", "Arcade", (x + sgn * 2.4, 4.2, (z0 + z1) / 2), (4.8, 0.25, abs(z1 - z0)), FACADE2, panel=0.3,
            collide=False)
        box("Dressing", "ArcadeLip", (x + sgn * 4.82, 4.22, (z0 + z1) / 2), (0.05, 0.06, abs(z1 - z0)), GOLD, glow=True,
            collide=False)
        for z in range(int(z0) - 4, int(z1), -8):
            box("Dressing", "ArcadePost", (x + sgn * 4.7, 0, z), (0.18, 4.2, 0.18), FACADE2, collide=True)
SHOPS_W = [(-24.0, "BRASSERIE NOIR", WARM), (-52.0, "SILVA JEWELLERS", GOLD), (-60.0, "ATELIER", CREAM)]
SHOPS_E = [(-20.0, "GRAND CAFE", WARM), (-48.0, "ORBITAL WATCHES", CYAN), (-60.0, "SALON 9", hexc("ff9ad5"))]
for z, txt, col in SHOPS_W:
    sign_board("Signs", txt, (-55.9, 5.3, z), 90, col, len(txt) * 0.42 + 1.0, 0.9, frame=GOLD, size=0.8, light=False)
for z, txt, col in SHOPS_E:
    sign_board("Signs", txt, (55.9, 5.3, z), -90, col, len(txt) * 0.42 + 1.0, 0.9, frame=GOLD, size=0.8, light=False)
# Arcade light pools (warm, under the canopies).
for z in (-22.0, -52.0):
    omni("Lights", (-53.0, 3.6, z), WARM, 0.9, 10)
    omni("Lights", (53.0, 3.6, z), WARM, 0.9, 10)
# Giant screens high on the facades.
screen("Signs", "ZENITH", "LIVE ABOVE IT ALL", (-55.8, 17.0, -40.0), 90, 14.0, 7.0, HOTEL_P, HOTEL_V, size=3.4,
       light=False)
screen("Signs", "PRISM", "TONIGHT  -  THE ROOF IS OPEN", (55.8, 18.0, -36.0), -90, 13.0, 7.0, PRISM_K, PRISM_G, size=3.6,
       light=False)
screen("Signs", "SILVA HOLDINGS", "BUILDING TOMORROW", (0.0, 19.0, -8.2), 180, 16.0, 6.0, GOLD, CREAM, size=2.2,
       light=False)
screen("Signs", "CITY NEWS", "MOTORWAY PILE-UP: NO WITNESSES", (55.8, 15.0, -86.0), -90, 9.0, 4.5, CYAN, CREAM,
       size=1.8, light=False)
sign_board("Signs", "NEURO-SODA", (-55.9, 12.0, -62.0), 90, PRISM_G, 7.0, 1.6, frame=CYAN, size=1.6, light=False)
sign_board("Signs", "ORBITAL - TIME IS MONEY", (55.9, 11.0, -62.0), -90, CYAN, 9.0, 1.4, frame=GOLD, size=1.1,
           light=False)
loop_emitter("Dressing", "ScreenBuzz", (-54.0, 12.0, -40.0), "buzz_neon", volume_db=-20.0, unit_size=3.0)
loop_emitter("Dressing", "ScreenBuzz", (54.0, 12.0, -36.0), "buzz_neon", volume_db=-20.0, unit_size=3.0)

# =======================================================================================
# FC: the forecourt (civilians) and the Silva checkpoint line at z -22
# =======================================================================================
CPZ = -22.0
# The barrier line: hedge planters and jersey barriers right across the square, the checkpoint in the middle.
for x in [-53.0 + 3.4 * i for i in range(14)]:
    if x > -6.5:
        break
    if int((x + 53) / 3.4) % 4 == 3:
        prop("Dressing", "jersey_barrier", (x, 0, CPZ), color=STONE)
    else:
        prop("Dressing", "hedge_planter", (x, 0, CPZ), color=STONE, glow=GOLD)
for x in [53.0 - 3.4 * i for i in range(14)]:
    if x < 6.5:
        break
    if int((53 - x) / 3.4) % 4 == 3:
        prop("Dressing", "jersey_barrier", (x, 0, CPZ), color=STONE)
    else:
        prop("Dressing", "hedge_planter", (x, 0, CPZ), color=STONE, glow=GOLD)
# The checkpoint: a booth, a scanner arch, a boom across the processional, stanchions, cones, a floodlight.
prop("Dressing", "guard_booth", (-5.6, 0, CPZ - 0.8), rot=(0, FACE_S, 0), color=RED, glow=CREAM)
prop("Dressing", "security_scanner", (2.4, 0, CPZ), rot=(0, 0, 0), color=RED, glow=CYAN)
prop("Dressing", "boom_barrier", (-1.0, 0, CPZ + 0.6), color=RED, glow=RED)
for x in (4.4, 5.6):
    prop("Dressing", "traffic_cone", (x, 0, CPZ + 1.0), color=RED, glow=hexc("ff7a2a"))
prop("Dressing", "stanchion", (2.6, 0, CPZ + 3.0), rot=(0, 90, 0), color=GOLD)
prop("Dressing", "stanchion", (6.4, 0, CPZ + 3.0), rot=(0, 90, 0), color=GOLD)
box("Dressing", "CheckpointMat", (0, 0.02, CPZ + 1.6), (8.0, 0.03, 2.2), RED, collide=False, thickness=0.01)
sign_board("Signs", "CHECKPOINT  -  PRIVATE EVENT", (-5.6, 3.8, CPZ + 0.45), 0, RED, 4.6, 0.6, frame=GOLD,
           size=0.6, light=False)
spot("Lights", (-5.6, 3.2, CPZ + 0.2), (-60, 180, 0), CREAM, 0.9, 10, 50)
cp_beacon = flicker("Lights", "CheckpointBeacon", "buzz")
box(f"Lights/{cp_beacon}", "BeaconLamp", (-5.6, 2.98, CPZ - 0.8), (0.55, 0.12, 0.28), RED, glow=True, collide=False,
    dynamic=True)
omni(f"Lights/{cp_beacon}", (-5.6, 3.4, CPZ - 0.8), RED, 0.9, 8)
loop_emitter("Dressing", "BoothRadio", (-5.6, 1.4, CPZ - 0.8), "radio_loop", volume_db=-16.0, unit_size=2.0)
prop("Dressing", "jersey_barrier", (-8.6, 0, CPZ - 2.2), rot=(0, 90, 0), color=STONE)
prop("Dressing", "jersey_barrier", (8.4, 0, CPZ - 2.2), rot=(0, 90, 0), color=STONE)
# Invisible wall along the line until it kicks off (the story frees it): jumping it isn't the way in.
S.node("CheckpointWall", "StaticBody3D", parent="Story", props={"transform": xf((0, 2.5, CPZ - 0.3))})
_wshape = S.sub_res("BoxShape3D", {"size": "Vector3(112, 5, 0.6)"})
S.node("Shape", "CollisionShape3D", parent="Story/CheckpointWall", props={"shape": f'SubResource("{_wshape}")'})

# Forecourt furniture: benches, street clocks, planters, a news kiosk and a coffee kiosk, bins, bollards.
for x in (-14.0, 14.0):
    prop("Dressing", "street_clock", (x, 0, -13.0), color=STONE, glow=CREAM)
for x, z, yaw in ((-22.0, -12.0, FACE_S), (-30.0, -12.0, FACE_S), (22.0, -12.0, FACE_S), (30.0, -12.0, FACE_S),
                  (-18.0, -19.0, FACE_N), (18.0, -19.0, FACE_N)):
    prop("Dressing", "bench", (x, 0, z), rot=(0, yaw + 180, 0), color=STONE)
for x in (-26.0, 26.0, -36.0, 36.0):
    prop("Dressing", "planter", (x, 0, -12.2), color=STONE)
prop("Dressing", "news_kiosk", (-44.0, 0, -15.0), rot=(0, FACE_E + 180, 0), color=GOLD, glow=CYAN)
prop("Dressing", "news_kiosk", (44.0, 0, -15.0), rot=(0, FACE_W + 180, 0), color=WARM, glow=GOLD)
sign("Signs", "NEWS", (-44.0, 3.3, -15.0), -90, CYAN, size=0.8)
sign("Signs", "COFFEE", (44.0, 3.3, -15.0), 90, GOLD, size=0.8)
omni("Lights", (-41.5, 2.8, -15.0), CYAN, 0.7, 6)
omni("Lights", (41.5, 2.8, -15.0), WARM, 0.8, 7)
steam("Dressing", (44.0, 3.1, -15.0), 0.15)
for x in (-10.0, 10.0):
    prop("Dressing", "street_bin", (x, 0, -10.5), color=STONE)
prop("Dressing", "vending_machine", (-48.5, 0, -10.5), rot=(0, FACE_S, 0), color=GOLD, glow=CYAN)
prop("Dressing", "vending_machine", (48.5, 0, -10.5), rot=(0, FACE_S, 0), color=GOLD, glow=PRISM_K)
# Forecourt lamps (cream) and their key lights.
for x in (-20.0, 20.0, -40.0, 40.0):
    prop("Dressing", "lamp_post", (x, 0, -16.0), color=hexc("8a7a6a"), glow=CREAM)
for x in (-20.0, 20.0, -40.0, 40.0):
    omni("Lights", (x, 4.0, -16.0), CREAM, 1.2, 12)

# =======================================================================================
# SQ: the square (fountain ring, sign tower, statues, gardens, lamp rows)
# =======================================================================================
FX, FZ = 0.0, -44.0
FR = 10.0
for i in range(16):
    a = math.radians(i * 22.5 + 11.25)
    box("Dressing", "FountainRim", (FX + math.cos(a) * FR, 0, FZ + math.sin(a) * FR),
        (2.0 * FR * math.sin(math.radians(11.25)) + 0.05, 0.6, 0.6), STONE, rot=(0, -math.degrees(a) + 90, 0),
        surface="concrete")
    box("Dressing", "FountainLip", (FX + math.cos(a) * (FR - 0.32), 0.6, FZ + math.sin(a) * (FR - 0.32)),
        (2.0 * FR * math.sin(math.radians(11.25)) - 0.1, 0.03, 0.05), CYAN, rot=(0, -math.degrees(a) + 90, 0),
        glow=True, collide=False)
box("Dressing", "FountainWater", (FX, 0.25, FZ), (2 * FR - 0.8, 0.04, 2 * FR - 0.8), (0.03, 0.12, 0.16), collide=False,
    thickness=0.004)
prop("Dressing", "fountain_tiers", (FX, 0, FZ), color=STONE, glow=CYAN)
for i in range(8):  # jets round the ring arcing in (glow rods)
    a = math.radians(i * 45)
    x, z = FX + math.cos(a) * (FR - 1.2), FZ + math.sin(a) * (FR - 1.2)
    box("Dressing", "Jet", (x, 0.25, z), (0.08, 1.6, 0.08), CYAN, glow=True, collide=False,
        rot=(0, -math.degrees(a) + 90, 18))
omni("Lights", (FX, 2.0, FZ), CYAN, 2.0, 16)
omni("Lights", (FX, 5.5, FZ), CREAM, 0.8, 10)
loop_emitter("Dressing", "FountainWater", (FX, 1.0, FZ), "water_lap", volume_db=-6.0, unit_size=6.0)
# Benches round the fountain (facing it), bollard lights on the ring.
for i in range(8):
    a = math.radians(i * 45 + 22.5)
    x, z = FX + math.cos(a) * (FR + 3.0), FZ + math.sin(a) * (FR + 3.0)
    prop("Dressing", "bench", (x, 0, z), rot=(0, -math.degrees(a) - 90, 0), color=STONE)
for i in range(16):
    a = math.radians(i * 22.5)
    prop("Dressing", "bollard_light", (FX + math.cos(a) * (FR + 1.2), 0, FZ + math.sin(a) * (FR + 1.2)),
         color=STONE, glow=CREAM)

# The sign tower (district plan): a tall pylon with screens on its faces, its base a door (spawn).
TX, TZ = 0.0, -66.0
box("Dressing", "SignTowerBase", (TX, 0, TZ), (6.0, 4.0, 6.0), STONE, panel=0.4, surface="concrete")
box("Dressing", "SignTower", (TX, 4.0, TZ), (4.0, 30.0, 4.0), WHITE, panel=0.6, thickness=0.05)
box("Dressing", "SignTowerCap", (TX, 34.0, TZ), (5.0, 1.0, 5.0), GOLD, panel=0.3, thickness=0.05)
box("Dressing", "SignTowerSpire", (TX, 35.0, TZ), (0.3, 6.0, 0.3), GOLD, collide=False)
box("Dressing", "SignTowerBeacon", (TX, 41.0, TZ), (0.6, 0.6, 0.6), RED, glow=True, collide=False)
for yaw, txt, col, sub in ((180, "ZENITH", CREAM, "HOTEL  -  RESIDENCES"), (0, "PRISM", PRISM_K, "THE ROOF"),
                           (90, "SILVA", GOLD, "HOLDINGS"), (-90, "PLAZA", CYAN, "EST. 2031")):
    rad = math.radians(yaw)
    fx, fz = math.sin(rad), math.cos(rad)
    box("Dressing", "TowerScreen", (TX + fx * 2.03, 14.0, TZ + fz * 2.03), (3.4, 16.0, 0.03),
        tuple(v * 0.2 for v in col), rot=(0, yaw, 0), glow=True, collide=False)
    box("Dressing", "TowerScreenFrame", (TX + fx * 2.05, 30.1, TZ + fz * 2.05), (3.6, 0.1, 0.05), col,
        rot=(0, yaw, 0), glow=True, collide=False)
    box("Dressing", "TowerScreenFrame", (TX + fx * 2.05, 13.9, TZ + fz * 2.05), (3.6, 0.1, 0.05), col,
        rot=(0, yaw, 0), glow=True, collide=False)
    lbl = sign("Signs", txt, (TX + fx * 2.1, 24.0, TZ + fz * 2.1), yaw, col, size=1.6, energy=1.8)
    sign("Signs", sub, (TX + fx * 2.1, 20.5, TZ + fz * 2.1), yaw, col, size=0.55, energy=1.4)
    box("Dressing", "BaseBand", (TX + fx * 3.02, 3.2, TZ + fz * 3.02), (5.6, 0.12, 0.04), GOLD, rot=(0, yaw, 0),
        glow=True, collide=False)
for dx, dz in ((-4.5, 0), (4.5, 0), (0, 4.5), (0, -4.5)):
    prop("Dressing", "planter", (TX + dx, 0, TZ + dz), color=STONE)

# Founder statues flanking the axis (Corvus Silva), uplit.
for x in (-20.0, 20.0):
    prop("Dressing", "statue", (x, 0, -56.0), rot=(0, 180 + (12 if x < 0 else -12), 0), color=STONE, glow=GOLD)
    spot("Lights", (x + (1.8 if x < 0 else -1.8), 0.3, -54.0), (70, 180 + (40 if x < 0 else -40), 0), GOLD, 1.2, 8, 30)
    sign("Signs", "CORVUS SILVA", (x, 1.1, -54.95), (12 if x < 0 else -12), GOLD, size=0.35)
# Formal gardens: hedge planters in rows along x +-14 and +-32 with gaps, lamp rows along x +-24.
for x in (-14.0, 14.0, -34.0, 34.0):
    for z in (-28.0, -32.0, -56.0, -60.0, -76.0):
        if abs(x) == 14.0 and z in (-56.0, -60.0):
            continue  # room round the statues
        prop("Dressing", "hedge_planter", (x, 0, z), rot=(0, 90, 0), color=STONE, glow=GOLD)
for x in (-24.0, 24.0, -42.0, 42.0):
    for z in (-30.0, -50.0, -72.0):
        prop("Dressing", "lamp_post", (x, 0, z), color=hexc("8a7a6a"), glow=CREAM)
for x, z in ((-24.0, -30.0), (24.0, -30.0), (-24.0, -50.0), (24.0, -50.0), (-24.0, -72.0), (24.0, -72.0),
             (-42.0, -72.0), (42.0, -72.0)):
    omni("Lights", (x, 4.0, z), CREAM, 1.3, 13)
# Banner poles along the processional.
for z in (-26.0, -76.0):
    for x in (-6.0, 6.0):
        prop("Dressing", "banner_pole", (x, 0, z), rot=(0, 90, 0), color=GOLD, glow=RED)
# Benches and bins along the gardens; flower kiosk; an ice-cream cart abandoned by the fountain.
for x, z, yaw in ((-28.0, -40.0, FACE_E), (28.0, -40.0, FACE_W), (-28.0, -66.0, FACE_E), (28.0, -66.0, FACE_W)):
    prop("Dressing", "bench", (x, 0, z), rot=(0, yaw + 180, 0), color=STONE)
    prop("Dressing", "street_bin", (x, 0, z + 2.0), color=STONE)
prop("Dressing", "news_kiosk", (-46.0, 0, -52.0), rot=(0, FACE_E + 180, 0), color=hexc("ff9ad5"), glow=PRISM_G)
sign("Signs", "FLOWERS", (-46.0, 3.3, -52.0), -90, hexc("ff9ad5"), size=0.8)
omni("Lights", (-43.5, 2.8, -52.0), hexc("ff9ad5"), 0.7, 6)
for k in range(6):
    box("Dressing", "Flowers", (-44.4, 0.6 + 0.25 * (k % 2), -53.2 + k * 0.48), (0.4, 0.3, 0.4),
        hsv(PR.choice([0.92, 0.12, 0.6, 0.3]), 0.7, 1.0), glow=PR.random() < 0.5, collide=False)
prop("Dressing", "icecream_cart", (16.0, 0, -36.0), rot=(0, 140, 0), color=CREAM, glow=hexc("ff9ad5"))
prop("Dressing", "hydrant", (-49.0, 0, -30.0), color=RED)
prop("Dressing", "hydrant", (49.0, 0, -66.0), color=RED)
# Silva cordon inside the square: barriers turned into a holding pen and cover along the axis.
for x, z, yaw in ((-9.0, -34.0, 20), (9.5, -35.0, -15), (-10.0, -56.0, 90), (10.0, -57.0, 80),
                  (-30.0, -46.0, 0), (31.0, -47.0, 10), (-12.0, -79.0, 0), (13.0, -78.5, 0)):
    prop("Dressing", "jersey_barrier", (x, 0, z), rot=(0, yaw, 0), color=STONE)
for x, z in ((-3.0, -30.0), (3.5, -30.5), (-8.5, -70.0), (8.0, -71.0)):
    prop("Dressing", "crate_stack", (x, 0, z), rot=(0, R.uniform(0, 90), 0), color=RED)

# =======================================================================================
# DO: the drop-off (road, limos, the Silva convoy, Garett's truck) and TE: the terrace
# =======================================================================================
for x in range(-52, 53, 6):  # dashed centre line
    box("Floors", "LaneDash", (x, 0.008, -90.0), (3.0, 0.01, 0.12), GOLD, glow=True, collide=False, thickness=0.004)
for x in range(-54, 55, 3):  # bollard lights along the square's edge (gaps for walking)
    if abs(x) < 6 or abs(x - 33) < 3 or abs(x + 34) < 3:
        continue
    prop("Dressing", "bollard_light", (x, 0, -84.4), color=STONE, glow=CREAM)
prop("Dressing", "limo", (-40.0, 0, -88.5), rot=(0, 90, 0), color=CREAM, glow=GOLD)
prop("Dressing", "limo", (-26.0, 0, -91.5), rot=(0, 90, 0), color=hexc("d8d0ff"), glow=HOTEL_V)
vehicle("Dressing", "suv", (-6.0, 0, -88.0), 90, hexc("8a8a9a"), col_size=(2.1, 1.9, 5.3))
vehicle("Dressing", "suv", (2.0, 0, -88.5), 90, hexc("8a8a9a"), col_size=(2.1, 1.9, 5.3))
vehicle("Dressing", "armored_truck", (16.0, 0, -91.5), 92, IVORY, col_size=(3.0, 3.8, 11.2))
vehicle("Dressing", "suv", (34.0, 0, -88.0), -88, hexc("8a8a9a"), col_size=(2.1, 1.9, 5.3))
prop("Dressing", "limo", (46.0, 0, -92.0), rot=(0, -90, 0), color=hexc("ffd0e8"), glow=PRISM_K)
for x in (-1.0, 7.0):
    prop("Dressing", "traffic_cone", (x, 0, -85.5), color=RED, glow=hexc("ff7a2a"))
# Street lamps along the terrace's kerb.
for x in (-50.0, -14.0, 14.0, 50.0):
    prop("Dressing", "lamp_post", (x, 0, -97.0), color=hexc("8a7a6a"), glow=CREAM)
for x in (-50.0, 14.0, 50.0):
    omni("Lights", (x, 4.0, -95.0), CREAM, 1.2, 13)
omni("Lights", (-14.0, 4.0, -95.0), CREAM, 1.0, 11)
omni("Lights", (0.0, 3.0, -86.0), GOLD, 0.8, 11)

# The hotel entrance (Tower A): raised entrance platform, steps, the canopy, revolving door, doormen.
EX0, EX1 = -44.0, -24.0
ECX = (EX0 + EX1) / 2  # -34
PLAT_Y = 0.9
box("Dressing", "EntrancePlatform", (ECX, 0, -105.0), (EX1 - EX0 - 2.0, PLAT_Y, 6.0), STONE, panel=0.3,
    surface="concrete")
interior_floor("EntranceFloor", EX0 + 1.0, EX1 - 1.0, -108.0, -102.0, GOLD, HOTEL_P, kind="lobby", y=PLAT_Y + 0.006,
               energy=0.4, cell=1.5)
stairs("Dressing", EX0 + 3.0, EX1 - 3.0, -98.0, -102.0, PLAT_Y, STONE, steps=5)
box("Dressing", "StepLight", (ECX, 0.05, -97.95), (EX1 - EX0 - 6.0, 0.03, 0.04), GOLD, glow=True, collide=False)
for x in (EX0 + 1.4, EX1 - 1.4):
    box("Dressing", "Cheek", (x, 0, -100.0), (0.8, PLAT_Y + 0.25, 4.0), STONE, panel=0.3)
    prop("Dressing", "planter", (x, PLAT_Y + 0.25, -100.5), color=STONE)
# The canopy: a slab cantilevered over the steps on four posts, gold edge, downlights.
CAN_Y = 5.2
box("Dressing", "Canopy", (ECX, CAN_Y, -100.5), (EX1 - EX0 + 2.0, 0.45, 15.0), STONE, panel=0.25, collide=False)
for x in (EX0 - 0.6, EX1 + 0.6):
    box("Dressing", "CanopyEdge", (x, CAN_Y + 0.2, -100.5), (0.06, 0.08, 15.0), GOLD, glow=True, collide=False)
box("Dressing", "CanopyEdgeS", (ECX, CAN_Y + 0.2, -93.05), (EX1 - EX0 + 2.0, 0.08, 0.06), GOLD, glow=True, collide=False)
for x in (EX0 + 0.2, EX1 - 0.2):
    box("Dressing", "CanopyPost", (x, 0, -93.8), (0.4, CAN_Y, 0.4), GOLD, panel=0.4)
for x in range(int(EX0) + 3, int(EX1) - 1, 4):
    for z in (-96.0, -100.0, -104.0):
        box("Dressing", "Downlight", (x, CAN_Y - 0.03, z), (0.5, 0.04, 0.5), CREAM, glow=True, collide=False)
sign("Signs", "ZENITH", (ECX, CAN_Y + 0.75, -93.0), 0, CREAM, size=2.4)
sign("Signs", "H O T E L", (ECX, CAN_Y + 0.05, -92.98), 0, GOLD, size=0.8)
omni("Lights", (ECX - 5.0, CAN_Y - 1.0, -98.0), CREAM, 1.3, 11)
omni("Lights", (ECX + 5.0, CAN_Y - 1.0, -98.0), CREAM, 1.3, 11)
omni("Lights", (ECX, 3.2, -105.5), WARM, 1.1, 8)
# The doors: a revolving drum and glass side doors in a lit lobby frame.
prop("Dressing", "revolving_door", (ECX, PLAT_Y, -109.4), color=GOLD, glow=CREAM)
for x in (ECX - 5.0, ECX + 5.0):
    box("Dressing", "GlassDoor", (x, PLAT_Y, -108.15), (2.6, 3.0, 0.08), HOTEL_P, panel=0.0, collide=False)
    box("Dressing", "GlassDoorGlow", (x, PLAT_Y + 0.05, -108.25), (2.4, 2.9, 0.02), (0.25, 0.22, 0.4), glow=True,
        collide=False)
    box("Dressing", "DoorHandle", (x, PLAT_Y + 1.0, -108.0), (0.04, 1.0, 0.06), GOLD, glow=True, collide=False)
box("Dressing", "LobbyGlow", (ECX, PLAT_Y + 0.1, -108.3), (16.0, 3.9, 0.02), (0.22, 0.18, 0.32), glow=True,
    collide=False)
box("Dressing", "LobbyFrame", (ECX, PLAT_Y + 4.0, -108.2), (18.0, 0.25, 0.3), GOLD, panel=0.0, collide=False)
prop("Dressing", "valet_stand", (EX1 + 2.4, 0, -97.0), rot=(0, FACE_S, 0), color=GOLD, glow=CREAM)
for x in (ECX - 3.2, ECX + 3.2):
    prop("Dressing", "stanchion", (x - 0.8, PLAT_Y, -106.5), color=GOLD)
# Luggage trolley (boxes) by the side door.
box("Dressing", "Trolley", (ECX + 7.6, PLAT_Y, -106.2), (1.6, 0.12, 0.8), GOLD, collide=False)
for k in range(3):
    box("Dressing", "Case", (ECX + 7.2 + k * 0.42, PLAT_Y + 0.12, -106.2), (0.36, 0.6 - k * 0.12, 0.6),
        hsv(PR.random(), 0.3, 0.9), collide=False)
box("Dressing", "TrolleyArch", (ECX + 7.6, PLAT_Y + 0.12, -106.2), (1.6, 1.4, 0.05), GOLD, collide=False)

# PRISM's street door (Tower B): shutters down, a violet sign, a velvet rope, the club's colours.
PX0 = 34.0
box("Dressing", "PrismShutter", (PX0, 0, -108.1), (8.0, 3.6, 0.1), PRISM_P, panel=0.6, collide=False)
box("Dressing", "PrismFrame", (PX0, 3.6, -108.0), (8.6, 0.3, 0.3), PRISM_K, glow=True, collide=False)
sign("Signs", "PRISM", (PX0, 5.2, -107.8), 0, PRISM_P, size=3.0)
sign("Signs", "ROOF ACCESS  -  MEMBERS ONLY", (PX0, 4.1, -107.8), 0, PRISM_G, size=0.5)
for x in (PX0 - 4.0, PX0 + 1.0):
    prop("Dressing", "stanchion", (x, 0, -104.5), color=PRISM_K)
omni("Lights", (PX0, 3.5, -105.0), PRISM_P, 1.1, 9)
for x in (PX0 - 6.0, PX0 + 6.0):
    prop("Dressing", "banner_pole", (x, 0, -104.0), rot=(0, 90, 0), color=PRISM_P, glow=PRISM_K)
# Podium front between the towers: a glass atrium wall with the ZENITH crest.
box("Dressing", "AtriumGlow", (0, 0.2, -112.2), (30.0, 14.0, 0.02), (0.14, 0.12, 0.22), glow=True, collide=False)
for x in range(-14, 15, 4):
    box("Dressing", "Mullion", (x, 0, -112.0), (0.15, 16.0, 0.2), TOWER, collide=False)
for y in (4.0, 8.0, 12.0):
    box("Dressing", "Transom", (0, y, -112.0), (32.0, 0.15, 0.2), TOWER, collide=False)
sign("Signs", "Z", (0, 15.5, -111.8), 0, GOLD, size=5.0)
omni("Lights", (0, 6.0, -109.0), HOTEL_P, 1.0, 12)
prop("Dressing", "planter", (-10.0, 0, -110.0), color=STONE)
prop("Dressing", "planter", (10.0, 0, -110.0), color=STONE)

# =======================================================================================
# ZE: the Zenith (backdrop): two towers, the podium, the lit sky bridge, PRISM's crown
# =======================================================================================
TA = (-52.0, -16.0)  # Tower A (hotel) x span
TB = (16.0, 52.0)    # Tower B (PRISM)
TZ0, TZ1 = -108.0, -144.0
HA, HB = 128.0, 146.0
BRIDGE_Y = 116.0
SK = "Skyline"
# Base storeys as kit buildings (they read close up from the square), the shafts as big NeonBoxes.
kit("Buildings", "TowerABase", ((TA[0] + TA[1]) / 2, 0, (TZ0 + TZ1) / 2), (TA[1] - TA[0], 14.0, TZ0 - TZ1), TOWER,
    "tower", faces=PZ | PX | NX, accent=HOTEL_P, lit=0.5, clear=(-10.5, 10.5, 9.0))
kit("Buildings", "TowerBBase", ((TB[0] + TB[1]) / 2, 0, (TZ0 + TZ1) / 2), (TB[1] - TB[0], 14.0, TZ0 - TZ1), TOWER,
    "tower", faces=PZ | PX | NX, accent=PRISM_K, lit=0.45, clear=(-6.0, 6.0, 6.5))
box("Buildings", "Podium", (0, 0, -128.0), (32.0, 18.0, 32.0), TOWER, panel=0.3)
for (x0, x1), h, acc, acc2 in ((TA, HA, HOTEL_V, HOTEL_P), (TB, HB, PRISM_P, PRISM_K)):
    cx, w = (x0 + x1) / 2, x1 - x0
    d = TZ0 - TZ1
    box(SK, "Shaft", (cx, 14.0, (TZ0 + TZ1) / 2), (w - 1.0, h - 14.0, d - 1.0), TOWER, panel=0.35, thickness=0.09,
        collide=False)
    # Vertical light fins on the corners and down the face.
    for fx in (x0 + 0.3, x0 + w / 3, x1 - w / 3, x1 - 0.3):
        box(SK, "Fin", (fx, 14.0, TZ0 + 0.2), (0.35, h - 16.0, 0.35), acc2 if fx in (x0 + 0.3, x1 - 0.3) else acc,
            glow=True, collide=False)
    # Floor bands (every 12 m), lit window strips at random on the south face.
    for y in range(26, int(h) - 4, 12):
        box(SK, "Band", (cx, y, TZ0 + 0.15), (w - 1.0, 0.25, 0.1), tuple(v * 0.7 for v in acc), glow=True,
            collide=False)
    for y in range(17, int(h) - 6, 3):
        if R.random() < 0.55:
            continue
        x = R.uniform(x0 + 2.0, x1 - 6.0)
        box(SK, "Windows", (x, y, TZ0 + 0.12), (R.uniform(2.0, 7.0), 1.4, 0.04),
            tuple(v * R.uniform(0.25, 0.45) for v in (WARM if R.random() < 0.7 else acc2)), glow=True, collide=False)
    # Side faces get a few bands so the towers read from an angle.
    for xx in (x0 + 0.15, x1 - 0.15):
        for y in range(26, int(h) - 4, 24):
            box(SK, "SideBand", (xx, y, (TZ0 + TZ1) / 2), (0.1, 0.25, d - 1.0), tuple(v * 0.6 for v in acc), glow=True,
                collide=False)
    # Crown.
    box(SK, "Crown", (cx, h, (TZ0 + TZ1) / 2), (w - 4.0, 6.0, d - 4.0), TOWER, panel=0.3, thickness=0.09, collide=False)
    box(SK, "CrownRing", (cx, h + 0.1, TZ0 + 1.9), (w - 4.0, 0.3, 0.1), acc2, glow=True, collide=False)
    box(SK, "Mast", (cx, h + 6.0, (TZ0 + TZ1) / 2), (0.6, 18.0, 0.6), TOWER, collide=False, thickness=0.06)
    box(SK, "MastBeacon", (cx, h + 24.0, (TZ0 + TZ1) / 2), (1.0, 1.0, 1.0), RED, glow=True, collide=False)
# Tower A's name and Garett's penthouse (the top floor, warm and lit); Tower B's PRISM crown (club on top).
sign(SK, "ZENITH", ((TA[0] + TA[1]) / 2, 104.0, TZ0 + 0.3), 0, CREAM, size=9.0, energy=1.6)
box(SK, "Penthouse", ((TA[0] + TA[1]) / 2, BRIDGE_Y - 4.0, TZ0 + 0.1), (TA[1] - TA[0] - 3.0, 7.0, 0.05),
    tuple(v * 0.5 for v in WARM), glow=True, collide=False)
box(SK, "PenthouseRail", ((TA[0] + TA[1]) / 2, BRIDGE_Y + 3.2, TZ0 + 0.15), (TA[1] - TA[0] - 1.0, 0.25, 0.1), GOLD,
    glow=True, collide=False)
for k, col in enumerate((PRISM_P, PRISM_K, PRISM_G, PRISM_K)):
    box(SK, "PrismBand", ((TB[0] + TB[1]) / 2, HB - 20.0 + k * 4.5, TZ0 + 0.1), (TB[1] - TB[0] - 1.2, 2.2, 0.05),
        tuple(v * 0.55 for v in col), glow=True, collide=False)
sign(SK, "PRISM", ((TB[0] + TB[1]) / 2, HB - 30.0, TZ0 + 0.3), 0, PRISM_K, size=10.0, energy=1.8)
for k in range(5):  # searchlight beams up from PRISM's roof
    a = math.radians(-30 + k * 15)
    box(SK, "Beam", ((TB[0] + TB[1]) / 2 - 12 + k * 6, HB + 30.0, (TZ0 + TZ1) / 2), (0.5, 60.0, 0.5),
        tuple(v * 0.35 for v in (PRISM_K if k % 2 else PRISM_P)), rot=(0, 0, math.degrees(a) * 0.6), glow=True,
        collide=False)
# The sky bridge: a glass tube between the towers at the penthouse level, lit inside.
BL = TB[0] - TA[1]
box(SK, "BridgeDeck", (0, BRIDGE_Y - 0.5, -124.0), (BL + 1.0, 0.6, 6.0), TOWER, panel=0.3, collide=False,
    thickness=0.08)
box(SK, "BridgeRoof", (0, BRIDGE_Y + 4.0, -124.0), (BL + 1.0, 0.4, 6.0), TOWER, collide=False, thickness=0.08)
box(SK, "BridgeGlass", (0, BRIDGE_Y + 0.2, -121.05), (BL, 3.8, 0.04), tuple(v * 0.25 for v in CYAN), glow=True,
    collide=False)
for y in (BRIDGE_Y - 0.25, BRIDGE_Y + 4.2):
    box(SK, "BridgeEdge", (0, y, -120.95), (BL + 1.0, 0.18, 0.12), CYAN, glow=True, collide=False)
for x in range(-14, 15, 4):
    box(SK, "BridgeRib", (x, BRIDGE_Y - 0.2, -120.98), (0.18, 4.4, 0.16), TOWER, collide=False, thickness=0.06)
for x in (-8.0, 0.0, 8.0):
    box(SK, "BridgeLamp", (x, BRIDGE_Y + 3.6, -122.5), (2.0, 0.12, 0.5), CREAM, glow=True, collide=False)
box(SK, "BridgeUnder", (0, BRIDGE_Y - 0.82, -124.0), (BL, 0.06, 0.4), GOLD, glow=True, collide=False)
# Far skyline: a ring of tall dark blocks with roof edges beyond the square (cheap glow edges).
for i in range(16):
    a = math.radians(-170 + i * 22.0)
    dist = R.uniform(150, 230)
    x, z = math.cos(a) * dist, -70 + math.sin(a) * dist * 0.8
    if -70 + math.sin(a) * dist * 0.8 > 40:
        continue
    if abs(x) < 70 and z > -150:
        continue
    h = R.uniform(40, 110)
    w = R.uniform(14, 30)
    box(SK, "FarTower", (x, 0, z), (w, h, w), hexc("5a4a7a"), panel=0.15, thickness=0.12, collide=False)
    box(SK, "FarCrown", (x, h, z), (w + 0.2, 0.4, w + 0.2), R.choice([GOLD, CYAN, PRISM_K, HOTEL_V, CREAM]),
        glow=True, collide=False)
    if R.random() < 0.5:
        box(SK, "FarBand", (x, h * R.uniform(0.4, 0.8), z), (w + 0.2, 0.5, w + 0.2),
            R.choice([GOLD, CYAN, PRISM_K, HOTEL_V]), glow=True, collide=False)

# =======================================================================================
# PEOPLE: crowds (CrowdPerson under a Crowd with a lane graph)
# =======================================================================================
def crowd(name, pts, links, exits, hear=0.0):
    props = {"script": f'ExtResource("{CROWD}")',
             "points": "PackedVector3Array(" + ", ".join(fmt((x, 0, z)) for x, z in pts) + ")",
             "links": "PackedInt32Array(" + ", ".join(str(i) for ab in links for i in ab) + ")",
             "exits": "PackedInt32Array(" + ", ".join(str(e) for e in exits) + ")"}
    if hear:
        props["hear_radius"] = hear
    return "People/" + S.node(name, "Node3D", parent="People", props=props, groups=["dynamic"])


def person(cr, pos, yaw, role, **kw):
    props = {"transform": xf((pos[0], pos[1] if len(pos) > 2 else 0, pos[-1]), (0, yaw, 0)),
             "script": f'ExtResource("{PERSON}")', "role": f'"{role}"',
             "color": f"Color({fmt(kw.pop('color', color_civ()))}, 1)"}
    for k, v in kw.items():
        if isinstance(v, bool):
            props[k] = "true" if v else "false"
        elif isinstance(v, str):
            props[k] = f'"{v}"'
        elif isinstance(v, tuple):
            props[k] = f"Vector2i({v[0]}, {v[1]})"
        elif isinstance(v, list):
            props[k] = "Array[String]([" + ", ".join(f'"{a}"' for a in v) + "])"
        else:
            props[k] = v
    S.node("Civ", "Node3D", parent=cr, props=props)


def face_to(p, q):
    return math.degrees(math.atan2(-(q[0] - p[0]), -(q[1] - p[1])))


def group_talk(cr, cx, cz, n, r=0.75, roles=("talk", "idle")):
    a0 = PR.uniform(0, 360)
    for i in range(n):
        a = math.radians(a0 + i * 360 / n + PR.uniform(-15, 15))
        p = (cx + math.cos(a) * r, cz + math.sin(a) * r)
        person(cr, p, face_to(p, (cx, cz)), roles[i % len(roles)] if PR.random() < 0.8 else "talk")


def walkers(cr, links, pts, n, speed=(1.1, 1.5)):
    for _ in range(n):
        a, b = links[PR.randrange(len(links))]
        if PR.random() < 0.5:
            a, b = b, a
        t = PR.uniform(0.05, 0.95)
        pa, pb = pts[a], pts[b]
        p = (pa[0] + (pb[0] - pa[0]) * t, pa[1] + (pb[1] - pa[1]) * t)
        person(cr, p, face_to(pa, pb), "walk", start_edge=(a, b), start_t=round(t, 3),
               lane_offset=round(PR.uniform(-1.0, 1.0), 2), walk_speed=round(PR.uniform(*speed), 2))


# --- The forecourt (south of the checkpoint): turned-away visitors, strollers, the kiosks ---------
FC_PTS = [(0, 20), (0, 4), (0, -12), (-16, -15), (-32, -15), (-48, -14), (16, -15), (32, -15), (48, -14),
          (-40, 4), (40, 4)]
FC_LINKS = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (2, 6), (6, 7), (7, 8), (4, 9), (7, 10)]
FCC = crowd("ForecourtCrowd", FC_PTS, FC_LINKS, [0, 9, 10])
walkers(FCC, FC_LINKS[1:9], FC_PTS, 4)
# The queue at the checkpoint (being turned away), facing the booth.
for k, (x, z) in enumerate(((4.4, CPZ + 2.4), (3.8, CPZ + 3.4), (5.0, CPZ + 4.2), (4.2, CPZ + 5.1))):
    person(FCC, (x, z), face_to((x, z), (2.4, CPZ)), "phone" if k == 2 else "idle")
group_talk(FCC, -9.0, -15.0, 3)        # arguing about the closure
group_talk(FCC, 11.0, -17.5, 2)
group_talk(FCC, -36.0, -18.0, 2)
for x, z in ((-41.6, -16.0), (-41.8, -14.2)):  # at the news kiosk
    person(FCC, (x, z), FACE_W + 0, "shop")
for x, z in ((41.6, -15.5), (40.6, -17.0)):  # coffee queue
    person(FCC, (x, z), FACE_E, "shop" if z > -16.5 else "phone")
for x, z, yaw in ((-22.0, -12.4, FACE_N), (22.6, -12.4, FACE_N), (18.0, -18.6, FACE_S)):
    person(FCC, (x, 0.0, z), yaw + 180, "sit", seat_height=0.47)
person(FCC, (3.0, -6.0), 160, "phone")  # filming the towers
person(FCC, (-2.8, -9.5), 10, "idle", child=True)

# --- Inside the line: hotel guests at the drop-off, staff, a few at the edges --------------------
SQ_PTS = [(-50, -30), (-50, -60), (-46, -76), (-62, -74), (50, -30), (50, -60), (46, -76), (62, -74),
          (-34, -94), (-20, -94), (0, -94), (20, -94), (34, -94), (-34, -110)]
SQ_LINKS = [(0, 1), (1, 2), (2, 3), (4, 5), (5, 6), (6, 7), (2, 8), (8, 9), (9, 10), (10, 11), (11, 12), (12, 6),
            (8, 13)]
SQC = crowd("SquareCrowd", SQ_PTS, SQ_LINKS, [3, 7, 13])
walkers(SQC, [(0, 1), (1, 2), (4, 5), (5, 6), (9, 10), (10, 11)], SQ_PTS, 6, speed=(1.0, 1.3))
group_talk(SQC, -38.0, -98.0, 3)       # guests under the canopy
group_talk(SQC, -30.0, -99.5, 2)
person(SQC, (-36.5, 0.9, -104.5), 20, "phone", color=hexc("e8e4ff"))
for x, z in ((-40.0, -86.4), (-26.0, -89.4)):  # chauffeurs by the limos
    person(SQC, (x + 1.5, z), FACE_S, "idle", color=hexc("c8c0e0"), outfit=["Cap"])
group_talk(SQC, -51.0, -46.0, 2)       # under the west arcade
group_talk(SQC, 52.0, -24.0, 3)        # outside the cafe
for x, z in ((53.6, -20.6), (53.6, -19.0)):
    person(SQC, (x, 0.0, z), FACE_W + 180, "sit", seat_height=0.47)
group_talk(SQC, 40.0, -101.0, 3, roles=("idle", "phone"))   # the PRISM queue that isn't moving
for k in range(4):
    person(SQC, (31.5 - k * 0.9, -103.4), FACE_N, "phone" if k % 2 else "idle")

# =======================================================================================
# ARMED PEOPLE
# =======================================================================================
# Area 1, the checkpoint and the square: Dez (scripted) and the Silva men who stop Rhett, two by the
# fountain, two walking the gardens. One Squad, started by the Commotion.
SUIT = ["Tie", "Shades"]
CP = squad("CheckpointSquad", ["SILVA|He killed Dez! Light him up!", "SILVA|All units, the Plaza! It's Rhett!"])
guard(CP, "Dez", (-5.6, 0, CPZ - 2.4), 0, pose="warm", accessories=["Beanie", "Scarf"])
guard(CP, "GateGuardA", (-2.2, 0, CPZ - 1.6), 180, pose="guard", accessories=SUIT)
guard(CP, "GateGuardB", (4.6, 0, CPZ - 1.4), 200, pose="guard", accessories=["Tie", "Cap"], variant="armored")
guard(CP, "GateGuardC", (9.6, 0, CPZ - 3.0), 170, pose="warm", accessories=["Tie"])
guard(CP, "FountainA", (-8.0, 0, FZ + 12.5), 160, pose="guard", accessories=SUIT,
      patrol=[(-8, FZ + 12.5), (-14, FZ + 2), (-12, FZ - 12), (-8, FZ + 12.5)])
guard(CP, "FountainB", (9.0, 0, FZ - 12.0), 0, pose="phone", accessories=["Tie", "Cap"],
      patrol=[(9, FZ - 12), (14, FZ), (11, FZ + 12), (9, FZ - 12)])
guard(CP, "GardenA", (-30.0, 0, -50.0), 90, pose="guard", accessories=SUIT, variant="armored")
SQ_DOORS = [("FacadeW1", (-56.0, 0, -44.0), FACE_E, 2.6), ("FacadeE1", (56.0, 0, -40.0), FACE_W, 2.6),
            ("FacadeW2", (-56.0, 0, -58.0), FACE_E, 2.6), ("FacadeE2", (56.0, 0, -56.0), FACE_W, 2.6),
            ("TowerDoor", (TX, 0, TZ + 3.0), FACE_S, 2.4)]
SE = door_encounter("Square", 5, RED, SQ_DOORS, stagger=0.8, tiers={"grunt": 3, "armored": 1.5},
                    extra={"on_start_lines": lines("RADIO|Checkpoint's down! Everybody out, now!",
                                                    "RADIO|He doesn't reach the Zenith. Hear me?"),
                           "flee_chance": 0.15, "melee_chance": 0.15})
CIV = S.node("PlazaBystanders", "Node3D", parent="Encounters")
guard(f"Encounters/{CIV}", "Doorman", (ECX - 3.0, PLAT_Y, -106.6), 0, color=BYSTANDER, bystander=True, pose="guard",
      accessories=["Cap"], script=False)
guard(f"Encounters/{CIV}", "Doorman2", (ECX + 3.0, PLAT_Y, -106.6), 0, color=BYSTANDER, bystander=True,
      pose="guard", accessories=["Cap"], script=False)
guard(f"Encounters/{CIV}", "Valet", (EX1 + 3.4, 0, -97.4), 160, color=BYSTANDER, bystander=True, pose="phone",
      accessories=["Cap"], script=False)
S.node("PlazaCommotion", "Node3D", parent="Encounters", props={
    "script": f'ExtResource("{COMMOTION}")', "bounds": "AABB(-70, -2, -112, 140, 20, 114)",
    "crowds": "Array[NodePath]([NodePath(\"../../People/ForecourtCrowd\"), NodePath(\"../../People/SquareCrowd\")])",
    "squads": "Array[NodePath]([NodePath(\"../CheckpointSquad\")])",
    "bystanders": f"Array[NodePath]([NodePath(\"../{CIV}\")])",
    "encounters": "Array[NodePath]([NodePath(\"../SquareEncounter\")])"})

# Area 2, the drop-off and the hotel steps: men holding the entrance (they raise their guns when it
# kicks off and hold until Rhett crosses the drop-off line), then a group out of the towers' doors.
ENTRY_TRIGGER = ((0, 1.5, -74.0), (112.0, 4.0, 4.0))
ST = squad("StepsSquad", ["SILVA|Hold the doors! Nobody gets in!", "SILVA|Garett's orders: drop him!"],
           trigger=ENTRY_TRIGGER)
guard(ST, "CanopyA", (ECX - 6.0, PLAT_Y, -103.6), 0, pose="guard", accessories=SUIT, variant="armored")
guard(ST, "CanopyB", (ECX + 6.0, PLAT_Y, -103.6), 0, pose="guard", accessories=SUIT)
guard(ST, "LimoGuard", (-33.0, 0, -86.4), 20, pose="phone", accessories=["Tie", "Cap"])
guard(ST, "TruckGuard", (10.0, 0, -86.6), -30, pose="guard", accessories=SUIT, variant="heavy")
EN_DOORS = [("HotelSide", (-50.0, 0, TZ0), FACE_S, 2.6), ("HotelSide2", (-19.0, 0, TZ0), FACE_S, 2.6),
            ("PodiumW", (-7.0, 0, -112.0), FACE_S, 3.0), ("PodiumE", (7.0, 0, -112.0), FACE_S, 3.0),
            ("PrismSide", (24.0, 0, TZ0), FACE_S, 2.6), ("FacadeE3", (56.0, 0, -88.0), FACE_W, 2.6)]
EE = door_encounter("Entrance", 6, RED, EN_DOORS, trigger=ENTRY_TRIGGER, stagger=0.7,
                    tiers={"grunt": 3, "armored": 1.6, "heavy": 0.6}, heavy_from=1, max_heavy=1,
                    extra={"on_start_lines": lines("RADIO|He's at the doors! Lock down the lobby!",
                                                    "RADIO|Everyone from the towers, out front, now!"),
                           "flee_chance": 0.1, "melee_chance": 0.15})
S.node("CredDrops", "Node", parent="Encounters", props={"script": f'ExtResource("{DROPS}")'})

# =======================================================================================
# AMBIENCE ZONES + AREA BANNERS
# =======================================================================================
zone("Neon Mile", HOTPINK, -7, 7, 0, 26, ambience="amb_club_ext", banner=False, height=14)
zone("The Plaza", GOLD, -56, 56, -96, -8, ambience="amb_city", banner=True, height=20)
zone("The Zenith", CREAM, -56, 56, -112, -96, ambience="amb_city", banner=False, height=12)

# =======================================================================================
# MISSION
# =======================================================================================
wp = {
    "checkpoint": marker("Waypoints", "WpCheckpoint", (0, 1.6, CPZ + 2.0)),
    "fountain": marker("Waypoints", "WpFountain", (FX, 1.6, FZ + FR + 2.0)),
    "doors": marker("Waypoints", "WpDoors", (ECX, PLAT_Y + 1.6, -106.0)),
}
cp = [
    marker("Checkpoints", "CpStart", (0, 0, 12.0), 0),
    marker("Checkpoints", "CpGate", (0, 0, -6.0), 0),
    marker("Checkpoints", "CpFountain", (FX, 0, FZ + FR + 4.0), 0),
    marker("Checkpoints", "CpDropOff", (-8.0, 0, -80.0), 0),
]
S.node("KickedOff", "Node", parent="Mission", props={"script": f'ExtResource("{FLAG}")', "flag": '"plaza_kicked_off"'})
S.node("SquareFight", "Node", parent="Mission", props={
    "script": f'ExtResource("{ALLDONE}")',
    "parts": "Array[NodePath]([NodePath(\"../../Encounters/CheckpointSquad\"), NodePath(\"../../Encounters/SquareEncounter\")])"})
S.node("EntranceFight", "Node", parent="Mission", props={
    "script": f'ExtResource("{ALLDONE}")',
    "parts": "Array[NodePath]([NodePath(\"../../Encounters/StepsSquad\"), NodePath(\"../../Encounters/EntranceEncounter\")])"})
S.node("Director", "Node", parent="Mission", props={
    "script": f'ExtResource("{DIRECTOR}")', "mission_title": '"THE PLAZA"',
    "complete_subtitle": '"The Zenith Hotel"'})
steps = [  # (text, waypoint, condition)
    ("Walk up to the Zenith", "checkpoint", "Mission/KickedOff"),
    ("Fight across the Plaza", "fountain", "Mission/SquareFight"),
    ("Take the hotel steps", "doors", "Mission/EntranceFight"),
    ("Get inside the Zenith", "doors", None),
]
for i, (text, w, cond) in enumerate(steps):
    props = {"script": f'ExtResource("{STEP}")', "text": f'"{text}"',
             "waypoint": f'NodePath("../../../Waypoints/{wp[w]}")',
             "checkpoint_spawn": f'NodePath("../../../Checkpoints/{cp[i]}")'}
    if cond:
        props["condition"] = f'NodePath("../../../{cond}")'
    else:
        props["reach_radius"] = 2.5
    S.node(f"Step{i + 1}", "Node", parent="Mission/Director", props=props)

S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH, props={
    "small_prop_range": 42.0, "prop_range": 85.0, "kit_range": 78.0, "kit_range_margin": 10.0})
S.node("SkylineBatcher", parent="Skyline", instance=BATCH, props={
    "exclude_group": '&"no_such_group"', "cell_size": 60.0})

Path("scenes/levels").mkdir(parents=True, exist_ok=True)
S.write("scenes/levels/plaza_level.tscn")
n_people = sum(1 for n in S.nodes if 'name="Civ' in n)
print(f"wrote scenes/levels/plaza_level.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings), "
      f"{neon_props.COUNT['props']} props, {n_people} civilians")
