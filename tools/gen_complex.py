"""Generates scenes/missions/complex.tscn: the prologue government complex.

Run from the project root:  python3 tools/gen_complex.py
Layout, rooms and mission steps: docs/specs/09-prologue-complex.md.
Re-running overwrites the scene, so edit this file, not the .tscn.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import neon_gen  # noqa: E402

neon_gen.init(909)
from neon_gen import *  # noqa: E402,F401,F403
import neon_props  # noqa: E402
from neon_props import prop  # noqa: E402

DOOR_SCRIPT = S.ext_res("Script", "res://scripts/world/door.gd")
DIRECTOR = S.ext_res("Script", "res://scripts/missions/mission_director.gd")
STEP = S.ext_res("Script", "res://scripts/missions/mission_step.gd")
TARGET = S.ext_res("PackedScene", "res://scenes/enemies/target.tscn")
ELEVATOR = S.ext_res("Script", "res://scripts/world/elevator.gd")
ALT_FOG = S.ext_res("Script", "res://scripts/world/altitude_fog.gd")

WHITE = hexc("e6f2ff")
ICE = hexc("73d9ff")
STEEL = hexc("4073e6")
ALARM = hexc("ff2633")
GOLD = hexc("ffd98c")
ENEMY_SEC = hexc("ff7319")
ENEMY_ELITE = hexc("ffcc40")
GOV = [WHITE, ICE, STEEL]
TOP = 60.0  # executive level floor height (spec 09)

S.node("Complex", "Node3D", parent=None, groups=["navigation_source"])
group("Floors")
group("Ground")
group("Rooms")
group("Doors")
group("Waypoints")
group("Checkpoints")

# Ground + exterior. The skyline ring is wide and kept under the executive level (60 m), so
# the top floor looks down across the rooftops; a taller far ring stands on the horizon.
collider("Ground", "Ground", (-20, -0.5, -35), (170, 1, 270))
floor_plane("Plaza", -100, 60, -165, 95, STEEL, ICE, y=0.0, energy=0.25, cell=4.0)
floor_plane("City", -210, 160, -300, 230, hexc("9933ff"), hexc("1accff"), y=-0.06, energy=0.18, cell=10.0)
group("Skyline")
NEON = [hexc("ff26d9"), hexc("1accff"), hexc("9933ff"), hexc("ffd98c"), hexc("ff6fb5")]


def buildings_since(start, parent="Skyline"):
    """(pos, size) of the Bldg nodes written to `parent` since S.nodes[start] (ring() output)."""
    out = []
    for n in S.nodes[start:]:
        head = n.split("\n", 1)[0]
        if 'name="Bldg' not in head or f'parent="{parent}"' not in head:
            continue
        vals = dict(line.split(" = ", 1) for line in n.split("\n")[1:] if " = " in line)
        t = [float(v) for v in vals["transform"][len("Transform3D("):-1].split(",")]
        sz = [float(v) for v in vals["size"][len("Vector3("):-1].split(",")]
        out.append(((t[9], t[10], t[11]), tuple(sz)))
    return out


mark = len(S.nodes)
ring("Skyline", -100, 60, -165, 95, [hexc("ff26d9"), hexc("9933ff"), hexc("1accff")], (22, 52), depth=12, seg=(14, 24),
     style="tower", faces="in", ends=False, accent=hexc("ff6fb5"), lit=0.3)
# Rooftop neon on the inner ring: a glowing edge on every roof, signs on some, read from above
# (the executive level looks down on these roofs).
for (x, _, z), (sx, sy, sz) in buildings_since(mark):
    c = rng.choice(NEON)
    for dx, dz, ex, ez in ((0, sz / 2, sx, 0.1), (0, -sz / 2, sx, 0.1), (sx / 2, 0, 0.1, sz), (-sx / 2, 0, 0.1, sz)):
        box("Skyline", "RoofEdge", (x + dx, sy, z + dz), (ex, 0.1, ez), c, glow=True, collide=False)
    if rng.random() < 0.45:
        w = (sx if sx > sz else sz) * rng.uniform(0.35, 0.6)
        size = (w, rng.uniform(1.6, 3.0), 0.15) if sx > sz else (0.15, rng.uniform(1.6, 3.0), w)
        box("Skyline", "RoofSign", (x, sy + 0.4, z), size, rng.choice(NEON), glow=True, collide=False)
        box("Skyline", "RoofSignLeg", (x, sy, z), (0.2, 0.4, 0.2), STEEL, collide=False)
# Far skyline: tall towers on the horizon with lit window bands facing the complex and red
# beacons on top (plain batched boxes: the building kit stops drawing past 100 m).
cx, cz = -20.0, -35.0
for side, (a0, a1), fixed in (("n", (-200, 150), -290), ("s", (-200, 150), 220), ("w", (-268, 198), -200),
                              ("e", (-268, 198), 150)):
    p = a0
    while p < a1 - 8:
        w = min(rng.uniform(18, 34), a1 - p)
        d = rng.uniform(16, 26)
        h = rng.uniform(70, 170)
        mid = p + w / 2
        if side in "ns":
            pos = (mid, 0, fixed + (d / 2 if side == "n" else -d / 2))
            size = (w - 2.0, h, d)
        else:
            pos = (fixed + (d / 2 if side == "w" else -d / 2), 0, mid)
            size = (d, h, w - 2.0)
        t = (mid - a0) / (a1 - a0)
        box("Skyline", "Tower", pos, size, gradient([hexc("1accff"), hexc("9933ff"), hexc("ff26d9")], t), panel=0.25)
        # The face toward the complex: lit bands.
        face_off = {"n": (0, 0, d / 2 + 0.1), "s": (0, 0, -d / 2 - 0.1), "w": (d / 2 + 0.1, 0, 0),
                    "e": (-d / 2 - 0.1, 0, 0)}[side]
        bc = rng.choice(NEON)
        for k in range(rng.randint(3, 7)):
            by = rng.uniform(0.25, 0.95) * h
            bw = (w - 2.0) * rng.uniform(0.4, 0.85)
            bsize = (bw, rng.uniform(0.5, 1.4), 0.1) if side in "ns" else (0.1, rng.uniform(0.5, 1.4), bw)
            box("Skyline", "TowerBand", (pos[0] + face_off[0], by, pos[2] + face_off[2]), bsize,
                bc if rng.random() < 0.7 else rng.choice(NEON), glow=True, collide=False)
        box("Skyline", "Beacon", (pos[0], h, pos[2]), (0.8, 0.8, 0.8), ALARM, glow=True, collide=False)
        p += w


def door(name, x, z, width=4.0, axis_z=False, y=0.0):
    """Locked sliding door at a doorway (between two wall slabs)."""
    n = S.node(name, "Node3D", parent="Doors", props={
        "transform": xf((x, y, z)), "script": f'ExtResource("{DOOR_SCRIPT}")',
        "width": width, "axis_z": "true" if axis_z else "false"})
    size = (0.3, 3.2, width / 2) if axis_z else (width / 2, 3.2, 0.3)
    for leaf in ("LeafL", "LeafR"):
        box(f"Doors/{n}", leaf, (0, 0, 0), size, ALARM, panel=0.4, dynamic=True)
    # Alarm strip above the doorway.
    strip = (0.12, 0.12, width + 0.4) if axis_z else (width + 0.4, 0.12, 0.12)
    box("Doors", f"{name}Strip", (x, y + 3.25, z), strip, ALARM, glow=True, collide=False)
    return n


def marker(parent, name, pos, yaw=0.0):
    return S.node(name, "Marker3D", parent=parent, props={"transform": xf(pos, (0, yaw, 0))})


def sprop(parent, name, pos, rot=(0, 0, 0), scale=1.0, **kw):
    """prop() with a uniform scale (NeonProp compensates line thickness for it)."""
    n = prop(parent, name, pos, rot=rot, **kw)
    if scale != 1.0:
        m = basis_rows(*rot)
        vals = [v * scale for row in m for v in row] + list(pos)
        node = S.nodes[-1].split("\n")
        node[1] = "transform = Transform3D(" + ", ".join(f"{v:.6g}" for v in vals) + ")"
        S.nodes[-1] = "\n".join(node)
    return n


def jersey(parent, pos, yaw=0.0):
    box(parent, "Barrier", pos, (2.2, 0.9, 0.6), WHITE, rot=(0, yaw, 0), panel=0.3)


# --- A: checkpoint courtyard (outdoors) ----------------------------------------------
R = "Rooms"
A = group("Courtyard", R)
AP = f"{R}/{A}"
floor_plane("CourtyardFloor", -16, 16, 30, 62, WHITE, ICE, energy=0.55)
# The courtyard walls are the complex's facades: windows, pilasters, ledge, cornice (kit "wall").
shell(AP, -16, 16, 30, 62, 8.0, STEEL, door=("n", -2, 2), ceiling=False, trim="wall", accent=WHITE, lit=0.35,
      clear={"n": (-4.6, 4.6, 10.0)})
box(AP, "GuardBooth", (9, 0, 52), (3, 3, 3), WHITE, panel=0.6)
box(AP, "BoothWindow", (7.48, 1.2, 52), (0.04, 1.0, 2.2), ICE, glow=True, collide=False)
box(AP, "BoothRoof", (9, 3, 52), (3.6, 0.2, 3.6), STEEL)
for x, z, yaw in [(-8, 50, 10), (-3, 46, -15), (4, 44, 5), (10, 40, -20), (-11, 41, 25), (0, 39, 0), (-6, 36, -5), (7, 35, 15)]:
    jersey(AP, (x, 0, z), yaw)
# Vehicle barrier: a striped arm across the drive beside the booth (visual only).
box(AP, "BarrierPost", (7.1, 0, 56), (0.4, 1.1, 0.4), WHITE, panel=0.3)
for k in range(5):
    box(AP, "BarrierArm", (6.5 - k * 1.0 - 0.5, 0.95, 56), (1.0, 0.12, 0.12), ALARM if k % 2 else WHITE,
        glow=k % 2 == 1, collide=False)
for x in range(-14, 15, 3):
    prop(AP, "bollard", (x, 0, 33.2), color=ICE)
for x, yaw in ((-15.2, -90), (15.2, 90)):
    for z in (45.5, 54.5):
        prop(AP, "bench", (x, 0, z), rot=(0, yaw, 0), color=ICE)
for x in (-12, -9, 9, 12):
    box(AP, "FlagPole", (x, 0, 31.5), (0.14, 10, 0.14), WHITE)
    box(AP, "Flag", (x + 0.85, 8.2, 31.5), (1.6, 1.0, 0.03), WHITE if x < 0 else ICE, glow=True, collide=False)
for x in (-14, 14):
    for z in (40, 50, 58):
        prop(AP, "lamp_post", (x, 0, z), color=WHITE)
# Seal on the facade above the main door (outside face of the lobby's south wall).
for k in range(8):
    th = math.radians(k * 45)
    box(AP, "Seal", (2.2 * math.cos(th), 7.5 + 2.2 * math.sin(th), 30.65), (1.8, 0.14, 0.06), ICE,
        rot=(0, 0, k * 45 + 90 + 22.5), glow=True, collide=False)
box(AP, "SealStar", (0, 7.5, 30.65), (1.2, 1.2, 0.05), WHITE, rot=(0, 0, 45), glow=True, collide=False)
kit(AP, "Facade", (0, 8, 30.25), (40, 6, 0.5), STEEL, "wall", faces=PZ, accent=WHITE, lit=0.35, roof=False,
    clear=(-4.6, 4.6, 2.0))  # wall above the 8 m courtyard wall

# --- B: lobby atrium ----------------------------------------------------------------
B = group("Lobby", R)
BP = f"{R}/{B}"
floor_plane("LobbyFloor", -20, 20, 0, 30, WHITE, ICE, energy=0.6, surface="tile")
shell(BP, -20, 20, 0, 30, 12.0, STEEL, door=[("s", -2, 2), ("n", -2, 2)])
for x in (-7.5, -4.5, 4.5, 7.5):
    for dx in (-0.6, 0.6):
        box(BP, "ScannerPost", (x + dx, 0, 24), (0.2, 2.4, 0.8), WHITE)
    box(BP, "ScannerTop", (x, 2.4, 24), (1.4, 0.25, 0.8), ICE, glow=True, collide=False)
for a, b in [(-19.5, -8.3), (-3.7, -2.2), (2.2, 3.7), (8.3, 19.5)]:
    box(BP, "QueueRail", ((a + b) / 2, 0, 24), (b - a, 1.0, 0.08), ICE, thickness=0.012)
for x in (-2.03, 2.03):  # counters face the entrance (+Z); staff side and monitors to the north
    prop(BP, "reception_desk", (x, 0, 12), rot=(0, 180, 0), color=WHITE)
for x in (-5.2, 5.2):
    prop(BP, "planter", (x, 0, 12), color=ICE)
# Waiting areas under the mezzanines: two sofas facing across a coffee table, plants at the ends.
for sx in (-1, 1):
    for z in (5.5, 12.5):
        prop(BP, "sofa", (sx * 18.9, 0, z), rot=(0, sx * 90, 0), color=ICE)
        prop(BP, "sofa", (sx * 15.4, 0, z), rot=(0, -sx * 90, 0), color=ICE)
        prop(BP, "coffee_table", (sx * 17.15, 0, z), rot=(0, 90, 0), color=WHITE)
    for z in (2.0, 9.0, 16.0):
        prop(BP, "potted_plant", (sx * 19.1, 0, z), color=ICE, collide=False)
    prop(BP, "planter", (sx * 13.5, 0, 28.6), color=ICE)
# Vending machines against the west wall by the ramp, facing into the hall.
for z in (19.6, 20.6):
    prop(BP, "vending_machine", (-19.25, 0, z), rot=(0, -90, 0), color=ICE)
prop(BP, "water_cooler", (19.5, 0, 20.0), rot=(0, 90, 0), color=ICE)
for x in (-8, 8):
    for z in (4, 12, 20):
        box(BP, "Column", (x, 0, z), (1.2, 12, 1.2), WHITE, panel=0.5)
for sx in (-1, 1):
    x_mezz = sx * 16.0
    box(BP, "Mezzanine", (x_mezz, 4.7, 15), (8, 0.3, 28.6), STEEL, panel=0.4, surface="metal")
    box(BP, "MezzGlass", (sx * 12.0, 5.0, 8.5), (0.05, 0.9, 13), ICE, thickness=0.006)
    box(BP, "MezzRail", (sx * 12.0, 5.9, 8.5), (0.06, 0.06, 13), ICE, collide=False, thickness=0.01)
    # Ramp from the floor (z=27) up to a landing at the mezzanine edge (z=19).
    L = math.hypot(8, 5)
    # Origin is the slab's base centre, so pivot at the ramp's midpoint (z=23, y=2.5).
    box(BP, "Ramp", (sx * 10.25, 2.5 - 0.15, 23), (2.5, 0.3, L), WHITE, rot=(math.degrees(math.atan2(5, 8)), 0, 0),
        surface="metal")
    box(BP, "Landing", (sx * 10.5, 4.7, 18), (3.0, 0.3, 2.2), STEEL, surface="metal")
for k in range(8):
    th = math.radians(k * 45)
    box(BP, "BigSeal", (3.2 * math.cos(th), 7.5 + 3.2 * math.sin(th), 0.6), (2.6, 0.18, 0.06), ICE,
        rot=(0, 0, k * 45 + 90 + 22.5), glow=True, collide=False)
box(BP, "BigSealStar", (0, 7.5, 0.6), (1.8, 1.8, 0.05), WHITE, rot=(0, 0, 45), glow=True, collide=False)
for x in (-16, 16):
    box(BP, "Banner", (x, 6.5, 29.3), (2.2, 4.5, 0.05), ICE if x < 0 else WHITE, glow=True, collide=False)

# --- C: security corridor + guard office ------------------------------------------------
C = group("Security", R)
CP = f"{R}/{C}"
floor_plane("SecurityFloor", -3, 10, -24, 0, WHITE, STEEL, energy=0.6, cell=1.0, surface="tile")
shell(CP, -3, 3, -24, 0, 4.0, STEEL, door=[("s", -2, 2), ("n", -2, 2), ("e", -14, -10)])
shell(CP, 3, 10, -16, -8, 4.0, STEEL, door=("w", -14, -10))
for a, b in [(-2.5, -1.0), (1.0, 2.5)]:
    box(CP, "GlassPost", (a, 0, -12), (0.08, 3.0, 0.08), ICE, thickness=0.01)
    box(CP, "GlassPost", (b, 0, -12), (0.08, 3.0, 0.08), ICE, thickness=0.01)
    box(CP, "Glass", ((a + b) / 2, 0, -12), (b - a, 3.0, 0.04), ICE, thickness=0.006)
for x in (-0.9, 0.9):  # 1.55 m passage: wide enough for the navmesh agents
    box(CP, "Turnstile", (x, 0, -12), (0.2, 1.0, 0.9), WHITE)
box(CP, "TurnstileArm", (0, 0.9, -12), (1.5, 0.05, 0.05), ALARM, glow=True, collide=False)
# Guard desk: two desks along the window, guards sit on the east side watching the corridor.
for z in (-12.8, -11.2):
    prop(CP, "office_desk", (7.7, 0, z), rot=(0, -90, 0), color=WHITE)
    prop(CP, "office_chair", (8.6, 0, z), rot=(0, 90 + (12 if z < -12 else -10), 0), color=STEEL, collide=False)
for z in (-15.4, -14.9, -14.4, -9.6, -9.1, -8.6):
    prop(CP, "filing_cabinet", (9.4, 0, z), rot=(0, 90, 0), color=STEEL)
prop(CP, "water_cooler", (3.5, 0, -15.5), rot=(0, -90, 0), color=ICE)
for z in (-4, -20):
    box(CP, "CeilingLight", (0, 3.8, z), (1.4, 0.08, 0.3), WHITE, glow=True, collide=False)

# --- D: server hall --------------------------------------------------------------------
D = group("ServerHall", R)
DP = f"{R}/{D}"
floor_plane("ServerFloor", -18, 18, -52, -24, ICE, STEEL, energy=0.7, cell=1.0, surface="tile")
shell(DP, -18, 18, -52, -24, 5.0, STEEL, door=[("s", -2, 2), ("w", -46, -42)])
# Rack rows (9 m) along z: two runs of 7 racks with a 0.6 m service gap. Fronts face the
# cold aisles: the ±6 rows face the centre aisle, ±10 and ±14 face each other.
RACK_W = 0.6
for x in (-14, -10, -6, 6, 10, 14):
    face_neg_x = x in (6, -10, 14)  # front toward -X (rot 90) or +X (rot -90)
    col = ICE if abs(x) != 10 else STEEL
    for zc in (-32.5, -43.5):
        for run in (-1, 1):
            for k in range(7):
                z = zc + run * (0.3 + RACK_W * (k + 0.5))
                prop(DP, "server_rack", (x, 0, z), rot=(0, 90 if face_neg_x else -90, 0), color=col)
        # Cable trays hang from the ceiling over each run of racks.
        for dz in (-3.0, 0.0, 3.0):
            prop(DP, "cable_tray", (x, 5.0, zc + dz), rot=(0, 90, 0), color=STEEL)
for z in (-28, -38, -48):
    box(DP, "AisleLight", (0, 4.85, z), (4, 0.06, 0.4), ICE, glow=True, collide=False)
# Catwalks over the side aisles (walkway at 3.0 m, 2 m under the ceiling), each reached by a
# ramp: the west one from the south end (clear of the office door), the east one from the north.
CW = 3.0
for sx, (r0, r1), (c0, c1) in ((-1, (-25.0, -33.0), (-33.0, -51.5)), (1, (-51.5, -43.5), (-43.5, -24.5))):
    x = sx * 16.7
    box(DP, "Catwalk", (x, CW - 0.2, (c0 + c1) / 2), (1.6, 0.2, abs(c1 - c0)), STEEL, panel=0.5, surface="metal")
    L = math.hypot(CW, r1 - r0)
    pitch = math.degrees(math.atan2(CW, abs(r1 - r0))) * (1 if r1 < r0 else -1)
    box(DP, "CatwalkRamp", (x, CW / 2 - 0.1, (r0 + r1) / 2), (1.6, 0.2, L), STEEL, rot=(pitch, 0, 0),
        surface="metal")
    lo, hi = min(r0, r1, c0, c1), max(r0, r1, c0, c1)
    box(DP, "CatwalkRail", (sx * 15.9, CW + 1.0, (c0 + c1) / 2), (0.05, 0.05, abs(c1 - c0)), ICE, glow=True,
        collide=False)
    for z in range(int(math.ceil(min(c0, c1))) + 1, int(max(c0, c1)), 3):
        box(DP, "CatwalkPost", (sx * 15.9, CW, z), (0.05, 1.0, 0.05), STEEL, collide=False)
        box(DP, "CatwalkLight", (sx * 17.45, CW + 0.1, z), (0.04, 0.05, 0.9), ICE, glow=True, collide=False)

# --- E: office floor -------------------------------------------------------------------
E = group("Offices", R)
EP = f"{R}/{E}"
floor_plane("OfficeFloor", -52, -18, -52, -20, WHITE, ICE, energy=0.5, surface="tile")
shell(EP, -52, -18, -52, -20, 4.5, STEEL, door=[("e", -46, -42), ("n", -36, -32)])


def pod(parent, x, z):
    """Two rows of two desks facing a mid partition, an end partition, chairs."""
    for dx in (-0.83, 0.83):
        prop(parent, "cubicle_partition", (x + dx, 0, z), color=WHITE)
    prop(parent, "cubicle_partition", (x - 1.7, 0, z), rot=(0, 90, 0), color=WHITE)
    for side in (-1, 1):  # side -1: desks north of the partition, users sit to the north facing +Z
        for dx in (-0.8, 0.8):
            prop(parent, "office_desk", (x + dx, 0, z + side * 0.45), rot=(0, 0 if side < 0 else 180, 0), color=ICE)
            yaw = (180 if side < 0 else 0) + rng.uniform(-25, 25)
            prop(parent, "office_chair", (x + dx + rng.uniform(-0.1, 0.1), 0, z + side * 1.25), rot=(0, yaw, 0),
                 color=STEEL, collide=False)


# Pods leave the central aisle (door to F at x -36..-32) and a 3.8 m strip by the east door clear.
for x in (-46, -40, -30, -24):
    for z in (-44, -38, -32, -26):
        if (x, z) != (-24, -44):  # keep the lane from the east door clear
            pod(EP, x, z)
# Meeting room (west): a conference table with chairs; lounge (east): sofa, armchairs, coffee table.
box(EP, "MeetingGlass", (-45.25, 0, -46), (8.5, 3.0, 0.04), ICE, thickness=0.006)
box(EP, "MeetingTable", (-45.25, 0, -49), (4, 0.75, 1.6), WHITE)
box(EP, "MeetingTableTop", (-45.25, 0.75, -49), (3.6, 0.03, 1.2), ICE, glow=True, collide=False)
for x in (-46.6, -43.9):
    prop(EP, "office_chair", (x, 0, -47.8), rot=(0, 0, 0), color=STEEL, collide=False)
prop(EP, "office_chair", (-46.6, 0, -50.2), rot=(0, 180, 0), color=STEEL, collide=False)
prop(EP, "office_chair", (-43.9, 0, -50.2), rot=(0, 170, 0), color=STEEL, collide=False)
for x, yaw in ((-47.7, -90), (-42.8, 90)):
    prop(EP, "office_chair", (x, 0, -49), rot=(0, yaw, 0), color=STEEL, collide=False)
prop(EP, "potted_plant", (-51.2, 0, -51.2), color=ICE, collide=False)
box(EP, "LoungeGlass", (-23.5, 0, -46), (7.0, 3.0, 0.04), ICE, thickness=0.006)
prop(EP, "sofa", (-23.5, 0, -51.1), rot=(0, 180, 0), color=ICE)
prop(EP, "coffee_table", (-23.5, 0, -49.4), color=WHITE)
for x, yaw in ((-26.0, -90), (-21.0, 90)):
    prop(EP, "armchair", (x, 0, -49.4), rot=(0, yaw, 0), color=ICE)
prop(EP, "planter", (-19.2, 0, -51.0), color=ICE)
# Along the walls: printers, coolers, filing cabinets, plants.
prop(EP, "printer", (-50.5, 0, -20.7), color=STEEL)
prop(EP, "printer", (-49.6, 0, -20.7), color=STEEL)
prop(EP, "water_cooler", (-19.0, 0, -20.6), color=ICE)
prop(EP, "water_cooler", (-35.0, 0, -20.6), color=ICE)
for k in range(6):
    prop(EP, "filing_cabinet", (-48.2 + k * 0.5, 0, -20.6), color=STEEL)
    prop(EP, "filing_cabinet", (-51.4, 0, -36.2 - k * 0.5), rot=(0, -90, 0), color=STEEL)
for x, z in ((-37.0, -20.9), (-31.0, -20.9), (-36.8, -51.2), (-31.2, -51.2), (-51.2, -22.0), (-18.9, -40.6),
             (-21.5, -20.9)):
    prop(EP, "potted_plant", (x, 0, z), color=ICE, collide=False)
for x in (-46, -40, -30, -24):
    box(EP, "CeilingLight", (x, 4.35, -35), (0.4, 0.06, 18), WHITE, glow=True, collide=False)


# --- H: elevator lobby (the tower's ground floor) -----------------------------------------
# The glass shaft stands in the room (x -37..-31, z -66..-60); its cab doors face north, so
# the player walks round it. Above the lobby roof the shaft runs up the tower's south face.
SX, SZ = -34.0, -63.0  # shaft centre
H = group("ElevatorLobby", R)
HP = f"{R}/{H}"
floor_plane("ElevatorLobbyFloor", -52, -16, -72, -52, GOLD, WHITE, energy=0.5, surface="tile")
shell(HP, -52, -16, -72, -52, 6.0, STEEL, door=("s", -36, -32), ceiling=False, accent=GOLD)
for name, pos, size in (("Ceiling", (-44.5, 6, -62), (15, 0.4, 20)), ("Ceiling", (-23.5, 6, -62), (15, 0.4, 20)),
                        ("Ceiling", (SX, 6, -69), (6, 0.4, 6)), ("Ceiling", (SX, 6, -56), (6, 0.4, 8))):
    box(HP, name, pos, size, STEEL, panel=0.5)
for x in (-44, -24):
    for z in (-56, -68):
        box(HP, "Column", (x, 0, z), (1.0, 6, 1.0), WHITE, panel=0.5)
        box(HP, "ColumnBand", (x, 2.6, z), (1.06, 0.08, 1.06), GOLD, glow=True, collide=False)
for x, ry in ((-47.5, 180), (-20.5, 180)):  # reception counters either side of the door, facing in
    prop(HP, "reception_desk", (x - 1.02, 0, -56.5), rot=(0, ry, 0), color=GOLD)
    prop(HP, "reception_desk", (x + 1.02, 0, -56.5), rot=(0, ry, 0), color=GOLD)
for sx in (-1, 1):
    xw = SX + sx * 16.9  # benches and plants along the side walls
    for z in (-60.0, -64.0):
        prop(HP, "bench", (xw, 0, z), rot=(0, sx * 90, 0), color=WHITE)
    for z in (-53.2, -70.8):
        prop(HP, "planter", (xw, 0, z), color=GOLD)
    prop(HP, "potted_plant", (SX + sx * 5.0, 0, -70.9), color=GOLD, collide=False)
    box(HP, "WallGlow", (SX + sx * 17.45, 3.6, -62), (0.04, 0.06, 18), GOLD, glow=True, collide=False)
for x in (-46, -22):
    box(HP, "CeilingLight", (x, 5.85, -62), (0.4, 0.06, 16), WHITE, glow=True, collide=False)
# Floor guide strip from the door round the shaft to the cab.
box(HP, "Guide", (SX, 0, -57), (1.2, 0.02, 5.6), ICE, glow=True, collide=False, thickness=0.01)

# --- The shaft and the tower ----------------------------------------------------------
T = group("Tower", R)
TP = f"{R}/{T}"
SHAFT_TOP = TOP + 7.5
# Columns stand off the cab so their light bars stream past outside the glass on the ride.
SC = 3.25
for x in (SX - SC, SX + SC):
    for z in (SZ - SC, SZ + SC):
        box(TP, "ShaftColumn", (x, 0, z), (0.3, SHAFT_TOP, 0.3), STEEL, panel=0.4, collide=False)
        for k in range(1, int(SHAFT_TOP / 2.5)):
            box(TP, "ShaftLight", (x, k * 2.5, z), (0.5, 0.08, 0.5), GOLD if k % 6 == 0 else ICE, glow=True,
                collide=False)
for y in range(12, int(SHAFT_TOP), 12):  # frame rings on the open sides
    box(TP, "ShaftBeam", (SX, y, SZ + SC), (2 * SC, 0.18, 0.18), STEEL, collide=False)
    for x in (SX - SC, SX + SC):
        box(TP, "ShaftBeam", (x, y, SZ), (0.18, 0.18, 2 * SC), STEEL, collide=False)
box(TP, "ShaftCap", (SX, SHAFT_TOP, SZ), (7.2, 0.5, 7.2), STEEL, panel=0.4, collide=False)
box(TP, "ShaftCapGlow", (SX, SHAFT_TOP - 0.05, SZ), (7.3, 0.06, 7.3), GOLD, glow=True, collide=False)
# Ground level: keep everyone out from under/behind the cab.
collider("ShaftGuardS", TP, (SX, 2.5, SZ + 3.05), (6.4, 5, 0.1))
collider("ShaftGuardE", TP, (SX + 3.05, 2.5, SZ), (0.1, 5, 6.4))
collider("ShaftGuardW", TP, (SX - 3.05, 2.5, SZ), (0.1, 5, 6.4))
# Landing frames (ground: freestanding portal; top: in the sky lobby's south wall).
for y in (0.0, TOP):
    for sx in (-1, 1):
        box(TP, "LandingPost", (SX + sx * 2.1, y, SZ - 3.25), (1.8, 3.2, 0.3), STEEL, panel=0.4)
    box(TP, "LandingHeader", (SX, y + 2.6, SZ - 3.25), (2.4, 0.6, 0.3), STEEL)
    box(TP, "LandingGlow", (SX, y + 3.0, SZ - 3.42), (2.6, 0.06, 0.04), GOLD, glow=True, collide=False)
collider("TopSill", TP, (SX, TOP - 0.15, SZ - 2.85), (2.6, 0.3, 0.3))
# The tower: a dressed block from the ground to the executive level, plus a front slab over
# the lobby behind the shaft (its face is kept clear of kit pieces around the shaft).
kit(TP, "TowerBody", (SX, 0, -98), (36, TOP, 52), STEEL, "tower", faces=NZ | PX | NX, accent=GOLD, lit=0.35,
    roof=False)
kit(TP, "TowerFront", (SX, 6, -69), (36, TOP - 6, 6), STEEL, "tower", faces=PZ, accent=GOLD, lit=0.35,
    roof=False, clear=(-3.6, 3.6, TOP))
for y in (TOP - 0.6, TOP + 6.4):  # gold bands where the executive level sits on the tower
    for z0, z1 in ((-124, -66),):
        for x in (-52.05, -15.95):
            box(TP, "CrownBand", (x, y, (z0 + z1) / 2), (0.08, 0.1, z1 - z0), GOLD, glow=True, collide=False)

# --- The elevator --------------------------------------------------------------------
ride_lines = ["RADIO|He's in the elevator. He's coming up.",
              "RADIO|Command, we need more men on sixteen!",
              "COMMAND|Everyone we have IS on sixteen."]
S.node("Elevator", "Node3D", parent=".", props={
    "transform": xf((SX, 0, SZ)), "script": f'ExtResource("{ELEVATOR}")',
    "floors": f"PackedFloat32Array(0, {TOP:g})", "door_width": 2.4,
    "ride_lines": "Array[String]([" + ", ".join(f'"{l}"' for l in ride_lines) + "])"})
S.node("Cab", "AnimatableBody3D", parent="Elevator", groups=["dynamic"],
       props={"metadata/surface": '"metal"'})
CAB = "Elevator/Cab"


def shape(parent, name, center, size):
    sh = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt(size)})"})
    S.node(name, "CollisionShape3D", parent=parent, props={"transform": xf(center), "shape": f'SubResource("{sh}")'})


def cbox(name, pos, size, color, **kw):
    box(CAB, name, pos, size, color, collide=False, dynamic=True, **kw)


h = 2.7  # cab half width
shape(CAB, "FloorShape", (0, -0.15, 0), (5.4, 0.3, 5.4))
shape(CAB, "RoofShape", (0, 3.1, 0), (5.4, 0.2, 5.4))
shape(CAB, "GlassS", (0, 1.5, h - 0.05), (5.4, 3.0, 0.1))
shape(CAB, "GlassE", (h - 0.05, 1.5, 0), (0.1, 3.0, 5.4))
shape(CAB, "GlassW", (-h + 0.05, 1.5, 0), (0.1, 3.0, 5.4))
for sx in (-1, 1):
    shape(CAB, "PanelN", (sx * 1.95, 1.5, -h + 0.05), (1.5, 3.0, 0.1))
shape(CAB, "HeaderN", (0, 2.8, -h + 0.05), (2.4, 0.4, 0.1))
cbox("CabFloor", (0, -0.15, 0), (5.4, 0.15, 5.4), STEEL, panel=0.5)
cbox("CabRoof", (0, 3.0, 0), (5.4, 0.15, 5.4), STEEL, panel=0.3)
for sx in (-1, 1):
    for sz in (-1, 1):
        cbox("CabPost", (sx * (h - 0.06), 0, sz * (h - 0.06)), (0.12, 3.0, 0.12), STEEL)
for y, col, glow, t in ((0.0, STEEL, False, 0.08), (1.0, ICE, True, 0.035), (2.9, STEEL, False, 0.08)):
    cbox("CabRail", (0, y, h - 0.06), (5.3, t, t), col, glow=glow)
    for sx in (-1, 1):
        cbox("CabRail", (sx * (h - 0.06), y, 0), (t, t, 5.3), col, glow=glow)
cbox("CabMullion", (0, 0, h - 0.06), (0.04, 3.0, 0.04), STEEL)
for sx in (-1, 1):
    cbox("CabMullion", (sx * (h - 0.06), 0, 0), (0.04, 3.0, 0.04), STEEL)
    cbox("CabPanel", (sx * 1.95, 0, -h + 0.05), (1.5, 3.0, 0.1), STEEL, panel=0.4)
cbox("CabHeader", (0, 2.6, -h + 0.05), (2.4, 0.4, 0.1), STEEL)
for sz in (-1, 1):
    cbox("CabLight", (0, 2.95, sz * 2.0), (4.4, 0.03, 0.08), ICE, glow=True)
cbox("CabTrim", (0, 0.0, h - 0.2), (5.0, 0.02, 0.05), GOLD, glow=True)
# Doors: visual leaves + their collision shapes slide together (names DoorL*/DoorR*).
for sx, side in ((-1, "L"), (1, "R")):
    cbox(f"Door{side}", (sx * 0.6, 0, -h + 0.15), (1.2, 2.6, 0.08), ALARM, panel=0.3)
    shape(CAB, f"Door{side}Shape", (sx * 0.6, 1.3, -h + 0.15), (1.2, 2.6, 0.08))
# Floor indicator: a row of pips above the doors that fills as the cab climbs.
for i in range(8):
    cbox(f"Pip{i}", (-0.84 + i * 0.24, 2.72, -h + 0.22), (0.16, 0.08, 0.03), STEEL, glow=True)
zone_n = S.node("RideZone", "Area3D", parent=CAB, props={"transform": xf((0, 1.2, 0))})
shape(f"{CAB}/{zone_n}", "Shape", (0, 0, 0), (4.6, 2.2, 4.4))
for i, y in enumerate((0.0, TOP)):
    ln = S.node(f"Landing{i}", "Node3D", parent="Elevator", props={"transform": xf((0, y, -3.25))})
    for sx, side in ((-1, "L"), (1, "R")):
        box(f"Elevator/{ln}", f"Leaf{side}", (sx * 0.6, 0, 0), (1.2, 2.6, 0.12), ALARM, panel=0.3, dynamic=True)

# --- U: sky lobby (executive level) -------------------------------------------------------
U = group("SkyLobby", R)
UP = f"{R}/{U}"
floor_plane("SkyLobbyFloor", -52, -16, -84, -66, GOLD, WHITE, y=TOP + 0.004, energy=0.5, surface="wood")
shell(UP, -52, -16, -84, -66, 6.0, STEEL, door=[("s", SX - 1.2, SX + 1.2), ("n", -36, -32)], glass_side="we",
      y0=TOP, accent=GOLD)
box(UP, "ExecDesk", (SX, TOP, -76.5), (5.0, 1.0, 1.2), WHITE, panel=0.3)
box(UP, "ExecDeskTop", (SX, TOP + 1.0, -76.5), (5.2, 0.05, 1.4), GOLD, panel=0.3, collide=False)
box(UP, "ExecDeskTrim", (SX, TOP + 0.6, -75.85), (5.0, 0.04, 0.04), GOLD, glow=True, collide=False)
for sx in (-1, 1):
    xg = SX + sx * 12.8  # lounges facing the glass, looking out over the city
    for z in (-70.0, -79.5):
        prop(UP, "sofa", (xg, TOP, z), rot=(0, -sx * 90, 0), color=WHITE)
        prop(UP, "coffee_table", (xg + sx * 1.9, TOP, z), rot=(0, 90, 0), color=GOLD)
    for z in (-67.2, -82.8):
        prop(UP, "planter", (SX + sx * 9.0, TOP, z), color=GOLD)
    box(UP, "Column", (SX + sx * 8.0, TOP, -72.5), (1.0, 6.0, 1.0), WHITE, panel=0.5)
    box(UP, "ColumnBand", (SX + sx * 8.0, TOP + 2.6, -72.5), (1.06, 0.08, 1.06), GOLD, glow=True, collide=False)
    box(UP, "CeilingLight", (SX + sx * 8.0, TOP + 5.85, -75), (0.4, 0.06, 15), WHITE, glow=True, collide=False)
for k in range(8):  # the gold seal over the corridor door
    th = math.radians(k * 45)
    box(UP, "Seal", (SX + 1.6 * math.cos(th), TOP + 4.6 + 1.0 * math.sin(th), -83.45), (1.1, 0.1, 0.05), GOLD,
        rot=(0, 0, k * 45 + 90 + 22.5), glow=True, collide=False)
box(UP, "SealStar", (SX, TOP + 4.6, -83.45), (0.8, 0.8, 0.04), WHITE, rot=(0, 0, 45), glow=True, collide=False)

# --- F: executive corridor -----------------------------------------------------------------
F = group("Executive", R)
FP = f"{R}/{F}"
floor_plane("ExecFloor", -38, -30, -100, -84, GOLD, WHITE, y=TOP + 0.004, energy=0.5, cell=1.0, surface="wood")
shell(FP, -38, -30, -100, -84, 5.0, STEEL, door=[("s", -36, -32), ("n", -36, -32)], y0=TOP, accent=GOLD)
box(FP, "Runner", (SX, TOP, -92), (2.2, 0.02, 15), GOLD, collide=False)
for z in (-97.0, -93.5, -90.0, -86.5):
    for x, ry in ((-37.45, 90), (-30.55, -90)):
        box(FP, "Portrait", (x, TOP + 1.6, z), (1.2, 1.6, 0.05), GOLD, rot=(0, ry, 0), collide=False)
        box(FP, "PortraitLight", (x + (0.15 if x < SX else -0.15), TOP + 3.4, z), (0.05, 0.06, 0.8), WHITE,
            glow=True, collide=False)
for z in (-95.2, -88.3):
    prop(FP, "bench", (-37.4, TOP, z), rot=(0, -90, 0), color=WHITE)
    prop(FP, "potted_plant", (-30.8, TOP, z), color=GOLD)
for x in (-37.3, -30.7):
    prop(FP, "potted_plant", (x, TOP, -99.2), color=GOLD, collide=False)

# --- G: target office (top floor, glass on three sides) -------------------------------------
G = group("Office", R)
GP = f"{R}/{G}"
floor_plane("TargetFloor", -52, -16, -124, -100, GOLD, WHITE, y=TOP + 0.004, energy=0.45, surface="wood")
shell(GP, -52, -16, -124, -100, 6.0, STEEL, door=("s", -36, -32), glass_side="nwe", y0=TOP, accent=GOLD)
# His desk faces the door, the city behind him through the north glass.
DZ = -116.5
box(GP, "Desk", (SX, TOP, DZ), (4.4, 0.8, 1.8), WHITE, panel=0.3)
box(GP, "DeskTop", (SX, TOP + 0.8, DZ), (4.6, 0.06, 2.0), GOLD, panel=0.3, collide=False)
box(GP, "DeskTrim", (SX, TOP + 0.83, DZ + 1.0), (4.6, 0.03, 0.04), GOLD, glow=True, collide=False)
box(GP, "DeskLamp", (SX - 1.7, TOP + 0.86, DZ - 0.5), (0.16, 0.4, 0.16), GOLD, glow=True, collide=False)
box(GP, "DeskScreen", (SX + 1.5, TOP + 0.9, DZ - 0.7), (0.7, 0.42, 0.03), WHITE, rot=(0, 200, 0), collide=False)
sprop(GP, "office_chair", (SX, TOP, DZ - 2.2), rot=(0, 180, 0), scale=1.05, color=STEEL, collide=False)
for x in (SX - 4.5, SX + 4.5):
    box(GP, "FlagPole", (x, TOP, DZ - 3.0), (0.1, 3.2, 0.1), GOLD)
    box(GP, "Flag", (x + 0.45, TOP + 2.1, DZ - 3.0), (0.8, 1.0, 0.03), WHITE if x < SX else ICE, panel=0.6,
        collide=False)
# Bookshelves on the south wall either side of the door.
for x in (-45.0, -23.0):
    box(GP, "Bookshelf", (x, TOP, -100.9), (9, 3.2, 0.8), STEEL, panel=0.3)
    for y in (0.6, 1.4, 2.2):
        box(GP, "Books", (x, TOP + y, -101.35), (8, 0.4, 0.06), GOLD, collide=False, thickness=0.006)
# Lounge by the west glass, a meeting table by the east glass.
prop(GP, "sofa", (-50.0, TOP, -111), rot=(0, -90, 0), color=WHITE)
prop(GP, "coffee_table", (-47.8, TOP, -111), rot=(0, 90, 0), color=GOLD)
prop(GP, "armchair", (-47.8, TOP, -108.6), rot=(0, 0, 0), color=WHITE)
prop(GP, "armchair", (-47.8, TOP, -113.4), rot=(0, 180, 0), color=WHITE)
box(GP, "MeetingTable", (-20.5, TOP, -111), (1.6, 0.75, 4.0), WHITE)
box(GP, "MeetingTableTop", (-20.5, TOP + 0.75, -111), (1.2, 0.03, 3.6), GOLD, glow=True, collide=False)
for z in (-112.4, -111.0, -109.6):
    prop(GP, "office_chair", (-21.8, TOP, z), rot=(0, -90, 0), color=STEEL, collide=False)
for x, z in ((-50.9, -101.4), (-17.1, -101.4), (-50.9, -122.9), (-17.1, -122.9)):
    prop(GP, "planter", (x, TOP, z), color=GOLD)
for dx, dz, sx, sz in [(0, -2.5, 8, 0.06), (0, 2.5, 8, 0.06), (-4, 0, 0.06, 5), (4, 0, 0.06, 5)]:
    box(GP, "Rug", (SX + dx, TOP, -109 + dz), (sx, 0.02, sz), GOLD, glow=True, collide=False)
for x in (-44, -24):
    box(GP, "CeilingLight", (x, TOP + 5.85, -110), (0.15, 0.05, 12), GOLD, glow=True, collide=False)
S.node("Target", parent=GP, instance=TARGET, props={"transform": xf((SX, TOP, DZ - 2.1), (0, 180, 0))})
# Balcony beyond the north glass (visual): slab, rail, planters.
box(GP, "Balcony", (SX, TOP - 0.3, -125.6), (22, 0.3, 3.2), WHITE, panel=0.3)
box(GP, "BalconyEdge", (SX, TOP - 0.05, -127.2), (22, 0.05, 0.05), GOLD, glow=True, collide=False)
box(GP, "BalconyRail", (SX, TOP + 1.05, -127.1), (22, 0.04, 0.04), GOLD, glow=True, collide=False)
for x in range(-44, -23, 2):
    box(GP, "BalconyPost", (x, TOP, -127.1), (0.04, 1.05, 0.04), WHITE, collide=False)
for x in (-43.5, -24.5):
    prop(GP, "planter", (x, TOP, -125.2), color=GOLD)

# --- Doors -------------------------------------------------------------------------------
door("DoorA", 0, 30)
door("DoorB", 0, 0)
door("DoorC", 0, -24)
door("DoorD", -18, -44, axis_z=True)
door("DoorE", -34, -52)
door("DoorF", -34, -84, y=TOP)
door("DoorG", -34, -100, y=TOP)

# --- Encounters ----------------------------------------------------------------------------
# More, bigger waves than the first pass: Rhett is at full power. Ramp: plain grunts at the
# checkpoint, armour from the lobby, heavies from the server hall, gold elites upstairs.
# Chatter is subtitled when an encounter starts; plain grunts may break and run (flee_chance).


def fear(lines, flee=0.0, speaker="RADIO"):
    out = {"on_start_lines": "Array[String]([" + ", ".join(f'"{l}"' for l in lines) + "])"}
    if speaker != "RADIO":
        out["chatter_speaker"] = f'"{speaker}"'
    if flee:
        out["flee_chance"] = flee
    return out


group("Encounters")
encounter("Courtyard", [4, 5], ENEMY_SEC, (0, 1.5, 52), (30, 3, 6),
          [(-10, 0, 37), (10, 0, 37), (0, 0, 36.5), (-12.5, 0, 45), (12.5, 0, 45), (12.5, 0, 50.5), (-12.5, 0, 55)],
          tiers={"grunt": 1},
          extra=fear(["GATE|Hold it right there- wait. Is that...?", "GATE|It's him. They said he retired!"],
                     flee=0.35))
encounter("Lobby", [4, 5, 5], ENEMY_SEC, (0, 1.5, 26.5), (12, 3, 4),
          [(-16, 5, 10), (16, 5, 20), (-16, 5, 22), (16, 5, 8), (-6, 0, 6), (6, 0, 6), (0, 0, 3), (-10.5, 0, 8),
           (10.5, 0, 16)],
          tiers={"grunt": 3, "armored": 1.5},
          extra=fear(["Lock the lobby! Mezzanines, light him up!", "Command, he's inside. He's INSIDE!"],
                     flee=0.35))
encounter("Security", [3, 4], ENEMY_SEC, (0, 1.5, -4), (5, 3, 3),
          [(0, 0, -20), (-1.5, 0, -17), (6.5, 0, -12), (1.5, 0, -21.5), (5.0, 0, -9.5)],
          tiers={"grunt": 1, "armored": 1},
          extra=fear(["Hold the line! HOLD THE-"], flee=0.3))
encounter("ServerHall", [4, 5, 6], ENEMY_SEC, (0, 1.5, -27), (6, 3, 3),
          [(-12, 0, -38), (12, 0, -38), (0, 0, -48), (-16, 0, -48), (16, 0, -30), (-4, 0, -38),
           (-16.7, CW, -40), (-16.7, CW, -48), (16.7, CW, -32), (16.7, CW, -38)],
          tiers={"grunt": 2, "armored": 2, "heavy": 1}, heavy_from=1, max_heavy=2,
          extra=fear(["Heavies to the server hall! Nobody touches the racks!",
                      "Command, we need more men on the ground floor!"], flee=0.25))
encounter("Offices", [5, 6], ENEMY_SEC, (-21, 1.5, -44), (3, 3, 4),
          [(-43, 0, -29), (-27, 0, -23), (-49, 0, -35), (-27, 0, -41), (-34, 0, -35), (-45, 0, -50.8),
           (-41, 0, -21.6), (-19.6, 0, -30)],
          tiers={"grunt": 2, "armored": 2, "heavy": 1}, heavy_from=1, max_heavy=1,
          extra=fear(["Code black on the office floor! Get the staff out!",
                      "That's Rhett. THE Rhett. Somebody tell me that's not Rhett."], flee=0.35))
encounter("ElevatorLobby", [4, 5], ENEMY_SEC, (SX, 1.5, -54.5), (5, 3, 3),
          [(-46, 0, -69), (-22, 0, -69), (SX, 0, -70), (-48, 0, -60), (-20, 0, -60), (-41, 0, -53.5),
           (-27, 0, -53.5)],
          tiers={"grunt": 1, "armored": 2, "heavy": 1}, heavy_from=0, max_heavy=2,
          extra=fear(["Lock down the elevator! Nobody goes up!",
                      "He's cutting through everyone. Command, send everything!"], flee=0.3))
encounter("SkyLobby", [4, 5], ENEMY_ELITE, (SX, TOP + 1.5, -68.2), (6, 3, 2.5),
          [(-48, TOP, -81), (-20, TOP, -81), (-47, TOP, -72), (-21, TOP, -72), (SX, TOP, -81.5), (-40, TOP, -78),
           (-28, TOP, -78)],
          health=90.0, tiers={"armored": 2, "heavy": 1}, heavy_from=0, max_heavy=2,
          extra=fear(["EXEC DETAIL|Doors opening- it's him! Weapons free!",
                      "EXEC DETAIL|Nobody gets past this floor. Nobody!"], speaker="EXEC DETAIL"))
encounter("Executive", [3, 4], ENEMY_ELITE, (SX, TOP + 1.5, -86), (6, 3, 3),
          [(SX, TOP, -98.5), (-36.2, TOP, -96.5), (-31.8, TOP, -94.5), (SX, TOP, -92.5)],
          health=90.0, tiers={"armored": 1, "heavy": 1}, heavy_from=0, max_heavy=1,
          extra=fear(["EXEC DETAIL|Sir, lock your door. He's here.", "EXEC DETAIL|...Sir? SIR?"],
                     speaker="EXEC DETAIL"))

# --- Ambience zones (spec 18): silent, no banner; the scene default is amb_complex (Main). ---
group("Zones")
zone("Server Hall", ICE, -18, 18, -52, -24, ambience="amb_servers", banner=False, height=5.0)
zone("Office Floor", WHITE, -52, -18, -52, -20, ambience="amb_office", banner=False, height=4.5)
zone("Elevator Lobby", GOLD, -52, -16, -72, -52, ambience="amb_office", banner=False, height=6.0)
zone("Elevator", ICE, SX - 3, SX + 3, SZ - 3, SZ + 3, ambience="amb_complex", banner=False, height=SHAFT_TOP)
zone("Sky Lobby", GOLD, -52, -16, -84, -66, ambience="amb_office", banner=False, y0=TOP, height=6.0)
zone("Executive", GOLD, -38, -30, -100, -84, ambience="amb_office", banner=False, y0=TOP, height=5.0)
zone("Target Office", GOLD, -52, -16, -124, -100, ambience="amb_office", banner=False, y0=TOP, height=6.0)

# --- Mission -------------------------------------------------------------------------------
waypoints = {
    "A": marker("Waypoints", "WpDoorA", (0, 1.6, 30)),
    "B": marker("Waypoints", "WpDoorB", (0, 1.6, 0)),
    "C": marker("Waypoints", "WpDoorC", (0, 1.6, -24)),
    "D": marker("Waypoints", "WpDoorD", (-18, 1.6, -44)),
    "E": marker("Waypoints", "WpDoorE", (-34, 1.6, -52)),
    "H": marker("Waypoints", "WpElevatorDoors", (SX, 1.6, SZ - 3.6)),
    "L": marker("Waypoints", "WpTopLanding", (SX, TOP + 1.6, SZ - 4.5)),
    "F": marker("Waypoints", "WpDoorF", (SX, TOP + 1.6, -84)),
    "X": marker("Waypoints", "WpDoorG", (SX, TOP + 1.6, -100)),
    "G": marker("Waypoints", "WpTarget", (SX, TOP + 1.3, DZ - 2.1)),
}
spawns = [
    marker("Checkpoints", "CpCourtyard", (0, 0, 58)),
    marker("Checkpoints", "CpLobby", (0, 0, 27.5)),
    marker("Checkpoints", "CpSecurity", (0, 0, -2)),
    marker("Checkpoints", "CpServer", (0, 0, -26.5)),
    marker("Checkpoints", "CpOffices", (-20.5, 0, -44), yaw=90),
    marker("Checkpoints", "CpElevatorLobby", (SX, 0, -54.5)),
    marker("Checkpoints", "CpRide", (SX, 0, SZ - 5.5), yaw=180),
    marker("Checkpoints", "CpSkyLobby", (SX, TOP, -68.5)),
    marker("Checkpoints", "CpExecutive", (SX, TOP, -86.5)),
    marker("Checkpoints", "CpOffice", (SX, TOP, -102)),
]
S.node("Mission", "Node", parent=".", props={"script": f'ExtResource("{DIRECTOR}")',
                                             "mission_title": '"THE LAST JOB"',
                                             "complete_subtitle": '"Mission complete"'})
steps = [  # (text, waypoint, encounter, opens, target, condition)
    ("Breach the checkpoint", "A", "Courtyard", "Doors/DoorA", None, None),
    ("Get inside", "B", "Lobby", "Doors/DoorB", None, None),
    ("Push through security", "C", "Security", "Doors/DoorC", None, None),
    ("Cross the server hall", "D", "ServerHall", "Doors/DoorD", None, None),
    ("Clear the office floor", "E", "Offices", "Doors/DoorE", None, None),
    ("Secure the elevator lobby", "H", "ElevatorLobby", "Elevator", None, None),
    ("Take the elevator up", "L", None, None, None, "Elevator"),
    ("Clear the sky lobby", "F", "SkyLobby", "Doors/DoorF", None, None),
    ("Take the executive corridor", "X", "Executive", "Doors/DoorG", None, None),
    ("Eliminate the target", "G", None, None, "Rooms/Office/Target", None),
]
for i, (text, wp, enc, opens, target, cond) in enumerate(steps):
    props = {"script": f'ExtResource("{STEP}")', "text": f'"{text}"',
             "waypoint": f'NodePath("../../Waypoints/{waypoints[wp]}")',
             "checkpoint_spawn": f'NodePath("../../Checkpoints/{spawns[i]}")'}
    if enc:
        props["encounter"] = f'NodePath("../../Encounters/{enc}Encounter")'
    if opens:
        props["opens"] = f'NodePath("../../{opens}")'
    if target:
        props["target"] = f'NodePath("../../{target}")'
    if cond:
        props["condition"] = f'NodePath("../../{cond}")'
    S.node(f"Step{i + 1}", "Node", parent="Mission", props=props)

S.node("AltitudeFog", "Node", parent=".", props={"script": f'ExtResource("{ALT_FOG}")'})
S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH)

Path("scenes/missions").mkdir(parents=True, exist_ok=True)
S.write("scenes/missions/complex.tscn")
print(f"wrote scenes/missions/complex.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings), "
      f"{neon_props.COUNT['props']} props")
