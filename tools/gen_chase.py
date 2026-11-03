"""Generates scenes/story/chase_level.tscn: the road home (spec 10, beats 2-3).

The drive runs north (-Z) from the park through a cyberpunk shanty town, a
mid-rise transition and into the downtown street canyon. Set pieces placed for
ChaseDirector (the numbers below must match its constants):
  * the bike jump: a road-works ramp on the right shoulder just before the shanty
    market lane (lip at RAMP_LIP, pointing RAMP_YAW degrees left of north); the
    bikes clear the junction and land in the left lane of the main road;
  * the turn: the side street to the left at z = SIDE_Z (the helicopter blocks
    the main road beyond it, the car takes the hard left);
  * the crash: the cross street at x = CROSS_X in the side street; the truck comes
    down its north arm and the wreck ends up in its south arm (the wake scene).
Buildings line every street the camera sees, so there is no void beside the road.
Run from the project root:  PYTHONDONTWRITEBYTECODE=1 python3 tools/gen_chase.py
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import neon_gen  # noqa: E402

neon_gen.init(1111)
from neon_gen import *  # noqa: E402,F401,F403
import neon_props  # noqa: E402
from neon_props import prop  # noqa: E402

R = neon_gen.rng
FIRE = S.ext_res("Script", "res://scripts/world/fire_fx.gd")

# --- Layout (shared with scripts/story/chase_director.gd) ---------------------------
ROAD_HW = 7.0          # main road half width (asphalt)
WALK = 10.0            # shanty front line / downtown kerb-to-facade distance from the centre line
RAMP_LIP = (4.8, 1.6, -480.0)
RAMP_YAW = 18.0
RAMP_PITCH = 16.6
RAMP_LEN = 5.6
LANE_Z = (-498.0, -486.0)   # shanty market lane (the junction the bikes jump)
SIDE_Z = -880.0        # side street centre line (the hard left)
SIDE_HW = 6.0
CROSS_X = -48.0        # cross street centre line (the crash)
CROSS_HW = 8.0
SHANTY_END = -560.0
DOWNTOWN = -700.0
ROAD_END = -1160.0

# --- Palettes -------------------------------------------------------------------------
GOLD = hexc("ffc861")
CREAM = hexc("fff4d6")
RUST = hexc("ff8a4a")
TIN = hexc("9aa7c7")
SHACK_COLS = [hexc("ff9f6b"), hexc("7fe3c4"), hexc("ffc861"), hexc("c7a0ff"), hexc("ff6fb5"), hexc("9aa7c7")]
SIGN_COLS = [hexc("ff26d9"), hexc("1accff"), hexc("39ff7a"), hexc("ffd36b"), hexc("ff3b3b"), hexc("9933ff")]
CITY = [hexc("ff26d9"), hexc("9933ff"), hexc("1accff")]
MID = [hexc("ff9f6b"), hexc("ff6fb5"), hexc("9933ff")]
DIM = hexc("5a3d8c")
FIRE_ORANGE = hexc("ff7a2a")
FACE_PX, FACE_NX = -90, 90   # prop yaw: front faces +X / -X


def sz(name):
    """(along-front width, depth, height) of a prop from the manifest."""
    x, y, z = neon_props.size(name)
    return x, y, z


def fire(parent, pos, energy=2.4, rng_=10.0):
    S.node("Fire", "Node3D", parent=parent, props={"transform": xf(pos), "script": f'ExtResource("{FIRE}")',
                                                   "kind": '"fire"', "light_energy": energy, "light_range": rng_})


def omni(parent, pos, color, energy=1.0, rng_=8.0):
    S.node("Light", "OmniLight3D", parent=parent, props={
        "transform": xf(pos), "light_color": f"Color({fmt(color)}, 1)", "light_energy": energy,
        "omni_range": rng_, "omni_attenuation": 1.2, "shadow_enabled": "false"})


def cable(parent, a, b, sag=0.8, color=(0.35, 0.33, 0.45), segs=5):
    """A sagging overhead cable from a to b (thin boxes along a parabola)."""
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
        box(parent, "Cable", mid, (0.04, 0.04, ln), color, rot=(pitch, yaw, 0), collide=False, thickness=0.006)


def strip(parent, axis, a0, a1, near, far, heights, faces, cols, style, seg=(9, 16), lit=0.3, accent=None,
          end_lo=0, end_hi=0, gap=0.4):
    """Kit buildings filling a strip: along `axis` ("z" or "x") from a0 to a1 (a0 < a1), across from
    near to far. faces: kit face bits; end_lo / end_hi add bits to the first / last piece."""
    p = a0
    pieces = []
    while p < a1 - 0.5:
        ln = min(R.uniform(*seg), a1 - p)
        if a1 - (p + ln) < 4:
            ln = a1 - p
        pieces.append((p, p + ln))
        p += ln
    lo, hi = min(near, far), max(near, far)
    for i, (a, b) in enumerate(pieces):
        f = faces | (end_lo if i == 0 else 0) | (end_hi if i == len(pieces) - 1 else 0)
        h = R.uniform(*heights)
        col = R.choice(cols)
        st = style(h) if callable(style) else style
        if axis == "z":
            kit(parent, "Bldg", ((lo + hi) / 2, 0, (a + b) / 2), (hi - lo, h, b - a - gap), col, st, faces=f,
                accent=accent or GOLD, lit=lit)
        else:
            kit(parent, "Bldg", ((a + b) / 2, 0, (lo + hi) / 2), (b - a - gap, h, hi - lo), col, st, faces=f,
                accent=accent or GOLD, lit=lit)


S.node("Road", "Node3D", parent=None)
for g in ("Floors", "Props", "Shanty", "Mid", "City", "Side", "Ramp", "Lights"):
    group(g)

# --- Ground and streets ----------------------------------------------------------------
floor_plane("Ground", -420, 420, -1500, 140, DIM, GOLD, y=0.0, energy=0.0, cell=6.0, paving=1)
floor_plane("Asphalt", -ROAD_HW, ROAD_HW, ROAD_END, 100, CREAM, GOLD, y=0.006, energy=0.35, cell=7.0, paving=1)
floor_plane("SideStreet", -125, -ROAD_HW, SIDE_Z - SIDE_HW, SIDE_Z + SIDE_HW, CREAM, GOLD, y=0.007, energy=0.35,
            cell=7.0, paving=1)
floor_plane("CrossStreet", CROSS_X - CROSS_HW, CROSS_X + CROSS_HW, -1040, -785, CREAM, GOLD, y=0.008, energy=0.35,
            cell=7.0, paving=1)
floor_plane("MarketLane", -34, 34, LANE_Z[0], LANE_Z[1], CREAM, GOLD, y=0.007, energy=0.35, cell=7.0, paving=1)

# Sidewalks (floor scheme, docs/rendering.md): grid with kerbs along every road, broken at the
# junctions; their outer edge meets the shack fronts (shanty), shopfronts (mid) and towers (downtown).
KERB = hexc("8a8098")


def walk_strip(name, side, z_hi, z_lo, outer, col):
    x0, x1 = (-outer, -ROAD_HW) if side < 0 else (ROAD_HW, outer)
    sidewalk(name, x0, x1, z_lo, z_hi, col, col, kerb="e" if side < 0 else "w", kerb_color=KERB, energy=0.4)


for side in (-1, 1):
    walk_strip("WalkShantyA", side, 100, LANE_Z[1], WALK, GOLD)
    walk_strip("WalkShantyB", side, LANE_Z[0], SHANTY_END, WALK, GOLD)
    walk_strip("WalkMid", side, SHANTY_END, DOWNTOWN, WALK - 0.5, MID[1])
    if side > 0:
        walk_strip("WalkCity", side, DOWNTOWN, ROAD_END, 8.6, CITY[2])
    else:
        walk_strip("WalkCityA", side, DOWNTOWN, SIDE_Z + SIDE_HW, 8.6, CITY[2])
        walk_strip("WalkCityB", side, SIDE_Z - SIDE_HW, ROAD_END, 8.6, CITY[2])
# Side street (facades 1.5 m back) and cross street, kerbs toward their roads.
SW_COL = hexc("ff6fb5")
for x0, x1 in ((-125.0, CROSS_X - CROSS_HW), (CROSS_X + CROSS_HW, -ROAD_HW - 1.6)):
    sidewalk("WalkSideN", x0, x1, SIDE_Z - SIDE_HW - 1.5, SIDE_Z - SIDE_HW, SW_COL, hexc("9933ff"), kerb="s",
             kerb_color=KERB, energy=0.4)
    sidewalk("WalkSideS", x0, x1, SIDE_Z + SIDE_HW, SIDE_Z + SIDE_HW + 1.5, SW_COL, hexc("9933ff"), kerb="n",
             kerb_color=KERB, energy=0.4)
for z0, z1 in ((-1040.0, SIDE_Z - SIDE_HW - 1.5), (SIDE_Z + SIDE_HW + 1.5, -785.0)):
    sidewalk("WalkCrossW", CROSS_X - CROSS_HW - 1.5, CROSS_X - CROSS_HW, z0, z1, hexc("1accff"), hexc("1accff"),
             kerb="e", kerb_color=KERB, energy=0.4)
    sidewalk("WalkCrossE", CROSS_X + CROSS_HW, CROSS_X + CROSS_HW + 1.5, z0, z1, hexc("1accff"), hexc("1accff"),
             kerb="w", kerb_color=KERB, energy=0.4)

# Lane markings: centre dashes and gold edge lines (broken at the junctions).
for z in range(40, int(ROAD_END) + 20, -12):
    if LANE_Z[0] - 2 < z < LANE_Z[1] + 2 or SIDE_Z - SIDE_HW - 2 < z < SIDE_Z + SIDE_HW + 2:
        continue
    box("Props", "Dash", (0, 0, z), (0.18, 0.02, 4.5), CREAM, glow=True, collide=False)


def edge_line(x, z0, z1):
    box("Props", "EdgeLine", (x, 0, (z0 + z1) / 2), (0.14, 0.02, abs(z1 - z0)), GOLD, glow=True, collide=False)


for x in (-6.8, 6.8):
    edge_line(x, 100, LANE_Z[1] + 1)
    edge_line(x, LANE_Z[0] - 1, SIDE_Z + SIDE_HW + 1 if x < 0 else ROAD_END)
edge_line(-6.8, SIDE_Z - SIDE_HW - 1, ROAD_END)
for x in range(-12, -122, -10):
    if abs(x - CROSS_X) > CROSS_HW + 2:
        box("Props", "SideDash", (x, 0, SIDE_Z), (4.5, 0.02, 0.18), CREAM, glow=True, collide=False)
for z in range(-790, -1040, -10):
    if abs(z - SIDE_Z) > SIDE_HW + 2:
        box("Props", "CrossDash", (CROSS_X, 0, z), (0.18, 0.02, 4.5), CREAM, glow=True, collide=False)

# =======================================================================================
# The shanty town (z 60 .. SHANTY_END): stacked corrugated shacks on both sides, tenements
# rising behind them, cables and laundry over the road, fires in drums, market awnings.
# =======================================================================================
SHACK_W, SHACK_D, SHACK_H = sz("shanty_shack")
STACK_W, STACK_D, STACK_H = sz("shack_stack")


def shack_column(side, z, w_along):
    """One column of shacks at the road front: a shack_stack, or 1-3 single shacks piled up
    with offsets. Returns the roof height."""
    yaw = FACE_PX if side < 0 else FACE_NX
    col = R.choice(SHACK_COLS)
    if R.random() < 0.4:
        x = side * (WALK + STACK_D / 2 + R.uniform(0.0, 0.4))
        prop("Shanty", "shack_stack", (x, 0, z), rot=(0, yaw + R.uniform(-3, 3), 0), color=col,
             glow=R.choice([GOLD, hexc("ffb070"), hexc("7fe3ff")]))
        return x, STACK_H
    levels = R.choice([1, 2, 2, 2, 3])
    y = 0.0
    x = side * (WALK + SHACK_D / 2)
    for k in range(levels):
        dz = R.uniform(-0.5, 0.5) if k else 0.0
        dx = side * R.uniform(-0.3, 0.5) if k else 0.0
        prop("Shanty", "shanty_shack", (x + dx, y, z + dz), rot=(0, yaw + R.uniform(-4, 4), 0),
             color=R.choice(SHACK_COLS) if k else col, glow=R.choice([GOLD, hexc("ffb070"), hexc("ff6fb5")]))
        y += SHACK_H - 0.05
    return x, y


def shanty_side(side, z0, z1, skip=()):
    """Front shacks + dressing + the tenement wall behind, for z from z0 down to z1."""
    yaw = FACE_PX if side < 0 else FACE_NX
    z = z0
    n = 0
    while z > z1:
        if any(a - 2 < z < b + 2 for a, b in skip):
            z -= 1.0
            continue
        w = STACK_W if R.random() < 0.5 else SHACK_W
        zc = z - w / 2
        x, top = shack_column(side, zc, w)
        n += 1
        # Roof clutter.
        r = R.random()
        if r < 0.3:
            prop("Shanty", "water_tank", (x + side * 0.4, top, zc), color=TIN)
        elif r < 0.55:
            prop("Shanty", "satellite_dish", (x, top, zc), rot=(0, yaw + R.uniform(-40, 40), 0), color=TIN)
        # Street front: awnings, signs, laundry, drums, boxes.
        fx = side * WALK
        if n % 3 == 0:
            prop("Shanty", "tarp_awning", (side * (WALK - sz("tarp_awning")[1] / 2 + 0.1), 0, zc),
                 rot=(0, yaw, 0), color=R.choice(SHACK_COLS), glow=GOLD)
        elif n % 3 == 1 and R.random() < 0.7:
            prop("Shanty", "neon_sign_vertical", (fx, R.uniform(3.2, 5.0), zc + w * 0.35), rot=(0, yaw, 0),
                 color=R.choice(SIGN_COLS), glow=R.choice(SIGN_COLS))
        if n % 4 == 2:
            prop("Shanty", "neon_sign_box", (fx, R.uniform(2.6, 3.4), zc), rot=(0, yaw, 0),
                 color=R.choice(SIGN_COLS), glow=R.choice(SIGN_COLS))
        if n % 5 == 3:
            prop("Shanty", "laundry_line", (fx + side * 0.2, R.uniform(4.6, 6.0), zc - w / 2), rot=(0, 90, 0),
                 color=R.choice(SHACK_COLS))
        if n % 6 == 1:
            prop("Shanty", R.choice(["trash_bags", "cardboard_boxes", "pallet", "oil_drum"]),
                 (side * (WALK - 0.9), 0, zc + R.uniform(-1, 1)), rot=(0, R.uniform(0, 360), 0), color=TIN)
        if n % 7 == 5:
            prop("Shanty", "corrugated_wall", (side * (WALK + 0.15), 0, zc - w / 2 - 0.3),
                 rot=(0, 90 + R.uniform(-4, 4), 0), color=RUST)
        z -= w + R.uniform(0.1, 0.6)
    # Tenements behind the shacks (above their roofs), then the far skyline.
    near = side * (WALK + STACK_D + 0.5)
    far = side * (WALK + STACK_D + 9.0)
    bits = PX if side < 0 else NX
    segs = []
    a = z1
    for lo, hi in sorted(skip):
        segs.append((a, lo))
        a = hi
    segs.append((a, z0))
    for a, b in segs:
        if b - a > 3:
            strip("Shanty", "z", a, b, near, far, (9, 17), bits | PZ | NZ, SHACK_COLS[:4], "tenement",
                  seg=(7, 12), lit=0.35, accent=hexc("ff6fb5"))
    za = z0
    while za > z1:
        d = R.uniform(14, 22)
        # Plain panelled boxes (cheap): only their rooflines show over the tenements.
        h = R.uniform(16, 34)
        box("Shanty", "Far", (side * R.uniform(34, 46), 0, za - d / 2), (R.uniform(12, 18), h, d),
            R.choice(SHACK_COLS[:4]), panel=1.0)
        za -= d + R.uniform(2, 8)


for side in (-1, 1):
    shanty_side(side, 60.0, SHANTY_END, skip=[LANE_Z])

# Utility poles, cables over the road, fires in drums.
for z in range(50, int(SHANTY_END), -26):
    for side in (-1, 1):
        x = side * 7.7
        box("Shanty", "Pole", (x, 0, z), (0.22, 8.4, 0.22), hexc("8a6a4a"), collide=False)
        box("Shanty", "Arm", (x, 7.9, z), (1.6, 0.12, 0.12), hexc("8a6a4a"), collide=False)
        box("Shanty", "PoleLamp", (x - side * 0.9, 7.2, z), (0.5, 0.12, 0.3), GOLD, glow=True, collide=False)
    cable("Shanty", (-7.7, 7.9, z), (7.7, 7.9, z + 3), sag=0.9)
    cable("Shanty", (-7.7, 7.6, z), (-7.7, 7.6, z - 26), sag=0.7)
    cable("Shanty", (7.7, 7.6, z), (7.7, 7.6, z - 26), sag=0.7)
    if R.random() < 0.6:
        cable("Shanty", (-WALK, R.uniform(5, 7), z - 9), (WALK, R.uniform(5, 7), z - 13), sag=1.1,
              color=R.choice(SIGN_COLS))
for i, z in enumerate(range(30, int(SHANTY_END), -44)):
    side = -1 if i % 2 else 1
    if LANE_Z[0] - 6 < z < LANE_Z[1] + 6:
        continue
    prop("Shanty", "oil_drum", (side * 8.3, 0, z), color=FIRE_ORANGE)
    fire("Lights", (side * 8.3, 0.9, z))

# The shanty market lane (the junction the bikes jump over): awnings and shacks along it,
# closed by tenements so it never opens onto the void.
for side in (-1, 1):
    for k, x in enumerate(range(12, 32, 6)):
        for zs, yaw in ((LANE_Z[1] + 2.0, 180), (LANE_Z[0] - 2.0, 0)):
            prop("Shanty", "shanty_shack", (side * x, 0, zs), rot=(0, yaw, 0), color=R.choice(SHACK_COLS),
                 glow=GOLD)
            prop("Shanty", "corrugated_wall", (side * (x + 3.0), 0, zs - (1.0 if yaw == 180 else -1.0)),
                 rot=(0, yaw + R.uniform(-3, 3), 0), color=RUST)
            if k == 0:
                prop("Shanty", "shanty_shack", (side * x, SHACK_H - 0.05, zs + (0.3 if yaw == 180 else -0.3)),
                     rot=(0, yaw + R.uniform(-4, 4), 0), color=R.choice(SHACK_COLS), glow=GOLD)
    kit("Shanty", "LaneEnd", (side * 38, 0, (LANE_Z[0] + LANE_Z[1]) / 2), (8, 16, 18), SHACK_COLS[1], "tenement",
        faces=PX if side < 0 else NX, lit=0.35)
    prop("Shanty", "tarp_awning", (side * 22, 0, LANE_Z[1] - 1.0), rot=(0, 180, 0), color=SHACK_COLS[4], glow=GOLD)
    prop("Shanty", "tarp_awning", (side * 18, 0, LANE_Z[0] + 1.0), rot=(0, 0, 0), color=SHACK_COLS[0], glow=GOLD)
    cable("Shanty", (side * 9, 6.5, LANE_Z[1] + 2.5), (side * 30, 6.0, LANE_Z[0] - 2.5), sag=1.0,
          color=SIGN_COLS[3])
    prop("Shanty", "string_lights", (side * 14, 5.4, (LANE_Z[0] + LANE_Z[1]) / 2), rot=(0, 90, 0), color=GOLD,
         glow=GOLD, scale=2.4)

# --- The bike ramp: road works on the right shoulder before the lane ---------------------
lip = RAMP_LIP
dx, dz = -math.sin(math.radians(RAMP_YAW)), -math.cos(math.radians(RAMP_YAW))
run = RAMP_LEN * math.cos(math.radians(RAMP_PITCH))
mid = (lip[0] - dx * run / 2, lip[1] / 2, lip[2] - dz * run / 2)
YELLOW = hexc("ffd23a")
box("Ramp", "RampPlate", mid, (2.4, 0.12, RAMP_LEN), YELLOW, rot=(RAMP_PITCH, RAMP_YAW, 0), collide=False,
    panel=0.6)
for t in (0.25, 0.55, 0.85):
    # Steel trestles under the plate (taller toward the lip).
    px, pz = lip[0] - dx * run * (1 - t), lip[2] - dz * run * (1 - t)
    h = lip[1] * t - 0.1
    box("Ramp", "Trestle", (px, 0, pz), (2.2, h, 0.25), YELLOW, rot=(0, RAMP_YAW, 0), collide=False)
for s in (-1, 1):
    # Hazard chevron rails along the plate edges.
    ex, ez = mid[0] + s * 1.25 * math.cos(math.radians(RAMP_YAW)), mid[2] - s * 1.25 * math.sin(math.radians(RAMP_YAW))
    box("Ramp", "Rail", (ex, mid[1] + 0.12, ez), (0.08, 0.1, RAMP_LEN), hexc("ff3b3b"), rot=(RAMP_PITCH, RAMP_YAW, 0),
        glow=True, collide=False)
box("Ramp", "LipStrip", (lip[0], lip[1] + 0.02, lip[2]), (2.4, 0.06, 0.12), hexc("ff3b3b"), rot=(0, RAMP_YAW, 0),
    glow=True, collide=False)
# The works around it: barriers along the kerb, cones, a sign, a parked flatbed behind.
for k in range(4):
    prop("Ramp", "jersey_barrier", (7.6, 0, lip[2] + 9 + k * 2.4), rot=(0, 90, 0), color=YELLOW)
for k in range(6):
    prop("Ramp", "traffic_cone", (3.4 + k * 0.15, 0, lip[2] + 14 - k * 2.2), color=hexc("ff7a2a"))
box("Ramp", "WorksSign", (7.4, 1.6, lip[2] + 4), (0.08, 1.0, 1.4), hexc("ff7a2a"), glow=True, collide=False)
box("Ramp", "WorksPost", (7.4, 0, lip[2] + 4), (0.08, 1.1, 0.08), YELLOW, collide=False)
box("Ramp", "WorkLight", (7.5, 3.4, lip[2] + 1), (0.6, 0.4, 0.3), CREAM, glow=True, collide=False)
box("Ramp", "WorkLightMast", (7.5, 0, lip[2] + 1), (0.12, 3.3, 0.12), YELLOW, collide=False)
omni("Lights", (6.5, 3.0, lip[2] + 1), hexc("ffe0a0"), 2.0, 12.0)

# =======================================================================================
# Transition (SHANTY_END .. DOWNTOWN): mid-rise shops and tenements with shacks on the roofs.
# =======================================================================================
for side in (-1, 1):
    bits = PX if side < 0 else NX
    z = SHANTY_END
    while z > DOWNTOWN:
        d = R.uniform(10, 16)
        t = (SHANTY_END - z) / (SHANTY_END - DOWNTOWN)
        h = R.uniform(10, 18) + t * R.uniform(6, 16)
        x = side * (WALK - 0.5 + 6)
        kit("Mid", "Bldg", (x, 0, z - d / 2), (12, h, d - 0.4), R.choice(MID), "shop" if h < 16 else "tenement",
            faces=bits | PZ | NZ, accent=hexc("ff6fb5"), lit=0.35)
        if R.random() < 0.6:
            prop("Mid", "shanty_shack", (x + side * R.uniform(-2, 2), h, z - d / 2 + R.uniform(-2, 2)),
                 rot=(0, R.uniform(0, 360), 0), color=R.choice(SHACK_COLS), glow=GOLD)
        if R.random() < 0.5:
            prop("Mid", "water_tank", (x + side * 3, h, z - d / 2 + 3), color=TIN)
        if R.random() < 0.6:
            prop("Mid", "neon_sign_vertical", (side * (WALK - 0.5), R.uniform(4, 9), z - d / 2), rot=(0, FACE_PX if side < 0 else FACE_NX, 0),
                 color=R.choice(SIGN_COLS), glow=R.choice(SIGN_COLS), scale=1.6)
        z -= d
    za = SHANTY_END
    while za > DOWNTOWN - 40:
        d = R.uniform(16, 24)
        kit("Mid", "Back", (side * R.uniform(30, 40), 0, za - d / 2), (14, R.uniform(26, 48), d), R.choice(MID),
            "tower", faces=bits, accent=hexc("ff6fb5"), lit=0.3)
        za -= d + R.uniform(1, 5)
for z in range(int(SHANTY_END) - 10, int(DOWNTOWN), -30):
    cable("Mid", (-8.5, 9, z), (8.5, 8.5, z - 4), sag=1.0, color=R.choice(SIGN_COLS))

# =======================================================================================
# Downtown (DOWNTOWN .. ROAD_END): a tight canyon of towers, overpasses, billboards.
# =======================================================================================
def tower_h(h):
    return "tower" if h > 22 else "shop"


def canyon(side, z_hi, z_lo, cols=CITY):
    bits = PX if side < 0 else NX
    strip("City", "z", z_lo, z_hi, side * 8.6, side * 24, (30, 95), bits | PZ | NZ, cols, tower_h, seg=(12, 20),
          lit=0.3, accent=hexc("ff6fb5"))


def billboard(pos, yaw, w, h, col):
    """A big rooftop/facade billboard: dark frame, glowing panel, struts."""
    box("City", "BillFrame", pos, (w + 0.4, h + 0.4, 0.3), DIM, rot=(0, yaw, 0), collide=False)
    fwd = (-math.sin(math.radians(yaw)) * 0.2, 0, -math.cos(math.radians(yaw)) * 0.2)
    box("City", "Bill", (pos[0] + fwd[0], pos[1], pos[2] + fwd[2]), (w, h, 0.05), col, rot=(0, yaw, 0), glow=True,
        collide=False)


# Right side: unbroken. Left side: broken by the side street.
canyon(1, DOWNTOWN, ROAD_END)
canyon(-1, DOWNTOWN, SIDE_Z + SIDE_HW + 1.5)
canyon(-1, SIDE_Z - SIDE_HW - 1.5, ROAD_END)
for side in (-1, 1):
    bits = PX if side < 0 else NX
    za = DOWNTOWN
    while za > ROAD_END:
        d = R.uniform(18, 28)
        x = side * R.uniform(40, 70)
        w = R.uniform(14, 24)
        if side < 0 and za - d < -770 and za > -1050:
            # West of the main road the side street and cross street live here: skyline
            # towers go behind the cross street's west row, clear of the side street.
            x = -R.uniform(95, 125)
            if za - d < SIDE_Z + 30 and za > SIDE_Z - 30:
                za -= d + R.uniform(4, 12)
                continue
        kit("City", "BackTower", (x, 0, za - d / 2), (w, R.uniform(60, 130), d),
            R.choice(CITY), "tower", faces=bits, accent=hexc("ff6fb5"), lit=0.3)
        za -= d + R.uniform(4, 12)
    # Facade signs and billboards facing the road.
    for z in range(int(DOWNTOWN) - 8, int(ROAD_END), -17):
        if side < 0 and SIDE_Z - SIDE_HW - 4 < z < SIDE_Z + SIDE_HW + 4:
            continue
        if R.random() < 0.7:
            box("City", "Sign", (side * 8.5, R.uniform(5, 16), z), (0.12, R.uniform(4, 8), 1.2),
                R.choice(SIGN_COLS), glow=True, collide=False)
        if R.random() < 0.3:
            billboard((side * 8.3, R.uniform(14, 24), z - 6), 90 if side < 0 else -90, 9.0, 4.5, R.choice(SIGN_COLS))
# The road closes far ahead (fog hides it, but nothing is open).
kit("City", "RoadEnd", (0, 0, ROAD_END - 12), (40, 90, 22), CITY[1], "tower", faces=PZ, lit=0.3)

# Overpasses over the main road (well clear of the jump and the helicopter block).
for zo in (-735.0, -805.0):
    box("City", "Deck", (0, 10.0, zo), (60, 1.1, 9.0), DIM, collide=False, panel=0.5)
    for s in (-1, 1):
        box("City", "Rail", (0, 11.0, zo + s * 4.4), (60, 0.9, 0.12), hexc("1accff"), glow=False, collide=False)
        box("City", "RailGlow", (0, 11.5, zo + s * 4.45), (60, 0.08, 0.08), hexc("1accff"), glow=True, collide=False)
        box("City", "DeckLight", (0, 9.4, zo + s * 3.0), (14, 0.08, 0.3), CREAM, glow=True, collide=False)
        for px in (-7.9, 7.9):
            box("City", "Pier", (px, 0, zo + s * 2.5), (0.8, 9.5, 0.8), DIM, collide=False)
    billboard((0, 13.6, zo + 4.6), 180, 14.0, 3.6, R.choice(SIGN_COLS))

# Traffic lights and street lamps downtown.
for z in range(int(DOWNTOWN) - 20, int(ROAD_END), -40):
    for side in (-1, 1):
        if side < 0 and SIDE_Z - SIDE_HW - 6 < z < SIDE_Z + SIDE_HW + 6:
            continue
        box("City", "LampPost", (side * 7.8, 0, z), (0.16, 7.0, 0.16), CREAM, collide=False)
        box("City", "Lamp", (side * 7.0, 6.9, z), (1.4, 0.12, 0.35), CREAM, glow=True, collide=False)
        if (z // 40) % 2 == (0 if side < 0 else 1):  # alternate sides: one key light per 40 m of road
            omni("Lights", (side * 6.2, 6.2, z), CREAM, 1.8, 13.0)
prop("City", "traffic_light", (-7.8, 0, SIDE_Z - SIDE_HW - 1.5), rot=(0, 0, 0), color=CREAM)
prop("City", "traffic_light", (7.8, 0, SIDE_Z + SIDE_HW + 1.5), rot=(0, 180, 0), color=CREAM)

# =======================================================================================
# The side street (the hard left) and the cross street (the crash).
# =======================================================================================
SN, SS = SIDE_Z - SIDE_HW - 1.5, SIDE_Z + SIDE_HW + 1.5   # facade lines north / south of the side street
CW, CE = CROSS_X - CROSS_HW - 1.5, CROSS_X + CROSS_HW + 1.5  # facade lines west / east of the cross street
SIDE_COLS = [hexc("ff6fb5"), hexc("9933ff"), hexc("1accff"), hexc("ff9f6b")]
# Side street, main road .. cross street.
strip("Side", "x", CE, -24.0, SN, SN - 14, (24, 60), PZ, SIDE_COLS, tower_h, seg=(8, 14), end_lo=NX)
strip("Side", "x", CE, -24.0, SS, SS + 14, (24, 60), NZ, SIDE_COLS, tower_h, seg=(8, 14), end_lo=NX)
# Side street, beyond the cross street (closed at x -125).
strip("Side", "x", -125.0, CW, SN, SN - 14, (16, 40), PZ, SIDE_COLS, tower_h, seg=(8, 14), end_hi=PX)
strip("Side", "x", -125.0, CW, SS, SS + 14, (16, 40), NZ, SIDE_COLS, tower_h, seg=(8, 14), end_hi=PX)
kit("Side", "SideEnd", (-131, 0, SIDE_Z), (12, 40, 2 * (SIDE_HW + 1.5) + 0.2), SIDE_COLS[1], "tower", faces=PX)
# Cross street arms (north: where the truck waits; south: where the wreck ends up).
strip("Side", "z", -1040.0, SN - 14, CE, CE + 14, (20, 55), NX, SIDE_COLS, tower_h, seg=(9, 15))
strip("Side", "z", -1040.0, SN - 14, CW, CW - 14, (20, 55), PX, SIDE_COLS, tower_h, seg=(9, 15))
strip("Side", "z", SS + 14, -785.0, CE, CE + 14, (16, 40), NX, SIDE_COLS, tower_h, seg=(9, 15))
strip("Side", "z", SS + 14, -785.0, CW, CW - 14, (16, 40), PX, SIDE_COLS, tower_h, seg=(9, 15))
kit("Side", "CrossEndN", (CROSS_X, 0, -1047), (2 * (CROSS_HW + 1.5) + 0.2, 45, 14), SIDE_COLS[2], "tower", faces=PZ)
kit("Side", "CrossEndS", (CROSS_X, 0, -778), (2 * (CROSS_HW + 1.5) + 0.2, 30, 14), SIDE_COLS[0], "tower", faces=NZ)
# Block fill between the cross street and the main-road towers (roofline only; no faces seen).
for z0, z1 in ((-1040.0, SN - 14), (SS + 14, -700.0)):
    strip("Side", "z", z0, z1, CE + 14, -24.0, (20, 40), 0, SIDE_COLS, "tower", seg=(20, 30))
# Dressing: crash-junction signals, dumpsters, signs, a fire, steam.
prop("Side", "traffic_light", (CE - 0.5, 0, SS - 0.5), rot=(0, 90, 0), color=CREAM)
prop("Side", "traffic_light", (CW + 0.5, 0, SN + 0.5), rot=(0, -90, 0), color=CREAM)
for x in range(-14, -120, -12):
    if abs(x - CROSS_X) < CROSS_HW + 3:
        continue
    prop("Side", "neon_sign_vertical", (x, R.uniform(4, 8), SN), rot=(0, 180, 0), color=R.choice(SIGN_COLS),
         glow=R.choice(SIGN_COLS), scale=1.5)
    prop("Side", "wall_lamp", (x + 6, 3.2, SS), rot=(0, 0, 0), color=DIM, glow=hexc("ffc27a"))
    omni("Lights", (x + 6, 3.0, SS - 0.7), hexc("ffc27a"), 1.0, 9.0)
prop("Side", "dumpster", (-20, 0, SS - 1.0), rot=(0, 180, 0), color=DIM)
prop("Side", "trash_bags", (-23, 0, SS - 0.8), rot=(0, 30, 0), color=DIM)
prop("Side", "dumpster", (CW + 1.2, 0, -830), rot=(0, -90, 0), color=DIM)
prop("Side", "oil_drum", (CE - 1.0, 0, -845), color=FIRE_ORANGE)
fire("Lights", (CE - 1.0, 0.9, -845))
prop("Side", "steam_vent", (CROSS_X + 3, 0.01, -925), color=DIM)
for z in (-830, -860, -900, -960, -1000):
    box("Side", "Lamp", (CE - 0.5, 6.2, z), (0.35, 0.12, 1.2), CREAM, glow=True, collide=False)
    omni("Lights", (CE - 1.2, 5.8, z), CREAM, 1.4, 14.0)
for z in range(-800, -1040, -60):
    billboard((CE - 0.4, R.uniform(12, 20), z), -90, 7.0, 3.5, R.choice(SIGN_COLS))

# SSR only in the side street and the cross street (the turn and the crash, where the car is slow;
# docs/rendering.md): elsewhere it costs too much; there the road reflects the dusk sky and lamp streaks.
SSR_ZONE = S.ext_res("Script", "res://scripts/world/ssr_zone.gd")
S.node("SsrZone", "Node", parent=".", props={"script": f'ExtResource("{SSR_ZONE}")',
                                              "region": "Rect2(-140, -1060, 132, 300)"})
S.node("StaticBatcher", parent=".", instance=BATCH, props={"prop_range": 60.0, "small_prop_range": 35.0, "kit_range": 65.0})
S.write("scenes/story/chase_level.tscn")
print(f"wrote scenes/story/chase_level.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings), "
      f"{neon_props.COUNT['props']} props")
