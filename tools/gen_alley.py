"""Generates scenes/levels/alley_level.tscn: the Alley, the first finished area (spec 21).

Run from the project root:  PYTHONDONTWRITEBYTECODE=1 python3 tools/gen_alley.py
Re-running overwrites the scene, so edit this file, not the .tscn.

Route (forward is -Z):
  A   narrow alley       x -3..3,   z 20 (fenced dead end) .. -40    the smoker (claw tutorial)
  B1  side passage       x 3..12,   z -33..-40
  CY  kitchen courtyard  x 12..34,  z -24..-52                         thugs + the gunman with the pistol
  C   fire-escape alley  x 28..34,  z -52..-85  (gate at z -85)       first gunfight, armour
  ST  the street         z -86..-111 (road z -89..-107, 4 lanes + median), traffic, gunmen
  TU  underpass tunnel   x 62..70,  z -111..-166                       ambush from alcoves
  MK  market mouth       z -166..-200                                  exit -> end card
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import neon_gen  # noqa: E402

neon_gen.init(2121)
from neon_gen import *  # noqa: E402,F401,F403
import neon_props  # noqa: E402
from neon_props import prop  # noqa: E402

DOOR_SCRIPT = S.ext_res("Script", "res://scripts/world/door.gd")
DIRECTOR = S.ext_res("Script", "res://scripts/missions/mission_director.gd")
STEP = S.ext_res("Script", "res://scripts/missions/mission_step.gd")
HAS_WEAPON = S.ext_res("Script", "res://scripts/missions/has_weapon.gd")
SQUAD = S.ext_res("Script", "res://scripts/world/squad.gd")
GRUNT = S.ext_res("PackedScene", "res://scenes/enemies/grunt.tscn")
LANE = S.ext_res("Script", "res://scripts/world/traffic_lane.gd")
FIRE = S.ext_res("Script", "res://scripts/world/fire_fx.gd")
FLICKER = S.ext_res("Script", "res://scripts/world/flicker.gd")
VEHICLE = S.ext_res("Script", "res://scripts/props/vehicle_prop.gd")
SPAWN_DOOR = S.ext_res("Script", "res://scripts/world/spawn_door.gd")

# --- Palettes (spec 21) ----------------------------------------------------------------
MAG, VIO, CYAN = hexc("ff26d9"), hexc("9933ff"), hexc("1accff")
ALLEY = [MAG, VIO, CYAN]
PINK = hexc("ff6fb5")
DIM_WALL = hexc("5a3d8c")      # building lines in the dark alley: dim violet
SODIUM = hexc("ffb347")
STREET_WALL = hexc("8a6a4a")
WHITE = hexc("e6ecff")
TEAL = hexc("2ee6c8")
GOLD = hexc("ffd36b")
MK_PINK = hexc("ff4fa3")
FIRE_ORANGE = hexc("ff7a2a")
ENEMY_ALLEY = hexc("ff5a1a")
ENEMY_STREET = hexc("ff3fb4")
HER_YELLOW = (1.0, 0.9, 0.5)

FACE_N, FACE_S, FACE_W, FACE_E = 0, 180, 90, -90  # prop yaw: front faces -Z / +Z / -X / +X
R = neon_gen.rng

S.node("Alley", "Node3D", parent=None, groups=["navigation_source"])
for g in ("Floors", "Ground", "Buildings", "Dressing", "Lights", "Street", "Tunnel", "Market", "Doors",
          "Waypoints", "Checkpoints", "Encounters", "Zones", "Mission"):
    group(g)


# --- Helpers ---------------------------------------------------------------------------
def bldg(x0, x1, z0, z1, h, faces, col=DIM_WALL, style="tenement", accent=PINK, lit=0.16, parent="Buildings"):
    """A kit building filling the rect, dressed on the given faces (PX/NX/PZ/NZ bits)."""
    kit(parent, "Bldg", ((x0 + x1) / 2, 0, (z0 + z1) / 2), (x1 - x0, h, z1 - z0), col, style,
        faces=faces, accent=accent, lit=lit)


def row(x0, x1, z0, z1, along, faces, heights=(12, 20), seg=(7, 12), first=0, last=0, **kw):
    """Buildings split along X ("x") or Z ("z") with varied heights. first/last add face bits to
    the end pieces (e.g. a face toward a side passage)."""
    a0, a1 = (x0, x1) if along == "x" else (z0, z1)  # first = the low end (west / north)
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
        "omni_range": rng_, "omni_attenuation": atten, "shadow_enabled": "false"})


def spot(parent, pos, rot, color, energy=2.0, rng_=12.0, angle=35.0):
    return S.node("Spot", "SpotLight3D", parent=parent, props={
        "transform": xf(pos, rot), "light_color": f"Color({fmt(color)}, 1)", "light_energy": energy,
        "spot_range": rng_, "spot_angle": angle, "shadow_enabled": "false"})


def flicker(parent, name, pattern="buzz"):
    return S.node(name, "Node3D", parent=parent, props={"script": f'ExtResource("{FLICKER}")',
                                                        "pattern": f'"{pattern}"'})


def tube(parent, pos, size, color, rot=(0, 0, 0)):
    """A glowing neon tube (solid light), dynamic so Flicker can blink it."""
    box(parent, "Tube", pos, size, color, rot=rot, glow=True, collide=False, dynamic=True)


def fire(parent, pos, energy=2.2, rng_=9.0):
    S.node("Fire", "Node3D", parent=parent, props={"transform": xf(pos), "script": f'ExtResource("{FIRE}")',
                                                   "kind": '"fire"', "light_energy": energy, "light_range": rng_})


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
    """A sagging overhead cable from a to b (thin boxes along a parabola)."""
    import math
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


def fire_escape(parent, x, z, wall_side, storeys=3, col=DIM_WALL, start=1):
    """Stacked fire-escape storeys against a wall (wall_side: 'w' wall to the west -> faces +X)."""
    yaw = {"w": FACE_E, "e": FACE_W, "s": FACE_N, "n": FACE_S}[wall_side]
    for k in range(start, start + storeys):
        prop(parent, "fire_escape", (x, 3.2 * k, z), rot=(0, yaw, 0), color=col)


def her_trail(points):
    """Bits of Rena's yellow (from the wake scene) leading the way in."""
    for i, (x, z) in enumerate(points):
        box("Dressing", "Trail", (x, 0.0, z), (0.12, 0.03, 0.2), tuple(c * (1.3 - i * 0.12) for c in HER_YELLOW),
            rot=(0, R.uniform(0, 360), 0), glow=True, collide=False)


# =======================================================================================
# GROUND + FLOORS (floor scheme, docs/rendering.md): wet asphalt outdoors (DECISIONS #27),
# grid sidewalks along the street (added with the street below), a grid variant in the tunnel.
# =======================================================================================
collider("Ground", "Ground", (35, -0.5, -90), (260, 1, 260), surface="concrete")
floor_plane("AlleyFloor", -3, 3, -40, 20, MAG, CYAN, paving=1, surface="concrete")
floor_plane("PassageFloor", 3, 12, -40, -33, VIO, MAG, paving=1, surface="concrete")
floor_plane("CourtyardFloor", 12, 34, -52, -24, FIRE_ORANGE, VIO, paving=1, surface="concrete")
floor_plane("FireEscapeFloor", 28, 34, -86, -52, CYAN, MAG, paving=1, surface="concrete")
floor_plane("StreetFloor", -60, 130, -111, -86, SODIUM, WHITE, paving=1, surface="concrete")
interior_floor("TunnelFloor", 62, 70, -166, -111, TEAL, kind="service", energy=0.45, surface="concrete")
floor_plane("MarketFloor", 40, 92, -205, -166, GOLD, MK_PINK, paving=1, surface="concrete")

# =======================================================================================
# A: THE NARROW ALLEY (start)
# =======================================================================================
# West wall the whole way (z 20 .. -48, closes the corner); east block up to the passage.
row(-11, -3, -40, 20, "z", PX, heights=(14, 22))
row(3, 12, -24, 20, "z", NX, heights=(12, 19))
# The east block's corner piece also faces the passage (north) and the courtyard (east).
bldg(3.1, 12.0, -33, -24.1, 13.0, PX | NX | NZ)
# Behind the start: the alley carries on past the fence into darkness, closed far back.
bldg(-11, 12, 20, 28, 16.0, NZ)
# The fence Rhett climbed over (behind the start): chain-link across the alley.
for x in (-1.5, 1.5):
    prop("Dressing", "chainlink_fence", (x, 0, 4.0), rot=(0, 0, 0), color=VIO)
omni("Lights", (0, 2.5, 12), (0.35, 0.3, 0.6), 0.6, 10)  # dim glow beyond the fence
her_trail([(0.4, 2.0), (-0.3, -1.5), (0.6, -5.0), (-0.2, -8.5), (0.3, -12.0), (-0.5, -15.5)])

# Dressing, south to north. West wall at x = -3 (props face +X), east wall at x = 3 (face -X).
prop("Dressing", "dumpster", (-2.2, 0, -3.5), rot=(0, FACE_E, 0), color=VIO)
prop("Dressing", "trash_bags", (-2.3, 0, -1.4), rot=(0, 30, 0), color=VIO)
prop("Dressing", "cardboard_boxes", (2.4, 0, -6.0), rot=(0, 75, 0), color=MAG)
prop("Dressing", "pallet", (2.85, 0, -8.2), rot=(80, FACE_W, 0), color=VIO)  # leaning on the wall
prop("Dressing", "ac_unit", (-3.0, 3.4, -6.5), rot=(0, FACE_E, 0), color=DIM_WALL)
prop("Dressing", "ac_unit", (-3.0, 6.8, -9.0), rot=(0, FACE_E, 0), color=DIM_WALL)
prop("Dressing", "ac_unit", (3.0, 4.2, -13.0), rot=(0, FACE_W, 0), color=DIM_WALL)
prop("Dressing", "pipe_cluster", (-3.0, 0, -11.0), rot=(0, FACE_E, 0), color=DIM_WALL)
prop("Dressing", "pipe_cluster", (3.0, 0, -19.5), rot=(0, FACE_W, 0), color=DIM_WALL)
prop("Dressing", "steam_vent", (0.8, 0.01, -10.5), color=DIM_WALL)
steam("Dressing", (0.8, 0.05, -10.5))
fire_escape("Dressing", -3.0 + 0.0, -15.0, "w", storeys=4)
prop("Dressing", "laundry_line", (0, 6.5, -18.0), rot=(0, 90, 0), color=PINK)
cable("Dressing", (-3, 8.0, -4), (3, 8.5, -7), 0.8)
cable("Dressing", (-3, 9.0, -21), (3, 8.4, -23), 0.7)
cable("Dressing", (-3, 11.5, -28), (3, 12.0, -31), 1.0)
# Light: a warm caged lamp, a magenta blade sign, a cyan tube that buzzes.
prop("Dressing", "wall_lamp", (-3.0, 3.0, -7.5), rot=(0, FACE_E, 0), color=DIM_WALL, glow=hexc("ffc27a"))
omni("Lights", (-2.4, 2.8, -7.5), hexc("ffc27a"), 0.9, 7)
prop("Dressing", "neon_sign_vertical", (3.0, 5.0, -14.0), rot=(0, FACE_W, 0), color=MAG, glow=MAG)
omni("Lights", (2.0, 4.5, -14.0), MAG, 1.2, 9)
f = flicker("Lights", "CyanTube", "buzz")
tube(f"Lights/{f}", (-2.9, 2.6, -22.0), (0.06, 0.06, 2.2), CYAN)
S.node("Light", "OmniLight3D", parent=f"Lights/{f}", props={
    "transform": xf((-2.3, 2.4, -22.0)), "light_color": f"Color({fmt(CYAN)}, 1)", "light_energy": 0.9,
    "omni_range": 7.0, "shadow_enabled": "false"})
prop("Dressing", "wall_lamp", (3.0, 3.0, -27.0), rot=(0, FACE_W, 0), color=DIM_WALL, glow=hexc("ffc27a"))
omni("Lights", (2.4, 2.8, -27.0), hexc("ffc27a"), 0.8, 7)  # over the smoker
prop("Dressing", "utility_box", (-2.6, 0, -29.5), rot=(0, FACE_E, 0), color=VIO, glow=hexc("39ff7a"))
prop("Dressing", "trash_bags", (2.2, 0, -31.0), rot=(0, 200, 0), color=VIO)
prop("Dressing", "oil_drum", (-2.4, 0, -36.5), color=VIO)
prop("Dressing", "dumpster", (-0.5, 0, -39.1), rot=(0, FACE_S, 0), color=MAG)
prop("Dressing", "neon_sign_box", (0.0, 4.2, -40.0), rot=(0, FACE_S, 0), color=CYAN, glow=CYAN)
omni("Lights", (0.0, 3.8, -39.0), CYAN, 1.0, 9)

# =======================================================================================
# B1: SIDE PASSAGE -> CY: KITCHEN COURTYARD
# =======================================================================================
# North block (closes A at z -40, the passage's north wall, the courtyard's west wall north part).
row(-11, 12, -56, -40, "x", PZ, heights=(15, 21), last=PX)
# Courtyard south wall (the restaurant: kitchen back door) and the courtyard north (C west block).
bldg(12.1, 33.9, -16, -24, 11.0, NZ, style="shop", col=hexc("6a3d6a"), accent=hexc("ffc27a"), lit=0.3)
row(12, 28, -86, -52, "z", PX, heights=(13, 20), first=NZ, last=PZ)
# East block: courtyard east wall and C's east wall (its street end faces the street too).
row(34, 42, -86, -24, "z", NX, heights=(14, 22), first=NZ)

# Passage dressing.
prop("Dressing", "ac_unit", (6.0, 3.0, -33.0), rot=(0, FACE_N, 0), color=DIM_WALL)
prop("Dressing", "pipe_cluster", (9.0, 0, -40.0), rot=(0, FACE_S, 0), color=DIM_WALL)
prop("Dressing", "cardboard_boxes", (10.5, 0, -39.0), rot=(0, 20, 0), color=MAG)
cable("Dressing", (3, 7.0, -33), (12, 7.5, -40), 0.6)

# Courtyard: burning barrel (the key light), the gang's hangout, a parked van, a loading dock.
BARREL = (22.0, 0.0, -44.0)
prop("Dressing", "oil_drum", BARREL, color=FIRE_ORANGE)
fire("Lights", (BARREL[0], 0.9, BARREL[2]), energy=2.6, rng_=12.0)
prop("Dressing", "crate_stack", (16.5, 0, -48.5), rot=(0, 10, 0), color=VIO)
prop("Dressing", "pallet", (24.5, 0, -48.5), rot=(0, 30, 0), color=VIO)
prop("Dressing", "pallet", (24.6, 0.15, -48.4), rot=(0, 37, 0), color=VIO)
prop("Dressing", "trash_bags", (13.0, 0, -50.5), rot=(0, 90, 0), color=VIO)
prop("Dressing", "dumpster", (14.0, 0, -28.0), rot=(0, FACE_E, 0), color=MAG)
prop("Dressing", "dumpster", (17.0, 0, -25.2), rot=(0, FACE_N, 0), color=VIO)
prop("Dressing", "cardboard_boxes", (13.0, 0, -31.0), rot=(0, 15, 0), color=MAG)
prop("Dressing", "van", (29.5, 0, -30.0), rot=(0, 8, 0), color=hexc("7a6aa0"))
# Kitchen back door: a lit doorway with steam.
box("Dressing", "KitchenDoor", (21.0, 0, -24.15), (1.6, 2.4, 0.2), hexc("ffc27a"), panel=0.4)
box("Dressing", "KitchenGlow", (21.0, 2.55, -24.2), (1.8, 0.08, 0.1), hexc("ffc27a"), glow=True, collide=False)
spot("Lights", (21.0, 3.2, -24.6), (-60, 0, 0), hexc("ffc27a"), 1.6, 9, 50)
prop("Dressing", "steam_vent", (24.0, 0.01, -25.0), color=DIM_WALL)
steam("Dressing", (24.0, 0.05, -25.0), 0.25)
prop("Dressing", "ac_unit", (26.0, 3.5, -24.0), rot=(0, FACE_N, 0), color=DIM_WALL)
# Loading dock on the east wall (x 30..34): a raised slab with a ramp; the gunman's post.
box("Dressing", "Dock", (32.0, 0, -44.0), (4.0, 1.0, 8.0), hexc("6a5a8a"), panel=0.5, surface="concrete")
collider("DockRamp", "Dressing", (28.9, 0.42, -41.5), (2.5, 0.2, 2.6), rot=(0, 0, 24))
box("Dressing", "DockRampVis", (28.9, 0.38, -41.5), (2.5, 0.08, 2.6), hexc("6a5a8a"), rot=(0, 0, 24), collide=False)
box("Dressing", "DockShutter", (33.85, 1.0, -44.0), (0.2, 3.0, 5.0), hexc("8a7ab0"), panel=1.0)
box("Dressing", "DockStrip", (33.7, 4.15, -44.0), (0.12, 0.1, 5.2), PINK, glow=True, collide=False)
prop("Dressing", "cardboard_boxes", (31.0, 1.0, -47.0), rot=(0, 40, 0), color=MAG)
prop("Dressing", "wall_lamp", (34.0, 3.6, -40.5), rot=(0, FACE_W, 0), color=DIM_WALL, glow=hexc("ffc27a"))
omni("Lights", (33.3, 3.3, -40.5), hexc("ffc27a"), 0.8, 8)
prop("Dressing", "laundry_line", (23.0, 7.0, -38.0), rot=(0, 90, 0), color=PINK, scale=1.8)
prop("Dressing", "laundry_line", (17.0, 8.5, -32.0), rot=(0, 20, 0), color=CYAN, scale=1.5)
fire_escape("Dressing", 16.0, -51.9, "n", storeys=3)
prop("Dressing", "neon_sign_vertical", (12.0, 6.0, -45.0), rot=(0, FACE_E, 0), color=VIO, glow=VIO)
omni("Lights", (13.0, 5.5, -45.0), VIO, 1.0, 9)
cable("Dressing", (12, 9.0, -29), (34, 10.0, -35), 1.4)
cable("Dressing", (12, 10.5, -49), (34, 9.5, -46), 1.2)

# =======================================================================================
# C: FIRE-ESCAPE ALLEY (first gunfight) + the gate to the street
# =======================================================================================
fire_escape("Dressing", 28.0, -62.0, "w", storeys=3)
fire_escape("Dressing", 34.0, -75.0, "e", storeys=3, start=1)
# The balcony gunmen stand on: a walkable slab on the east wall (y 3.2) behind a rail.
BAL_Y = 3.2
box("Dressing", "Balcony", (32.6, BAL_Y - 0.15, -67.0), (2.8, 0.15, 7.0), DIM_WALL, panel=0.3, surface="metal")
box("Dressing", "BalconyRail", (31.25, BAL_Y, -67.0), (0.08, 1.0, 7.0), CYAN, collide=True)
prop("Dressing", "dumpster", (29.2, 0, -58.0), rot=(0, FACE_E, 0), color=CYAN)
prop("Dressing", "trash_bags", (33.0, 0, -60.5), rot=(0, 140, 0), color=VIO)
prop("Dressing", "oil_drum", (29.0, 0, -71.5), color=VIO)
prop("Dressing", "oil_drum", (29.6, 0, -72.3), color=VIO)
prop("Dressing", "cardboard_boxes", (33.0, 0, -78.0), rot=(0, 60, 0), color=MAG)
prop("Dressing", "pallet", (29.0, 0, -80.5), rot=(0, 12, 0), color=VIO)
prop("Dressing", "utility_box", (33.6, 0, -82.0), rot=(0, FACE_W, 0), color=VIO, glow=hexc("ff3b3b"))
prop("Dressing", "pipe_cluster", (28.0, 0, -66.0), rot=(0, FACE_E, 0), color=DIM_WALL)
prop("Dressing", "ac_unit", (34.0, 6.5, -58.0), rot=(0, FACE_W, 0), color=DIM_WALL)
prop("Dressing", "ac_unit", (28.0, 5.0, -77.0), rot=(0, FACE_E, 0), color=DIM_WALL)
prop("Dressing", "neon_sign_vertical", (28.0, 5.5, -56.0), rot=(0, FACE_E, 0), color=CYAN, glow=CYAN)
omni("Lights", (29.0, 5.0, -56.0), CYAN, 1.1, 10)
f = flicker("Lights", "MagentaTube", "dying")
tube(f"Lights/{f}", (33.9, 3.0, -72.0), (0.06, 2.4, 0.06), MAG)
S.node("Light", "OmniLight3D", parent=f"Lights/{f}", props={
    "transform": xf((33.2, 2.8, -72.0)), "light_color": f"Color({fmt(MAG)}, 1)", "light_energy": 1.0,
    "omni_range": 8.0, "shadow_enabled": "false"})
cable("Dressing", (28, 8.0, -63), (34, 8.6, -66), 0.6)
cable("Dressing", (28, 10.0, -79), (34, 9.5, -82), 0.8)
# The street's sodium light spills in at the far end.
omni("Lights", (31.0, 4.5, -86.0), SODIUM, 1.6, 14)


def door(name, x, z, width=6.0, color=CYAN):
    """A chain-link style sliding gate (Door: two NeonBox leaves)."""
    n = S.node(name, "Node3D", parent="Doors", props={
        "transform": xf((x, 0, z)), "script": f'ExtResource("{DOOR_SCRIPT}")', "width": width,
        "locked_color": f"Color({fmt(hexc('ff2633'))}, 1)", "open_color": f"Color({fmt(color)}, 1)"})
    for leaf in ("LeafL", "LeafR"):
        box(f"Doors/{n}", leaf, (0, 0, 0), (width / 2, 3.2, 0.12), color, panel=0.25, dynamic=True)
    box("Doors", f"{name}Strip", (x, 3.3, z), (width + 0.4, 0.1, 0.1), hexc("ff2633"), glow=True, collide=False)
    return n


door("Gate", 31.0, -85.0)

# =======================================================================================
# ST: THE STREET (4 lanes, median, deadly traffic)
# =======================================================================================
ROAD_Z0, ROAD_Z1 = -89.0, -107.0
LANES_EB = (-90.8, -94.4)     # eastbound (+X)
LANES_WB = (-101.6, -105.2)   # westbound (-X)
MEDIAN = (-96.2, -99.8)
X_W, X_E = -45.0, 115.0       # road tunnels at both ends

# Near side (south of the street): buildings facing the street, leaving the gate gap.
row(-45, 12, -86, -76, "x", NZ, heights=(14, 24), col=STREET_WALL, style="shop", accent=SODIUM, lit=0.3)
row(42, 115, -86, -76, "x", NZ, heights=(14, 26), col=STREET_WALL, style="shop", accent=SODIUM, lit=0.3)
# Far side: buildings facing the street, a gap for the underpass (x 62..70).
row(-45, 62, -121, -111, "x", PZ, heights=(16, 28), col=STREET_WALL, style="shop", accent=SODIUM, lit=0.3)
row(70, 115, -121, -111, "x", PZ, heights=(16, 28), col=STREET_WALL, style="shop", accent=SODIUM, lit=0.3)
# Over the underpass portal.
box("Street", "PortalTop", (66, 5.0, -116), (8.4, 9.0, 10), STREET_WALL, panel=0.4)
# Road tunnels at both ends: bridging blocks over the road; the lanes vanish into the dark.
for x in (X_W - 4.0, X_E + 4.0):
    box("Street", "RoadBridge", (x, 6.5, (ROAD_Z0 + ROAD_Z1) / 2), (8, 14, ROAD_Z1 - ROAD_Z0 + 2.0),
        STREET_WALL, panel=0.6)
    box("Street", "RoadTunnelDark", (x, 0, (ROAD_Z0 + ROAD_Z1) / 2), (ROAD_Z1 - ROAD_Z0 + 2.0, 6.4, 0.3), (0.05, 0.05, 0.08),
        rot=(0, 90, 0), collide=False)
    for zl in (*LANES_EB, *LANES_WB):  # tunnel lamps over each lane mouth
        box("Street", "MouthLamp", (x + (4.05 if x < 0 else -4.05), 6.3, zl), (0.1, 0.12, 1.6), SODIUM,
            glow=True, collide=False)
# Keep the player out of the road tunnels.
collider("RoadStopW", "Street", (X_W + 6.0, 2.0, -98.5), (0.5, 4.0, 25))
collider("RoadStopE", "Street", (X_E - 6.0, 2.0, -98.5), (0.5, 4.0, 25))

# Sidewalks (grid, with kerbs on the road side), lane markings, the median (visual only).
sidewalk("SidewalkS", X_W, X_E, ROAD_Z0, -86.0, SODIUM, WHITE, kerb="n", kerb_color=hexc("6a6a80"))
sidewalk("SidewalkN", X_W, X_E, -111.0, ROAD_Z1, SODIUM, WHITE, kerb="s", kerb_color=hexc("6a6a80"))
for z in ((LANES_EB[0] + LANES_EB[1]) / 2, (LANES_WB[0] + LANES_WB[1]) / 2):
    x = X_W + 2.0
    while x < X_E - 2:
        box("Street", "Dash", (x, 0.005, z), (2.5, 0.01, 0.12), (0.55, 0.55, 0.6), glow=True, collide=False)
        x += 6.0
box("Street", "MedianKerbN", ((X_W + X_E) / 2, 0.0, MEDIAN[0]), (X_E - X_W, 0.2, 0.2), SODIUM, collide=False,
    thickness=0.008)
box("Street", "MedianKerbS", ((X_W + X_E) / 2, 0.0, MEDIAN[1]), (X_E - X_W, 0.2, 0.2), SODIUM, collide=False,
    thickness=0.008)
# Jersey barriers along the median with gaps to run through (cover from both directions).
MZ = (MEDIAN[0] + MEDIAN[1]) / 2
for x0, x1 in ((-30, -8), (2, 24), (38, 56), (74, 100)):
    x = x0
    while x < x1:
        prop("Street", "jersey_barrier", (x + 1.1, 0, MZ + R.uniform(-0.3, 0.3)), rot=(0, 90 + R.uniform(-4, 4), 0),
             color=hexc("b8a890"))
        x += 2.4
# A wreck burning on the median, and a crashed car against it.
vehicle("Street", "family_car_wrecked", (62.0, 0, MZ), 80, hexc("8a8aa0"), col_size=(2.0, 1.4, 4.4))
fire("Lights", (61.3, 0.8, MZ + 0.4), energy=2.4, rng_=11.0)
# Crosswalk at the gate: stripes across the road, and dead traffic lights blinking amber.
for i in range(9):
    z = ROAD_Z0 - 1.0 - i * 2.0
    if MEDIAN[1] < z < MEDIAN[0]:
        continue
    box("Street", "Zebra", (31.0, 0.004, z), (5.0, 0.01, 0.9), (0.16, 0.16, 0.2), glow=True, collide=False)
for x, z, yaw in ((27.0, -87.6, FACE_N), (35.5, -109.4, FACE_S)):
    prop("Street", "traffic_light", (x, 0, z), rot=(0, yaw, 0), color=hexc("8a8aa0"), glow=SODIUM)
f = flicker("Lights", "AmberBlink", "buzz")
omni(f"Lights/{f}", (28.5, 5.0, -88.5), SODIUM, 1.0, 8)
# Street lamps (sodium) along both pavements; each with a warm pool of light.
for x in range(-36, 112, 18):
    for z, yaw in ((-87.3, FACE_N), (-109.6, FACE_S)):
        if 60 < x < 72 and z < -100:
            continue  # keep the underpass mouth clear
        prop("Street", "lamp_post", (x, 0, z), rot=(0, yaw, 0), color=hexc("8a7a6a"), glow=SODIUM)
        omni("Lights", (x, 4.0, z - 1.5 if z > -100 else z + 1.5), SODIUM, 1.4, 13)
# Pavement clutter (cover on the far side, where the gunmen wait).
for p, name, yaw, col in (((10, 0, -109.8), "street_bin", FACE_S, SODIUM), ((18, 0, -110), "hydrant", 0, MAG),
                          ((46, 0, -109.9), "utility_box", FACE_S, SODIUM), ((52, 0, -109.5), "vending_machine",
                                                                              FACE_S, CYAN),
                          ((80, 0, -110), "street_bin", FACE_S, SODIUM), ((-10, 0, -87.2), "hydrant", 0, MAG),
                          ((4, 0, -87.0), "street_bin", FACE_N, SODIUM), ((48, 0, -87.0), "bike_rack", FACE_N, CYAN),
                          ((58, 0, -87.1), "vending_machine", FACE_N, MAG), ((76, 0, -108.6), "manhole", 0, WHITE)):
    prop("Street", name, p, rot=(0, yaw, 0), color=col, glow=col if name == "vending_machine" else None)
prop("Street", "manhole", (20, 0.005, -93.0), color=hexc("8a8aa0"))
prop("Street", "manhole", (44, 0.005, -103.5), color=hexc("8a8aa0"))
steam("Street", (44, 0.05, -103.5), 0.3)
prop("Street", "jersey_barrier", (40, 0, -109.0), rot=(0, 8, 0), color=hexc("b8a890"))
prop("Street", "jersey_barrier", (57, 0, -108.8), rot=(0, -6, 0), color=hexc("b8a890"))
# Big signs on the street facades (the street is brighter than the alley).
prop("Street", "neon_sign_box", (20.0, 7.0, -111.0), rot=(0, FACE_S, 0), color=SODIUM, glow=SODIUM, scale=2.0)
prop("Street", "neon_sign_box", (88.0, 9.0, -111.0), rot=(0, FACE_S, 0), color=CYAN, glow=CYAN, scale=2.2)
prop("Street", "neon_sign_vertical", (50.0, 8.0, -86.0), rot=(0, FACE_N, 0), color=MAG, glow=MAG, scale=2.0)
prop("Street", "neon_sign_vertical", (-12.0, 8.0, -111.0), rot=(0, FACE_S, 0), color=VIO, glow=VIO, scale=2.0)
# Underpass sign above the portal.
box("Street", "UnderpassSign", (66.0, 4.3, -110.95), (6.0, 0.6, 0.12), TEAL, glow=True, collide=False)

# Traffic: each lane is a TrafficLane running along its local -Z.
for i, z in enumerate(LANES_EB):
    S.node(f"LaneEB{i + 1}", "Node3D", parent="Street", props={
        "transform": xf((X_W - 15.0, 0, z), (0, -90, 0)), "script": f'ExtResource("{LANE}")',
        "length": X_E - X_W + 30.0, "interval": f"Vector2({2.0 + i * 0.6:g}, {4.6 + i * 0.8:g})"},
        groups=["dynamic"])
for i, z in enumerate(LANES_WB):
    S.node(f"LaneWB{i + 1}", "Node3D", parent="Street", props={
        "transform": xf((X_E + 15.0, 0, z), (0, 90, 0)), "script": f'ExtResource("{LANE}")',
        "length": X_E - X_W + 30.0, "interval": f"Vector2({2.3 + i * 0.5:g}, {5.0 + i * 0.6:g})"},
        groups=["dynamic"])

# =======================================================================================
# TU: THE UNDERPASS TUNNEL
# =======================================================================================
TX0, TX1, TZ0, TZ1, TH = 62.0, 70.0, -166.0, -111.0, 5.0
ALC = (-140.0, -135.0)  # maintenance alcoves on both sides
TCOL = hexc("2a6a66")
for side, x, sgn in (("w", TX0, -1), ("e", TX1, 1)):
    for z0, z1 in ((TZ1, ALC[1]), (ALC[0], TZ0)):
        box("Tunnel", "Wall", (x + sgn * 0.25, 0, (z0 + z1) / 2), (0.5, TH, abs(z1 - z0)), TCOL, panel=0.35,
            surface="concrete")
    # Alcove: a small room behind the gap.
    ax = x + sgn * 1.75
    box("Tunnel", "AlcoveBack", (x + sgn * 3.25, 0, (ALC[0] + ALC[1]) / 2), (0.5, TH, 5.5), TCOL, panel=0.35)
    for z in ALC:
        box("Tunnel", "AlcoveSide", (ax, 0, z + (0.25 if z == ALC[0] else -0.25)), (3.0, TH, 0.5), TCOL, panel=0.35)
    box("Tunnel", "AlcoveLintel", (x, 3.0, (ALC[0] + ALC[1]) / 2), (0.5, TH - 3.0, 5.0), TCOL)
    box("Tunnel", "AlcoveCeil", (ax, TH, (ALC[0] + ALC[1]) / 2), (3.5, 0.4, 5.5), TCOL)
    omni("Tunnel", (ax, 2.4, (ALC[0] + ALC[1]) / 2), hexc("ff3b3b") if side == "w" else TEAL, 0.7, 6)
box("Tunnel", "Ceiling", ((TX0 + TX1) / 2, TH, (TZ0 + TZ1) / 2), (TX1 - TX0 + 1.0, 0.4, TZ1 - TZ0), TCOL,
    panel=0.4)
box("Tunnel", "Mass", ((TX0 + TX1) / 2, TH + 0.4, (TZ0 + TZ1) / 2), (TX1 - TX0 + 12, 10.0, TZ1 - TZ0 - 10), TCOL,
    collide=False)
# Strip lights down the middle; every few dead or dying.
z = TZ1 - 3.0
i = 0
while z > TZ0 + 2.0:
    dead = i in (3, 9)
    dying = i in (5, 6, 11)
    if dead:
        prop("Tunnel", "tunnel_light", ((TX0 + TX1) / 2, TH - 0.2, z), rot=(0, 90, 0), color=TCOL, glow=(0.08, 0.1, 0.1))
    elif dying:
        f = flicker("Tunnel", f"Dying{i}", "dying")
        prop(f"Tunnel/{f}", "tunnel_light", ((TX0 + TX1) / 2, TH - 0.2, z), rot=(0, 90, 0), color=TCOL, glow=TEAL,
             dynamic=True)
        omni(f"Tunnel/{f}", ((TX0 + TX1) / 2, TH - 0.6, z), TEAL, 0.8, 7)
    else:
        prop("Tunnel", "tunnel_light", ((TX0 + TX1) / 2, TH - 0.2, z), rot=(0, 90, 0), color=TCOL, glow=TEAL)
        if i % 2 == 0:
            omni("Tunnel", ((TX0 + TX1) / 2, TH - 0.6, z), TEAL, 0.8, 8)
    z -= 4.5
    i += 1
# Wall stripes and clutter: a camp in the west alcove (cardboard, a drum fire), pipes, a fallen fence.
for x in (TX0 + 0.52, TX1 - 0.52):
    box("Tunnel", "Stripe", (x, 1.1, (TZ0 + TZ1) / 2), (0.02, 0.03, TZ1 - TZ0 - 2), tuple(c * 0.35 for c in TEAL),
        glow=True, collide=False)
prop("Tunnel", "cardboard_boxes", (TX0 - 2.5, 0, -135.9), rot=(0, 30, 0), color=VIO)
prop("Tunnel", "trash_bags", (TX0 - 1.0, 0, -139.3), rot=(0, 70, 0), color=VIO)
prop("Tunnel", "oil_drum", (TX0 - 2.4, 0, -139.0), color=FIRE_ORANGE)
fire("Tunnel", (TX0 - 2.4, 0.9, -139.0), energy=1.6, rng_=7.0)
prop("Tunnel", "pipe_cluster", (TX1, 0, -124.0), rot=(0, FACE_W, 0), color=TCOL)
prop("Tunnel", "pipe_cluster", (TX0, 0, -146.0), rot=(0, FACE_E, 0), color=TCOL)
prop("Tunnel", "utility_box", (TX1 - 0.3, 0, -147.0), rot=(0, FACE_W, 0), color=TCOL, glow=hexc("39ff7a"))
prop("Tunnel", "trash_bags", (TX1 - 0.9, 0, -162.5), rot=(0, 10, 0), color=VIO)
prop("Tunnel", "chainlink_fence", (TX0 + 1.8, 0, -128.0), rot=(0, 70, 0), color=TCOL)
prop("Tunnel", "jersey_barrier", (TX0 + 2.5, 0, -150.0), rot=(0, 15, 0), color=hexc("b8a890"))
prop("Tunnel", "jersey_barrier", (TX1 - 2.2, 0, -156.0), rot=(0, -10, 0), color=hexc("b8a890"))

# =======================================================================================
# MK: THE MARKET MOUTH (the next area glowing ahead; the exit)
# =======================================================================================
# Facades around the mouth (market palette), the gate, stalls, lanterns.
row(40, 61.5, -205, -166, "z", PX, heights=(10, 16), col=MK_PINK, style="shop", accent=GOLD, lit=0.45,
    parent="Market")
row(70.5, 92, -205, -166, "z", NX, heights=(10, 16), col=MK_PINK, style="shop", accent=GOLD, lit=0.45,
    parent="Market")
box("Market", "TunnelFace", (51, 0, -165.8), (22.0, 9.0, 0.4), TCOL, panel=0.4)
box("Market", "TunnelFace", (81, 0, -165.8), (22.0, 9.0, 0.4), TCOL, panel=0.4)
box("Market", "TunnelFaceTop", (66, 5.0, -165.8), (8.4, 4.0, 0.4), TCOL, panel=0.4)
prop("Market", "torii_gate", (66, 0, -171.0), rot=(0, 0, 0), color=MK_PINK, glow=GOLD)
prop("Market", "neon_sign_box", (66, 4.0, -171.3), rot=(0, FACE_S, 0), color=GOLD, glow=GOLD, scale=1.4)
for (x, z, yaw) in ((62.5, -178, FACE_E), (69.5, -184, FACE_W), (62.5, -190, FACE_E), (69.5, -196, FACE_W)):
    prop("Market", "market_stall", (x, 0, z), rot=(0, yaw, 0), color=MK_PINK, glow=GOLD)
prop("Market", "noodle_cart", (66, 0, -186), rot=(0, 30, 0), color=GOLD, glow=GOLD)
for z in range(-172, -202, -5):
    prop("Market", "string_lights", (66, 4.6, z), rot=(0, 0, 0), color=GOLD, glow=GOLD, scale=2.0)
    omni("Market", (66, 3.6, z), GOLD if z % 10 else MK_PINK, 1.4, 10)
for (x, z) in ((63, -175), (69, -181), (63, -187), (69, -193)):
    prop("Market", "lantern", (x, 3.0, z), color=MK_PINK, glow=hexc("ff8a5a"))
# --- LIVED-IN PASS (readability grade test, docs/rendering.md section 4) -------------------
# Posters, hologram ads, string lights, laundry and dripping AC units. All under "LivedIn",
# which ReadabilityGrade removes when the game runs with `nograde` (old-look comparison).
POSTER_SH = S.ext_res("Shader", "res://shaders/poster.gdshader")
HOLO_SH = S.ext_res("Shader", "res://shaders/holo_ad.gdshader")
DRIP = S.ext_res("Script", "res://scripts/world/drip_fx.gd")
POSTER_MAT = S.sub_res("ShaderMaterial", {"shader": f'ExtResource("{POSTER_SH}")'})
HOLO_MAT = S.sub_res("ShaderMaterial", {"shader": f'ExtResource("{HOLO_SH}")'})
_quads = {}


def _quad(w, h):
    key = (round(w, 2), round(h, 2))
    if key not in _quads:
        _quads[key] = S.sub_res("QuadMesh", {"size": f"Vector2({w}, {h})"})
    return _quads[key]


def _col(c):
    return f"Color({c[0]:.3f}, {c[1]:.3f}, {c[2]:.3f}, 1)"


group("LivedIn")
group("Posters", "LivedIn")
group("Holo", "LivedIn")
group("Strings", "LivedIn")
group("Drips", "LivedIn")
POSTER_TINTS = [hexc("ff3d7a"), hexc("2fd0ff"), hexc("ffb347"), hexc("9b5cff"), hexc("3dffb0"), hexc("ff5a1a")]
_pr = random.Random(77)


def poster_cluster(wall_x, face, z, n=3, y=1.45, width=0.6):
    """n overlapping posters on a wall face. face: +1 = faces +X (west wall), -1 = faces -X."""
    for i in range(n):
        w = width * _pr.uniform(0.8, 1.2)
        h = w * _pr.uniform(1.3, 1.5)
        zz = z + (i - (n - 1) / 2) * width * 0.85 + _pr.uniform(-0.08, 0.08)
        yy = y + _pr.uniform(-0.15, 0.25)
        x = wall_x + face * (0.012 + 0.002 * i)
        S.node("Poster", "MeshInstance3D", parent="LivedIn/Posters", props={
            "transform": xf((x, yy, zz), (0, 90 * face, _pr.uniform(-4, 4))),
            "mesh": f'SubResource("{_quad(round(w, 2), round(h, 2))}")',
            "material_override": f'SubResource("{POSTER_MAT}")',
            "cast_shadow": 0,
            "instance_shader_parameters/seed": f"{_pr.uniform(0, 100):.2f}",
            "instance_shader_parameters/tint": _col(_pr.choice(POSTER_TINTS)),
        })


def holo(pos, yaw, w, h, tint, seed):
    S.node("HoloAd", "MeshInstance3D", parent="LivedIn/Holo", props={
        "transform": xf(pos, (0, yaw, 0)),
        "mesh": f'SubResource("{_quad(w, h)}")',
        "material_override": f'SubResource("{HOLO_MAT}")',
        "cast_shadow": 0,
        "instance_shader_parameters/seed": f"{seed:.1f}",
        "instance_shader_parameters/tint": _col(tint),
    })


def drip(pos, rate=3.0):
    S.node("Drip", "GPUParticles3D", parent="LivedIn/Drips", props={
        "transform": xf(pos), "script": f'ExtResource("{DRIP}")', "rate": rate})


# A: the narrow alley (west wall x -3 faces +X, east wall x 3 faces -X).
poster_cluster(-3.0, 1, -4.5, 3)
poster_cluster(3.0, -1, -10.5, 2)
poster_cluster(-3.0, 1, -20.0, 4, width=0.5)
poster_cluster(3.0, -1, -24.5, 3)
poster_cluster(-3.0, 1, -34.0, 2, width=0.7)
holo((2.55, 5.4, -19.5), -90, 1.0, 2.6, hexc("2fe6ff"), 3.0)
holo((-2.55, 4.2, -30.0), 90, 0.9, 1.8, hexc("ff3df2"), 8.0)
prop("LivedIn/Strings", "string_lights", (0, 5.8, -22.5), color=DIM_WALL, glow=hexc("ffc27a"), scale=1.5)
prop("LivedIn/Strings", "string_lights", (0, 6.3, -36.0), color=DIM_WALL, glow=hexc("ff7ad9"), scale=1.5)
prop("LivedIn/Strings", "laundry_line", (0, 7.6, -6.0), rot=(0, 90, 0), color=CYAN)
prop("LivedIn/Strings", "laundry_line", (0, 9.2, -27.0), rot=(0, 90, 0), color=MAG)
drip((-2.75, 3.25, -6.5), 3.0)
drip((-2.75, 6.65, -9.0), 2.0)
drip((2.75, 4.05, -13.0), 3.0)
# C: the fire-escape alley (x 28..34).
poster_cluster(28.0, 1, -60.0, 3)
poster_cluster(34.0, -1, -66.0, 3)
poster_cluster(28.0, 1, -76.0, 2)
holo((31.0, 6.0, -63.0), 0, 2.4, 1.0, hexc("ffb347"), 13.0)
prop("LivedIn/Strings", "string_lights", (31.0, 6.0, -70.0), color=DIM_WALL, glow=hexc("2fe6ff"), scale=1.5)
prop("LivedIn/Strings", "string_lights", (31.0, 6.4, -79.0), color=DIM_WALL, glow=hexc("ffc27a"), scale=1.5)

# Invisible wall a little past the exit (the next level takes over from here).
collider("MarketStop", "Market", (66, 2.0, -176.0), (8, 4, 0.5))

# =======================================================================================
# ENCOUNTERS
# =======================================================================================
def grunt(parent, name, pos, yaw, kind="gun", unaware=False, variant="grunt", drops="", color=ENEMY_ALLEY,
          accessories=None, pose=None):
    props = {"transform": xf(pos, (0, yaw, 0)), "faction_color": f"Color({fmt(color)}, 1)",
             "variant": f'"{variant}"', "weapon_kind": f'"{kind}"'}
    if unaware:
        props["unaware"] = "true"
    if drops:
        props["drops"] = f'"{drops}"'
    if pose:
        props["idle_pose"] = f'"{pose}"'
    if accessories is not None:
        props["accessories"] = "Array[String]([" + ", ".join(f'"{a}"' for a in accessories) + "])"
    return S.node(name, parent=parent, instance=GRUNT, props=props)


def squad(name, lines, speaker="THUG", flee=0.0):
    props = {"script": f'ExtResource("{SQUAD}")',
             "on_alert_lines": "Array[String]([" + ", ".join(f'"{l}"' for l in lines) + "])",
             "chatter_speaker": f'"{speaker}"'}
    if flee:
        props["flee_chance"] = flee
    return "Encounters/" + S.node(name, "Node3D", parent="Encounters", props=props)


def lines(*ls):
    return "Array[String]([" + ", ".join(f'"{l}"' for l in ls) + "])"


# 1. The smoker: alone, on the phone, side-on to the player. The claw tutorial.
SM = squad("SmokerSquad", ["...the hell? It's HIM-"])
grunt(SM, "Smoker", (2.1, 0, -26.5), 90, kind="pipe", unaware=True, accessories=["Beanie"])

# 2. Courtyard: two thugs warming their hands at the barrel, a gunman on the dock with the pistol.
CY = squad("CourtyardSquad", ["THUG|That's Rhett! Garett said he'd come crawling!", "THUG|He's got nothing! Get him!"])
grunt(CY, "BarrelThugA", (BARREL[0] - 1.3, 0, BARREL[2] + 0.75), -60, kind="pipe", unaware=True,
      accessories=["Hood"], pose="warm")
grunt(CY, "BarrelThugB", (BARREL[0] + 1.3, 0, BARREL[2] - 0.5), 70, kind="knife", unaware=True,
      accessories=["Cap"], pose="warm")
grunt(CY, "Gunman", (32.2, 1.0, -45.5), 90, kind="gun", unaware=True, drops="pistol", accessories=["Shades"],
      pose="guard")
marker("Waypoints", "PistolFallback", (31.5, 1.0, -44.0))

def spawn_door(enc, name, pos, yaw, width=1.6, walk_out=2.2, frame=DIM_WALL, leaf=hexc("6a5a8a")):
    """An inaccessible door enemies come out of (SpawnDoor): pos on the wall face at floor level,
    yaw so its local -Z points out of the wall. The leaf slides into the wall when it opens."""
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


def door_encounter(area, count, color, trigger_pos, trigger_size, doors, stagger=0.8, **kw):
    """One wave of `count` enemies that file out of `doors` [(name, pos, yaw, walk_out)] ahead of the
    player (route_forward -Z)."""
    extra = kw.pop("extra", {})
    extra.update({"stagger": stagger, "route_forward": "Vector3(0, 0, -1)", "min_ahead": 6.0,
                  "first_delay": 0.6})
    encounter(area, [count], color, trigger_pos, trigger_size, [], extra=extra, **kw)
    enc = f"Encounters/{area}Encounter"
    for name, pos, yaw, walk in doors:
        spawn_door(enc, name, pos, yaw, walk_out=walk)


# 3. Fire-escape alley: gunmen file out of the side doors and onto the balcony; armour shows up.
door_encounter("FireEscape", 5, ENEMY_ALLEY, (31, 1.5, -55.0), (6, 3, 3),
               [("DoorW1", (28.0, 0, -68.5), FACE_E, 2.0), ("DoorE1", (34.0, 0, -75.0), FACE_W, 2.0),
                ("DoorW2", (28.0, 0, -79.5), FACE_E, 2.0), ("BalconyDoor", (34.0, BAL_Y, -68.5), FACE_W, 1.0)],
               stagger=0.9, tiers={"grunt": 3, "armored": 1.2}, heavy_from=9,
               extra={"on_start_lines": lines("RADIO|He's out of the courtyard. Light up the fire escape!",
                                               "RADIO|That's Rhett? He looks like hell."),
                      "melee_chance": 0.25, "flee_chance": 0.25})

# 4. The street: gunmen pour out of the shopfronts on the far side and take the median.
STREET_DOORS = [(f"Shop{i + 1}", (x, 0, -111.0), FACE_S, 2.0) for i, x in enumerate((6, 24, 33, 43.5, 75, 88))]
door_encounter("Street", 6, ENEMY_STREET, (31, 1.5, -87.6), (6, 3, 2), STREET_DOORS, stagger=0.8,
               tiers={"grunt": 3, "armored": 1.5}, heavy_from=9,
               extra={"on_start_lines": lines("RADIO|Target's on Sixth! Don't let him cross!",
                                               "RADIO|Garett wants him breathing. Mostly."),
                      "flee_chance": 0.3})

# 5. The tunnel: an ambush out of the maintenance doors.
door_encounter("Tunnel", 6, ENEMY_ALLEY, (66, 1.5, -123.0), (8, 3, 2),
               [("AlcoveDoorW", (TX0 - 3.0, 0, -137.5), FACE_E, 2.6), ("AlcoveDoorE", (TX1 + 3.0, 0, -137.5), FACE_W, 2.6),
                ("ServiceDoorW", (TX0, 0, -152.0), FACE_E, 1.8), ("ServiceDoorE", (TX1, 0, -158.0), FACE_W, 1.8)],
               stagger=0.7, tiers={"grunt": 3, "armored": 1, "heavy": 0.6}, heavy_from=0, max_heavy=1,
               extra={"on_start_lines": lines("THUG|Last chance, Rhett! Walk away!", "THUG|Close the tunnel! Now!"),
                      "melee_chance": 0.4})

# =======================================================================================
# AMBIENCE ZONES + AREA BANNERS
# =======================================================================================
zone("Back Alley", MAG, -3, 12, -40, 20, ambience="amb_city", banner=True, height=10)
zone("Kitchen Court", FIRE_ORANGE, 12, 34, -52, -24, ambience="amb_city", banner=False, height=10)
zone("Sixth Arterial", SODIUM, X_W, X_E, -111, -86, ambience="amb_city", banner=True, height=10)
zone("Underpass Nine", TEAL, TX0 - 4, TX1 + 4, TZ0, TZ1, ambience="amb_servers", banner=True, height=TH)
zone("Night Market", GOLD, 40, 92, -205, -166, ambience="amb_market", banner=False, height=10)

# =======================================================================================
# MISSION
# =======================================================================================
wp = {
    "smoker": marker("Waypoints", "WpSmoker", (0, 1.6, -26)),
    "court": marker("Waypoints", "WpCourtyard", (22, 1.6, -40)),
    "pistol": marker("Waypoints", "WpPistol", (31.5, 2.2, -45)),
    "gate": marker("Waypoints", "WpGate", (31, 1.6, -85)),
    "tunnel": marker("Waypoints", "WpTunnel", (66, 1.6, -112)),
    "exit": marker("Waypoints", "WpMarket", (66, 1.6, -167)),
}
cp = [
    marker("Checkpoints", "CpStart", (0, 0, 1.5), 0),
    marker("Checkpoints", "CpCourtyard", (5.0, 0, -36.5), -90),
    marker("Checkpoints", "CpPistol", (14.0, 0, -36.5), -90),
    marker("Checkpoints", "CpFireEscape", (31, 0, -50.0), 0),
    marker("Checkpoints", "CpStreet", (31, 0, -84.0), 0),
    marker("Checkpoints", "CpTunnel", (66, 0, -113.0), 0),
    marker("Checkpoints", "CpTunnelEnd", (66, 0, -150.0), 0),
]
S.node("HasPistol", "Node", parent="Mission", props={
    "script": f'ExtResource("{HAS_WEAPON}")', "weapon": '"pistol"',
    "spawn_at": 'NodePath("../../Waypoints/PistolFallback")', "after": 'NodePath("../../Encounters/CourtyardSquad")'})
S.node("Director", "Node", parent="Mission", props={
    "script": f'ExtResource("{DIRECTOR}")', "mission_title": '"THE ALLEY"',
    "complete_subtitle": '"The Night Market is ahead"'})
steps = [  # (text, waypoint, encounter path, opens, condition)
    ("Follow her trail", "smoker", "Encounters/SmokerSquad", None, None),
    ("Get through the courtyard", "court", "Encounters/CourtyardSquad", None, None),
    ("Take the gunman's pistol", "pistol", None, None, "Mission/HasPistol"),
    ("Fight your way out of the alley", "gate", "Encounters/FireEscapeEncounter", "Doors/Gate", None),
    ("Get across the street", "tunnel", "Encounters/StreetEncounter", None, None),
    ("Push through the underpass", "exit", "Encounters/TunnelEncounter", None, None),
    ("Reach the Night Market", "exit", None, None, None),
]
for i, (text, w, enc, opens, cond) in enumerate(steps):
    props = {"script": f'ExtResource("{STEP}")', "text": f'"{text}"',
             "waypoint": f'NodePath("../../../Waypoints/{wp[w]}")',
             "checkpoint_spawn": f'NodePath("../../../Checkpoints/{cp[i]}")'}
    if enc:
        props["encounter"] = f'NodePath("../../../{enc}")'
    if opens:
        props["opens"] = f'NodePath("../../../{opens}")'
    if cond:
        props["condition"] = f'NodePath("../../../{cond}")'
    S.node(f"Step{i + 1}", "Node", parent="Mission/Director", props=props)

S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH)

Path("scenes/levels").mkdir(parents=True, exist_ok=True)
S.write("scenes/levels/alley_level.tscn")
print(f"wrote scenes/levels/alley_level.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings), "
      f"{neon_props.COUNT['props']} props")
