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

DOOR_SCRIPT = S.ext_res("Script", "res://scripts/world/door.gd")
DIRECTOR = S.ext_res("Script", "res://scripts/missions/mission_director.gd")
STEP = S.ext_res("Script", "res://scripts/missions/mission_step.gd")
TARGET = S.ext_res("PackedScene", "res://scenes/enemies/target.tscn")

WHITE = hexc("e6f2ff")
ICE = hexc("73d9ff")
STEEL = hexc("4073e6")
ALARM = hexc("ff2633")
GOLD = hexc("ffd98c")
ENEMY_SEC = hexc("ff7319")
ENEMY_ELITE = hexc("ffcc40")
GOV = [WHITE, ICE, STEEL]

S.node("Complex", "Node3D", parent=None, groups=["navigation_source"])
group("Floors")
group("Ground")
group("Rooms")
group("Doors")
group("Waypoints")
group("Checkpoints")

# Ground + exterior.
collider("Ground", "Ground", (-20, -0.5, -30), (140, 1, 240))
floor_plane("Plaza", -80, 40, -140, 85, STEEL, ICE, y=0.0, energy=0.25, cell=4.0)
group("Skyline")
ring("Skyline", -82, 42, -142, 87, [hexc("ff26d9"), hexc("9933ff"), hexc("1accff")], (30, 60), depth=12, seg=(14, 24),
     style="tower", faces="in", ends=False, accent=hexc("ff6fb5"), lit=0.3)


def door(name, x, z, width=4.0, axis_z=False):
    """Locked sliding door at a doorway (between two wall slabs)."""
    n = S.node(name, "Node3D", parent="Doors", props={
        "transform": xf((x, 0, z)), "script": f'ExtResource("{DOOR_SCRIPT}")',
        "width": width, "axis_z": "true" if axis_z else "false"})
    size = (0.3, 3.2, width / 2) if axis_z else (width / 2, 3.2, 0.3)
    for leaf in ("LeafL", "LeafR"):
        box(f"Doors/{n}", leaf, (0, 0, 0), size, ALARM, panel=0.4, dynamic=True)
    # Alarm strip above the doorway.
    strip = (0.12, 0.12, width + 0.4) if axis_z else (width + 0.4, 0.12, 0.12)
    box("Doors", f"{name}Strip", (x, 3.25, z), strip, ALARM, glow=True, collide=False)
    return n


def marker(parent, name, pos, yaw=0.0):
    return S.node(name, "Marker3D", parent=parent, props={"transform": xf(pos, (0, yaw, 0))})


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
for x in range(-14, 15, 3):
    box(AP, "Bollard", (x, 0, 33.2), (0.3, 0.9, 0.3), ICE)
for x in (-12, -9, 9, 12):
    box(AP, "FlagPole", (x, 0, 31.5), (0.14, 10, 0.14), WHITE)
    box(AP, "Flag", (x + 0.85, 8.2, 31.5), (1.6, 1.0, 0.03), WHITE if x < 0 else ICE, glow=True, collide=False)
for x in (-14, 14):
    for z in (40, 50, 58):
        box(AP, "LampPost", (x, 0, z), (0.18, 5, 0.18), STEEL, collide=False)
        box(AP, "Lamp", (x, 5, z), (0.5, 0.25, 0.5), WHITE, glow=True, collide=False)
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
floor_plane("LobbyFloor", -20, 20, 0, 30, WHITE, ICE, energy=0.6)
shell(BP, -20, 20, 0, 30, 12.0, STEEL, door=[("s", -2, 2), ("n", -2, 2)])
for x in (-7.5, -4.5, 4.5, 7.5):
    for dx in (-0.6, 0.6):
        box(BP, "ScannerPost", (x + dx, 0, 24), (0.2, 2.4, 0.8), WHITE)
    box(BP, "ScannerTop", (x, 2.4, 24), (1.4, 0.25, 0.8), ICE, glow=True, collide=False)
for a, b in [(-19.5, -8.3), (-3.7, -2.2), (2.2, 3.7), (8.3, 19.5)]:
    box(BP, "QueueRail", ((a + b) / 2, 0, 24), (b - a, 1.0, 0.08), ICE, thickness=0.012)
box(BP, "Reception", (0, 0, 12), (8, 1.1, 1.6), WHITE, panel=0.4)
box(BP, "ReceptionTop", (0, 1.1, 12), (8.4, 0.08, 1.9), ICE, glow=True, collide=False)
for x in (-8, 8):
    for z in (4, 12, 20):
        box(BP, "Column", (x, 0, z), (1.2, 12, 1.2), WHITE, panel=0.5)
for sx in (-1, 1):
    x_mezz = sx * 16.0
    box(BP, "Mezzanine", (x_mezz, 4.7, 15), (8, 0.3, 28.6), STEEL, panel=0.4)
    box(BP, "MezzGlass", (sx * 12.0, 5.0, 8.5), (0.05, 0.9, 13), ICE, thickness=0.006)
    box(BP, "MezzRail", (sx * 12.0, 5.9, 8.5), (0.06, 0.06, 13), ICE, collide=False, thickness=0.01)
    # Ramp from the floor (z=27) up to a landing at the mezzanine edge (z=19).
    L = math.hypot(8, 5)
    # Origin is the slab's base centre, so pivot at the ramp's midpoint (z=23, y=2.5).
    box(BP, "Ramp", (sx * 10.25, 2.5 - 0.15, 23), (2.5, 0.3, L), WHITE, rot=(math.degrees(math.atan2(5, 8)), 0, 0))
    box(BP, "Landing", (sx * 10.5, 4.7, 18), (3.0, 0.3, 2.2), STEEL)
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
floor_plane("SecurityFloor", -3, 10, -24, 0, WHITE, STEEL, energy=0.6, cell=1.0)
shell(CP, -3, 3, -24, 0, 4.0, STEEL, door=[("s", -2, 2), ("n", -2, 2), ("e", -14, -10)])
shell(CP, 3, 10, -16, -8, 4.0, STEEL, door=("w", -14, -10))
for a, b in [(-2.5, -1.0), (1.0, 2.5)]:
    box(CP, "GlassPost", (a, 0, -12), (0.08, 3.0, 0.08), ICE, thickness=0.01)
    box(CP, "GlassPost", (b, 0, -12), (0.08, 3.0, 0.08), ICE, thickness=0.01)
    box(CP, "Glass", ((a + b) / 2, 0, -12), (b - a, 3.0, 0.04), ICE, thickness=0.006)
for x in (-0.9, 0.9):  # 1.55 m passage: wide enough for the navmesh agents
    box(CP, "Turnstile", (x, 0, -12), (0.2, 1.0, 0.9), WHITE)
box(CP, "TurnstileArm", (0, 0.9, -12), (1.5, 0.05, 0.05), ALARM, glow=True, collide=False)
box(CP, "GuardDesk", (7.5, 0, -12), (1.0, 0.8, 4), WHITE)
for z in (-13.4, -12, -10.6):
    box(CP, "Monitor", (8.0, 0.8, z), (0.06, 0.5, 0.8), ICE, glow=True, collide=False)
for z in range(-15, -8, 1):
    box(CP, "Locker", (9.4, 0, z + 0.5), (0.6, 2.2, 0.9), STEEL, panel=0.2)
for z in (-4, -20):
    box(CP, "CeilingLight", (0, 3.8, z), (1.4, 0.08, 0.3), WHITE, glow=True, collide=False)

# --- D: server hall --------------------------------------------------------------------
D = group("ServerHall", R)
DP = f"{R}/{D}"
floor_plane("ServerFloor", -18, 18, -52, -24, ICE, STEEL, energy=0.7, cell=1.0)
shell(DP, -18, 18, -52, -24, 5.0, STEEL, door=[("s", -2, 2), ("w", -46, -42)])
for x in (-14, -10, -6, 6, 10, 14):
    for zc in (-32.5, -43.5):
        box(DP, "Rack", (x, 0, zc), (1.0, 2.4, 9), STEEL, panel=0.5)
        for side in (-1, 1):
            for k in range(10):
                z = zc - 4 + k * 0.85 + rng.uniform(-0.1, 0.1)
                y = rng.uniform(0.4, 2.1)
                box(DP, "LED", (x + side * 0.51, y, z), (0.02, 0.05, 0.12), rng.choice([ICE, ICE, WHITE, hexc("39ff7a")]),
                    glow=True, collide=False, thickness=0.004)
    box(DP, "CableTray", (x, 4.3, -38), (0.5, 0.1, 26), STEEL, collide=False)
for z in (-28, -38, -48):
    box(DP, "AisleLight", (0, 4.85, z), (4, 0.06, 0.4), ICE, glow=True, collide=False)

# --- E: office floor -------------------------------------------------------------------
E = group("Offices", R)
EP = f"{R}/{E}"
floor_plane("OfficeFloor", -52, -18, -52, -20, WHITE, ICE, energy=0.5)
shell(EP, -52, -18, -52, -20, 4.5, STEEL, door=[("e", -46, -42), ("n", -36, -32)])


def pod(parent, x, z):
    """Two facing desks with low partitions, monitors and chairs."""
    box(parent, "PartitionMid", (x, 0, z), (3.4, 1.3, 0.06), WHITE, thickness=0.01)
    box(parent, "PartitionEnd", (x - 1.7, 0, z), (0.06, 1.3, 2.6), WHITE, thickness=0.01)
    for side in (-1, 1):
        box(parent, "Desk", (x, 0, z + side * 0.6), (3.2, 0.75, 0.9), WHITE, panel=0.2)
        for dx in (-0.8, 0.8):
            box(parent, "Monitor", (x + dx, 0.75, z + side * 0.25), (0.55, 0.35, 0.04), ICE, glow=True, collide=False)
            box(parent, "Chair", (x + dx, 0, z + side * 1.5), (0.5, 0.5, 0.5), STEEL)


# Pods leave the central aisle (door to F at x -36..-32) and a 3.8 m strip by the east door clear.
for x in (-46, -40, -30, -24):
    for z in (-44, -38, -32, -26):
        if (x, z) != (-24, -44):  # keep the lane from the east door clear
            pod(EP, x, z)
for a, b in [(-50.5, -40), (-28, -19)]:
    box(EP, "MeetingGlass", ((a + b) / 2, 0, -46), (b - a - 2.0, 3.0, 0.04), ICE, thickness=0.006)
    box(EP, "MeetingTable", ((a + b) / 2, 0, -49), (4, 0.75, 1.6), WHITE)
box(EP, "Printer", (-50.5, 0, -22), (1.0, 1.1, 0.8), STEEL)
box(EP, "Cooler", (-19, 0, -22), (0.5, 1.4, 0.5), ICE)
for x in (-46, -40, -30, -24):
    box(EP, "CeilingLight", (x, 4.35, -35), (0.4, 0.06, 18), WHITE, glow=True, collide=False)

# --- F: executive corridor --------------------------------------------------------------
F = group("Executive", R)
FP = f"{R}/{F}"
floor_plane("ExecFloor", -37, -31, -82, -52, GOLD, WHITE, energy=0.5, cell=1.0)
shell(FP, -37, -31, -82, -52, 5.0, STEEL, door=[("s", -36, -32), ("n", -36, -32)])
box(FP, "Runner", (-34, 0, -67), (2.2, 0.02, 28), GOLD, collide=False)
for z in range(-78, -55, 5):
    for x, ry in ((-36.45, 90), (-31.55, -90)):
        box(FP, "Portrait", (x, 1.6, z), (1.2, 1.6, 0.05), GOLD, rot=(0, ry, 0), collide=False)
        box(FP, "PortraitLight", (x + (0.15 if x < -34 else -0.15), 3.4, z), (0.05, 0.06, 0.8), WHITE, glow=True, collide=False)
for z in (-75.5, -64.5):
    box(FP, "Bench", (-36.2, 0, z), (0.7, 0.45, 2.0), WHITE)
    box(FP, "Plant", (-31.8, 0, z), (0.7, 0.9, 0.7), GOLD)

# --- G: target office --------------------------------------------------------------------
G = group("Office", R)
GP = f"{R}/{G}"
floor_plane("TargetFloor", -48, -20, -104, -82, GOLD, WHITE, energy=0.45)
shell(GP, -48, -20, -104, -82, 6.0, STEEL, door=("s", -36, -32), glass_side="n")
box(GP, "Desk", (-34, 0, -96), (5, 0.8, 2.0), WHITE, panel=0.3)
box(GP, "DeskTop", (-34, 0.8, -96), (5.2, 0.06, 2.2), GOLD, glow=True, collide=False)
box(GP, "DeskLamp", (-35.8, 0.86, -96.4), (0.2, 0.5, 0.2), GOLD, glow=True, collide=False)
box(GP, "Chair", (-34, 0, -98.1), (0.8, 0.55, 0.8), STEEL, collide=False)
box(GP, "ChairBack", (-34, 0.55, -98.6), (0.8, 1.2, 0.12), STEEL, collide=False)
for x in (-38.5, -29.5):
    box(GP, "FlagPole", (x, 0, -101), (0.1, 3.2, 0.1), GOLD)
    box(GP, "Flag", (x + 0.55, 1.9, -101), (1.0, 1.2, 0.03), WHITE if x < -34 else ICE, glow=True, collide=False)
for x, ry in ((-47.3, 90), (-20.7, -90)):
    box(GP, "Bookshelf", (x, 0, -93), (0.8, 3.2, 8), STEEL, panel=0.3)
    for y in (0.6, 1.4, 2.2):
        box(GP, "Books", (x + (0.45 if x < -34 else -0.45), y, -93), (0.06, 0.4, 7), GOLD, collide=False, thickness=0.006)
box(GP, "Sofa", (-44, 0, -86), (3.0, 0.8, 1.0), WHITE)
box(GP, "SofaSide", (-46, 0, -88.5), (1.0, 0.8, 3.0), WHITE)
box(GP, "CoffeeTable", (-43.5, 0, -88.5), (1.6, 0.45, 1.6), GOLD)
for dx, dz, sx, sz in [(0, -2.5, 8, 0.06), (0, 2.5, 8, 0.06), (-4, 0, 0.06, 5), (4, 0, 0.06, 5)]:
    box(GP, "Rug", (-34 + dx, 0, -91 + dz), (sx, 0.02, sz), GOLD, glow=True, collide=False)
S.node("Target", parent=GP, instance=TARGET, props={"transform": xf((-34, 0, -98.1), (0, 180, 0))})

# --- Doors -------------------------------------------------------------------------------
door("DoorA", 0, 30)
door("DoorB", 0, 0)
door("DoorC", 0, -24)
door("DoorD", -18, -44, axis_z=True)
door("DoorE", -34, -52)
door("DoorF", -34, -82)

# --- Encounters ----------------------------------------------------------------------------
group("Encounters")
encounter("Courtyard", [3, 3], ENEMY_SEC, (0, 1.5, 52), (30, 3, 6),
          [(-10, 0, 37), (10, 0, 37), (0, 0, 36.5), (-12.5, 0, 45), (12.5, 0, 45)], tiers={"grunt": 1})
encounter("Lobby", [3, 4], ENEMY_SEC, (0, 1.5, 26.5), (12, 3, 4),
          [(-16, 5, 10), (16, 5, 20), (-6, 0, 6), (6, 0, 6), (0, 0, 3), (-16, 5, 24)], tiers={"grunt": 3, "armored": 1})
encounter("Security", [2, 3], ENEMY_SEC, (0, 1.5, -4), (5, 3, 3),
          [(0, 0, -20), (-1.5, 0, -17), (6.5, 0, -12), (1.5, 0, -21.5)], tiers={"grunt": 1, "armored": 1})
encounter("ServerHall", [3, 4], ENEMY_SEC, (0, 1.5, -27), (6, 3, 3),
          [(-12, 0, -38), (12, 0, -38), (0, 0, -48), (-16, 0, -48), (16, 0, -30), (-4, 0, -38)], tiers={"grunt": 2, "armored": 2, "heavy": 1}, heavy_from=1, max_heavy=1)
encounter("Offices", [4, 4], ENEMY_SEC, (-21, 1.5, -44), (3, 3, 4),
          [(-43, 0, -29), (-27, 0, -23), (-49, 0, -35), (-27, 0, -41), (-34, 0, -35), (-45, 0, -50.8)], tiers={"grunt": 2, "armored": 2})
encounter("Executive", [2, 2], ENEMY_ELITE, (-34, 1.5, -56), (5, 3, 3),
          [(-34, 0, -78), (-35.5, 0, -74), (-32.5, 0, -70)], health=90.0, tiers={"armored": 1, "heavy": 1}, heavy_from=0, max_heavy=1)

# --- Mission -------------------------------------------------------------------------------
waypoints = {
    "A": marker("Waypoints", "WpDoorA", (0, 1.6, 30)),
    "B": marker("Waypoints", "WpDoorB", (0, 1.6, 0)),
    "C": marker("Waypoints", "WpDoorC", (0, 1.6, -24)),
    "D": marker("Waypoints", "WpDoorD", (-18, 1.6, -44)),
    "E": marker("Waypoints", "WpDoorE", (-34, 1.6, -52)),
    "F": marker("Waypoints", "WpDoorF", (-34, 1.6, -82)),
    "G": marker("Waypoints", "WpTarget", (-34, 1.3, -98.1)),
}
spawns = [
    marker("Checkpoints", "CpCourtyard", (0, 0, 58)),
    marker("Checkpoints", "CpLobby", (0, 0, 27.5)),
    marker("Checkpoints", "CpSecurity", (0, 0, -2)),
    marker("Checkpoints", "CpServer", (0, 0, -26.5)),
    marker("Checkpoints", "CpOffices", (-20.5, 0, -44), yaw=90),
    marker("Checkpoints", "CpExecutive", (-34, 0, -54.5)),
    marker("Checkpoints", "CpOffice", (-34, 0, -84)),
]
S.node("Mission", "Node", parent=".", props={"script": f'ExtResource("{DIRECTOR}")',
                                             "mission_title": '"THE LAST JOB"',
                                             "complete_subtitle": '"Mission complete"'})
steps = [
    ("Breach the checkpoint", "A", "Courtyard", "DoorA", None),
    ("Get inside", "B", "Lobby", "DoorB", None),
    ("Push through security", "C", "Security", "DoorC", None),
    ("Cross the server hall", "D", "ServerHall", "DoorD", None),
    ("Clear the office floor", "E", "Offices", "DoorE", None),
    ("Take the executive corridor", "F", "Executive", "DoorF", None),
    ("Eliminate the target", "G", None, None, "Rooms/Office/Target"),
]
for i, (text, wp, enc, opens, target) in enumerate(steps):
    props = {"script": f'ExtResource("{STEP}")', "text": f'"{text}"',
             "waypoint": f'NodePath("../../Waypoints/{waypoints[wp]}")',
             "checkpoint_spawn": f'NodePath("../../Checkpoints/{spawns[i]}")'}
    if enc:
        props["encounter"] = f'NodePath("../../Encounters/{enc}Encounter")'
    if opens:
        props["opens"] = f'NodePath("../../Doors/{opens}")'
    if target:
        props["target"] = f'NodePath("../../{target}")'
    S.node(f"Step{i + 1}", "Node", parent="Mission", props=props)

S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH)

Path("scenes/missions").mkdir(parents=True, exist_ok=True)
S.write("scenes/missions/complex.tscn")
print(f"wrote scenes/missions/complex.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings)")
