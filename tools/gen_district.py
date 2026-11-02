"""Generates scenes/district/district.tscn: the full 150 x 150 m district.

Run from the project root:  python3 tools/gen_district.py
Layout and coordinates: docs/specs/08-district.md. Visual plan: docs/district-plan.html.
Re-running overwrites the scene, so edit this file, not the .tscn.
"""
import importlib.util
import math
import random
from pathlib import Path

rng = random.Random(2026)


def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def lerp_c(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


# --- Palettes (docs/district-plan.html) --------------------------------------
P = {
    "alley": [hexc("ff26d9"), hexc("9933ff"), hexc("1accff")],
    "club": [hexc("b026ff"), hexc("ff2e9a"), hexc("4dff6a")],
    "market": [hexc("ff4fa3"), hexc("ffb13b"), hexc("ff7a3d")],
    "hotel": [hexc("8c4dff"), hexc("3d7bff"), hexc("e8e4ff")],
    "rail": [hexc("39ff7a"), hexc("14d9c4"), hexc("c8ff3d")],
    "plaza": [hexc("ffd36b"), hexc("fff4d6"), hexc("2ee6ff")],
    "docks": [hexc("1e5bff"), hexc("ff8a1e"), hexc("7fe9ff")],
}
ENEMY = {
    "alley": hexc("ff5a1a"), "club": hexc("ffe53d"), "market": hexc("33e0ff"),
    "hotel": hexc("ffb020"), "rail": hexc("ff3da5"), "plaza": hexc("ff2e3d"),
    "docks": hexc("3dff8a"),
}
STREET = (0.45, 0.4, 0.6)


# --- Transform helpers ---------------------------------------------------------
def basis_rows(rx=0.0, ry=0.0, rz=0.0):
    """Godot Basis.from_euler (YXZ order), returned row-major as Godot writes it."""
    x, y, z = (math.radians(a) for a in (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    ry_m = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    rx_m = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    rz_m = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]

    def mul(a, b):
        return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

    return mul(mul(ry_m, rx_m), rz_m)


def xf(pos, rot=(0, 0, 0)):
    m = basis_rows(*rot)
    vals = [m[0][0], m[0][1], m[0][2], m[1][0], m[1][1], m[1][2], m[2][0], m[2][1], m[2][2], *pos]
    return "Transform3D(" + ", ".join(f"{v:.6g}" for v in vals) + ")"


def fmt(v):
    return ", ".join(f"{x:.6g}" for x in v)


# --- Scene writer --------------------------------------------------------------
class Scene:
    def __init__(self):
        self.ext = []
        self.sub = []
        self.nodes = []
        self.names = {}

    def ext_res(self, typ, path):
        rid = f"{len(self.ext) + 1}_r"
        self.ext.append(f'[ext_resource type="{typ}" path="{path}" id="{rid}"]')
        return rid

    def sub_res(self, typ, props):
        rid = f"S{len(self.sub) + 1}"
        lines = [f'[sub_resource type="{typ}" id="{rid}"]'] + [f"{k} = {v}" for k, v in props.items()]
        self.sub.append("\n".join(lines))
        return rid

    def unique(self, parent, name):
        key = (parent, name)
        n = self.names.get(key, 0)
        self.names[key] = n + 1
        return name if n == 0 else f"{name}{n + 1}"

    def node(self, name, typ=None, parent=".", instance=None, props=None, groups=None):
        name = self.unique(parent, name)
        head = f'[node name="{name}"'
        if typ:
            head += f' type="{typ}"'
        if parent is not None:
            head += f' parent="{parent}"'
        if instance:
            head += f' instance=ExtResource("{instance}")'
        if groups:
            head += " groups=[" + ", ".join(f'"{g}"' for g in groups) + "]"
        head += "]"
        lines = [head] + [f"{k} = {v}" for k, v in (props or {}).items()]
        self.nodes.append("\n".join(lines))
        return name

    def write(self, path):
        out = ["[gd_scene format=3]", ""] + self.ext + [""] + [s + "\n" for s in self.sub] + [n + "\n" for n in self.nodes]
        Path(path).write_text("\n".join(out))


S = Scene()
BOX = S.ext_res("PackedScene", "res://scenes/world/neon_box.tscn")
FLOOR_SHADER = S.ext_res("Shader", "res://shaders/neon_floor.gdshader")
WATER_SHADER = S.ext_res("Shader", "res://shaders/neon_water.gdshader")
NAV = S.ext_res("PackedScene", "res://scenes/world/nav_region.tscn")
BATCH = S.ext_res("PackedScene", "res://scenes/world/static_batcher.tscn")
MOVER = S.ext_res("Script", "res://scripts/world/ping_pong_mover.gd")
CYCLER = S.ext_res("Script", "res://scripts/world/color_cycler.gd")
WAVES = S.ext_res("PackedScene", "res://scenes/world/wave_spawner.tscn")
ZONE = S.ext_res("PackedScene", "res://scenes/world/area_zone.tscn")
CLUB = S.ext_res("Script", "res://scripts/district/club_controller.gd")
DANCE_SHADER = S.ext_res("Shader", "res://shaders/dance_floor.gdshader")
LINE_MAT = S.ext_res("Material", "res://assets/materials/neon_line.tres")

COUNT = {"boxes": 0}


def box(parent, name, pos, size, color, rot=(0, 0, 0), panel=0.0, glow=False, collide=True,
        thickness=None, dynamic=False):
    props = {"transform": xf(pos, rot), "size": f"Vector3({fmt(size)})", "line_color": f"Color({fmt(color)}, 1)"}
    if panel:
        props["panel_lines"] = panel
    if glow:
        props["solid_glow"] = "true"
    if not collide:
        props["collide"] = "false"
    if thickness:
        props["line_thickness"] = thickness
    COUNT["boxes"] += 1
    return S.node(name, parent=parent, instance=BOX, props=props, groups=["dynamic"] if dynamic else None)


def group(name, parent="."):
    return S.node(name, "Node3D", parent=parent)


def path_of(parent, name):
    return name if parent == "." else f"{parent}/{name}"


# --- Reusable builders ---------------------------------------------------------
def gradient(cols, t):
    """Sample a 3-colour palette at t in 0..1."""
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        return lerp_c(cols[0], cols[1], t * 2)
    return lerp_c(cols[1], cols[2], (t - 0.5) * 2)


def ring(parent, x0, x1, z0, z1, cols, heights, depth=6.0, seg=(8, 14), gaps=(), sides="nsew"):
    """Buildings along a block's edges, leaving gaps: gaps = [(side, a, b)] in along-axis metres."""
    def gap_hit(side, a, b):
        return any(s == side and a < gb and b > ga for s, ga, gb in gaps)

    def run(side, start, end, fixed, along_x):
        p = start
        while p < end - 0.5:
            length = min(rng.uniform(*seg), end - p)
            if end - (p + length) < 3:
                length = end - p
            a, b = p, p + length
            if not gap_hit(side, a, b):
                h = rng.uniform(*heights)
                mid = (a + b) / 2
                if along_x:
                    t = (mid - x0) / max(x1 - x0, 1)
                    pos = (mid, 0, fixed)
                    size = (length - 0.3, h, depth)
                else:
                    t = (fixed - x0) / max(x1 - x0, 1)
                    pos = (fixed, 0, mid)
                    size = (depth, h, length - 0.3)
                box(parent, "Bldg", pos, size, gradient(cols, t), panel=1.0)
            p = b

    if "n" in sides:
        run("n", x0, x1, z0 + depth / 2, True)
    if "s" in sides:
        run("s", x0, x1, z1 - depth / 2, True)
    zs = z0 + depth if "n" in sides else z0
    ze = z1 - depth if "s" in sides else z1
    if "w" in sides:
        run("w", zs, ze, x0 + depth / 2, False)
    if "e" in sides:
        run("e", zs, ze, x1 - depth / 2, False)


def shell(parent, x0, x1, z0, z1, height, color, door=None, glass_side=None, thick=0.5, ceiling=True):
    """Interior building shell from wall slabs (so walls render from inside).
    door = (side, a, b) opening in along-axis metres; glass_side = side drawn as a mullion grid."""
    def wall(side, fixed, a, b, along_x):
        if glass_side == side:
            span = b - a
            n = max(2, int(span / 3))
            for i in range(n + 1):
                p = a + span * i / n
                pos = (p, 0, fixed) if along_x else (fixed, 0, p)
                box(parent, "Mullion", pos, (0.15, height, 0.15), color)
            for y in (0.0, height / 3, 2 * height / 3, height - 0.15):
                pos = ((a + b) / 2, y, fixed) if along_x else (fixed, y, (a + b) / 2)
                size = (span, 0.15, 0.15) if along_x else (0.15, 0.15, span)
                box(parent, "Transom", pos, size, color, collide=(y == 0.0))
            # Invisible-ish glass stops the player: a thin collider slab.
            pos = ((a + b) / 2, 0, fixed) if along_x else (fixed, 0, (a + b) / 2)
            gname = S.node("Glass", "StaticBody3D", parent=parent, props={"transform": xf(pos)})
            shape = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt((span, height, 0.1) if along_x else (0.1, height, span))})"})
            S.node("Shape", "CollisionShape3D", parent=path_of(parent, gname),
                   props={"transform": xf((0, height / 2, 0)), "shape": f'SubResource("{shape}")'})
            return
        segments = [(a, b)]
        if door and door[0] == side:
            segments = [(a, door[1]), (door[2], b)]
            # Lintel over the door.
            mid = (door[1] + door[2]) / 2
            pos = (mid, 3.2, fixed) if along_x else (fixed, 3.2, mid)
            span = door[2] - door[1]
            box(parent, "Lintel", pos, (span, height - 3.2, thick) if along_x else (thick, height - 3.2, span), color, panel=0.6)
        for sa, sb in segments:
            if sb - sa < 0.05:
                continue
            mid = (sa + sb) / 2
            pos = (mid, 0, fixed) if along_x else (fixed, 0, mid)
            size = (sb - sa, height, thick) if along_x else (thick, height, sb - sa)
            box(parent, "Wall", pos, size, color, panel=0.6)

    wall("n", z0 + thick / 2, x0, x1, True)
    wall("s", z1 - thick / 2, x0, x1, True)
    wall("w", x0 + thick / 2, z0 + thick, z1 - thick, False)
    wall("e", x1 - thick / 2, z0 + thick, z1 - thick, False)
    if ceiling:
        box(parent, "Ceiling", ((x0 + x1) / 2, height, (z0 + z1) / 2), (x1 - x0, 0.4, z1 - z0), color, panel=0.5)


def floor_plane(name, x0, x1, z0, z1, col_a, col_b, y=0.004, energy=0.7, cell=2.0):
    mat = S.sub_res("ShaderMaterial", {
        "shader": f'ExtResource("{FLOOR_SHADER}")',
        "shader_parameter/line_color_a": f"Color({fmt(col_a)}, 1)",
        "shader_parameter/line_color_b": f"Color({fmt(col_b)}, 1)",
        "shader_parameter/gradient_start_x": x0,
        "shader_parameter/gradient_end_x": x1,
        "shader_parameter/line_energy": energy,
        "shader_parameter/cell_size": cell,
    })
    mesh = S.sub_res("PlaneMesh", {"material": f'SubResource("{mat}")', "size": f"Vector2({x1 - x0:g}, {z1 - z0:g})"})
    S.node(name, "MeshInstance3D", parent="Floors",
           props={"transform": xf(((x0 + x1) / 2, y, (z0 + z1) / 2)), "mesh": f'SubResource("{mesh}")', "cast_shadow": 0})


def collider(name, parent, pos, size, rot=(0, 0, 0)):
    """Invisible box collider centred on pos (ramps, barriers, ground)."""
    shape = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt(size)})"})
    n = S.node(name, "StaticBody3D", parent=parent, props={"transform": xf(pos, rot)})
    S.node("Shape", "CollisionShape3D", parent=path_of(parent, n), props={"shape": f'SubResource("{shape}")'})


# --- Root ------------------------------------------------------------------------
S.node("District", "Node3D", parent=None, groups=["navigation_source"])
group("Floors")

# Street floor (also the ground collider) + far shore; the canal is a gap between them.
floor_plane("Streets", -82, 82, -82, 58, STREET, STREET, y=0.0, energy=0.35, cell=3.0)
floor_plane("FarShore", -82, 82, 75, 95, P["docks"][0], P["docks"][2], y=0.0, energy=0.3, cell=3.0)
group("Ground")
collider("MainGround", "Ground", (0, -0.5, -12), (164, 1, 140))
collider("FarShoreGround", "Ground", (0, -0.5, 85), (164, 1, 20))
collider("CanalBed", "Ground", (0, -1.7, 66.5), (164, 1, 17))

# Area floors (visual only, slightly above the street floor).
floor_plane("AlleyFloor", -72, -30, -21, 21, P["alley"][0], P["alley"][2])
floor_plane("PlazaFloor", -21, 21, -21, 21, P["plaza"][0], P["plaza"][2])
floor_plane("MarketFloor", 30, 72, -21, 21, P["market"][0], P["market"][1])
floor_plane("HotelFloor", -21, 21, -72, -30, P["hotel"][0], P["hotel"][1])
floor_plane("RailFloor", -72, -30, -72, -30, P["rail"][0], P["rail"][1])
floor_plane("ClubFloor", 30, 72, -72, -30, P["club"][0], P["club"][1], energy=0.45)
floor_plane("DocksFloor", -72, 72, 30, 58, P["docks"][0], P["docks"][1], energy=0.5)

# Canal water.
water_mat = S.sub_res("ShaderMaterial", {"shader": f'ExtResource("{WATER_SHADER}")'})
water_mesh = S.sub_res("PlaneMesh", {"material": f'SubResource("{water_mat}")', "size": "Vector2(164, 17)"})
S.node("Water", "MeshInstance3D", parent="Floors",
       props={"transform": xf((0, -1.2, 66.5)), "mesh": f'SubResource("{water_mesh}")', "cast_shadow": 0})

# --- Perimeter ring (closes the world) ---------------------------------------------
group("Perimeter")
# North edge: rail | hotel | club colours.
for x0, x1, key in [(-82, -26, "rail"), (-26, 26, "hotel"), (26, 82, "club")]:
    ring("Perimeter", x0, x1, -82, -72, P[key], (18, 32), depth=10, sides="n")
# West edge: rail (north), alley (middle), docks (south).
for z0, z1, key in [(-72, -26, "rail"), (-26, 26, "alley"), (26, 68, "docks")]:
    ring("Perimeter", -82, -72, z0, z1, P[key], (16, 30), depth=10, sides="w")
for z0, z1, key in [(-72, -26, "club"), (-26, 26, "market"), (26, 68, "docks")]:
    ring("Perimeter", 72, 82, z0, z1, P[key], (16, 30), depth=10, sides="e")
# Far shore warehouses (unreachable backdrop).
ring("Perimeter", -82, 82, 76, 92, P["docks"], (8, 18), depth=12, seg=(12, 20), sides="n")

# --- The Alley (start) ----------------------------------------------------------------
group("Alley")
spec = importlib.util.spec_from_file_location("gen_test_room", Path(__file__).with_name("gen_test_room.py"))
test_room = importlib.util.module_from_spec(spec)
spec.loader.exec_module(test_room)
AX = -51.0
for name, pos, size, col, extra in test_room.BOXES:
    if name in ("FrontWall", "BackWall", "BackGate"):
        continue  # the alley opens onto the streets at both ends
    box("Alley", name, (pos[0] + AX, pos[1], pos[2]), size, col,
        panel=extra.get("panel_lines", 0.0), glow=extra.get("solid_glow", False),
        collide=extra.get("collide", True), thickness=extra.get("line_thickness"))
# Extend the alley walls to the block ends (test room covered z -18..12).
for zc, length in [(16.5, 9.0), (-19.5, 3.0)]:
    box("Alley", "L_Ext", (AX - 7.0, 0, zc), (4, rng.uniform(10, 14), length), P["alley"][0], panel=1.0)
    box("Alley", "R_Ext", (AX + 7.0, 0, zc), (4, rng.uniform(10, 14), length), P["alley"][2], panel=1.0)
# Fill the rest of the block (west of the alley, east of the alley).
ring("Alley", -72, AX - 9.5, -21, 21, P["alley"], (10, 18), depth=AX - 9.5 + 72, sides="w")
ring("Alley", AX + 9.5, -30, -21, 21, P["alley"], (10, 18), depth=-30 - (AX + 9.5), sides="e")
# Landmark: tall vertical sign at the north mouth of the alley.
box("Alley", "LandmarkSignFrame", (AX + 4.8, 4.0, -20.0), (0.3, 9.0, 1.4), P["alley"][2], collide=False)
box("Alley", "LandmarkSignPanel", (AX + 4.62, 4.4, -20.0), (0.05, 8.2, 1.0), hexc("ff6fb5"), glow=True, collide=False)

# --- Plaza (centre) -----------------------------------------------------------------
group("Plaza")
pc = P["plaza"]
box("Plaza", "TowerBase", (0, 0, 0), (6, 1.5, 6), pc[0], panel=0.5)
box("Plaza", "TowerShaft", (0, 1.5, 0), (3.6, 30, 3.6), pc[1], panel=1.0)
cyc = S.node("SignTower", "Node3D", parent="Plaza", props={
    "script": f'ExtResource("{CYCLER}")',
    "colors": "Array[Color]([" + ", ".join(f"Color({fmt(P[k][0])}, 1)" for k in ("alley", "market", "club", "hotel", "rail", "docks", "plaza")) + "])",
    "seconds_per_color": 2.5, "phase_step": 0.25})
for i, (dx, dz, ry) in enumerate([(0, 1.86, 0), (1.86, 0, 90), (0, -1.86, 180), (-1.86, 0, 270)]):
    box(path_of("Plaza", cyc), f"SignFace{i}", (dx, 6, dz), (2.6, 22, 0.08), pc[0], rot=(0, ry, 0),
        glow=True, collide=False, dynamic=True)
for k in range(8):
    th = math.radians(k * 45)
    yaw = -(k * 45 + 90)
    box("Plaza", "FountainRing", (6 * math.cos(th), 0, 6 * math.sin(th)), (4.9, 0.6, 0.6), pc[2], rot=(0, yaw, 0))
    th2 = math.radians(k * 45 + 22.5)
    box("Plaza", "Bench", (13 * math.cos(th2), 0, 13 * math.sin(th2)), (2.4, 0.5, 0.7), pc[1], rot=(0, -(k * 45 + 22.5 + 90), 0))
    box("Plaza", "Planter", (17.5 * math.cos(th), 0, 17.5 * math.sin(th)), (1.4, 0.9, 1.4), pc[0])
for sx in (-1, 1):
    for sz in (-1, 1):
        box("Plaza", "CornerTower", (sx * 17.5, 0, sz * 17.5), (7, rng.uniform(24, 32), 7), pc[0] if sx < 0 else pc[2], panel=1.0)

# --- Night Market (east) ------------------------------------------------------------
group("Market")
mc = P["market"]
ring("Market", 30, 72, -21, 21, mc, (9, 16), depth=6,
     gaps=[("w", -5, 5), ("n", 46, 56), ("s", 46, 56)])


def stall(parent, x, z, facing):
    """Market stall centred at (x, z); facing = +1 (south) or -1 (north)."""
    box(parent, "Counter", (x, 0, z), (2.8, 1.0, 1.4), mc[0])
    for dx in (-1.35, 1.35):
        for dz in (-0.65, 0.65):
            box(parent, "Post", (x + dx, 0, z + dz), (0.08, 2.4, 0.08), mc[0], collide=False, thickness=0.015)
    for side in (-1, 1):
        box(parent, "Roof", (x, 2.55, z + side * 0.45), (3.2, 0.06, 1.1), mc[0], rot=(side * 28, 0, 0), collide=False)
    for i in range(3):
        s = rng.uniform(0.3, 0.5)
        box(parent, "Produce", (x - 0.9 + i * 0.9, 1.0, z), (s, s * 0.8, s), rng.choice([mc[1], mc[2], hexc("ffe14d")]),
            rot=(0, rng.uniform(0, 90), 0), collide=False, thickness=0.012)
    box(parent, "Lantern", (x, 1.9, z + facing * 0.8), (0.25, 0.4, 0.25), mc[1], glow=True, collide=False)


for row_z, facing, xs in [(-10.5, 1, range(38, 66, 5)), (10.5, -1, range(38, 66, 5)), (0, 1, range(45, 62, 5))]:
    for x in xs:
        stall("Market", x + 0.5, row_z, facing)
# Torii gate at the west entrance.
for dz in (-3.2, 3.2):
    box("Market", "ToriiPillar", (32.5, 0, dz), (0.6, 5.2, 0.6), mc[1])
box("Market", "ToriiTop", (32.5, 5.2, 0), (0.8, 0.5, 9.4), mc[1])
box("Market", "ToriiTie", (32.5, 4.2, 0), (0.5, 0.35, 7.6), mc[1])
# Strings of lights across the aisles.
for z in (-5.5, 5.5):
    box("Market", "LightString", (51, 4.2, z), (30, 0.03, 0.03), mc[2], collide=False, thickness=0.01)
    for x in range(37, 66, 2):
        box("Market", "Bulb", (x, 4.05, z), (0.12, 0.12, 0.12), mc[1] if x % 4 else mc[0], glow=True, collide=False)

# --- Zenith Hotel (north centre) ----------------------------------------------------
group("Hotel")
hc = P["hotel"]
shell("Hotel", -15, 15, -52, -34, 9.0, hc[0], door=("s", -3, 3), glass_side="e")
box("Hotel", "Tower", (0, 0, -63), (24, 30, 14), hc[1], panel=1.0)
box("Hotel", "TowerLogo", (0, 31.5, -56), (2.4, 2.4, 0.2), hc[2], rot=(0, 0, 45), glow=True, collide=False)
# Lobby interior.
box("Hotel", "Reception", (0, 0, -48.5), (10, 1.1, 1.4), hc[0])
box("Hotel", "LogoDiamond", (0, 5.6, -51.7), (1.5, 1.5, 0.08), hc[2], rot=(0, 0, 45), glow=True, collide=False)
box("Hotel", "LogoBar", (0, 3.9, -51.7), (6, 0.35, 0.05), hc[2], glow=True, collide=False)
for x in (-7, -2.5, 2.5, 7):
    box("Hotel", "Pendant", (x, 6.2, -44), (0.25, 1.0, 0.25), hc[0], glow=True, collide=False)
    box("Hotel", "PendantWire", (x, 7.2, -44), (0.02, 1.8, 0.02), hc[0], collide=False, thickness=0.006)
for x, z in [(-13, -36), (13, -36), (-4, -36.2), (4, -36.2)]:
    box("Hotel", "Planter", (x, 0, z), (1.0, 0.9, 1.0), hc[1])
    for ang in (-22, 0, 22):
        box("Hotel", "Leaf", (x, 0.9, z), (0.1, 1.6, 0.4), hexc("9b7bff"), rot=(0, rng.uniform(0, 180), ang), collide=False, thickness=0.01)
# Lounge by the glass wall.
for z in (-46, -40):
    box("Hotel", "Sofa", (11.5, 0, z), (1.0, 0.8, 3.0), hc[1])
    box("Hotel", "Table", (9.8, 0, z), (1.2, 0.45, 1.2), hc[2])
    box("Hotel", "TableCube", (9.8, 0.45, z), (0.25, 0.25, 0.25), hexc("c06cff"), glow=True, collide=False)
# Stairs up to the west mezzanine.
# Steps are visual; an invisible ramp underneath makes them walkable (29 deg).
for i in range(10):
    box("Hotel", "Step", (-10.5, 0, -37.5 - i * 0.8), (3.0, 0.45 * (i + 1), 0.8), hc[0], collide=False)
collider("StairRamp", "Hotel", (-10.5, 2.25 - 0.1, -41.1), (3.0, 0.2, math.hypot(8, 4.5)), rot=(math.degrees(math.atan2(4.5, 8)), 0, 0))
box("Hotel", "Mezzanine", (-10.5, 4.2, -48.5), (9.0, 0.3, 7.0), hc[0], panel=0.4)
box("Hotel", "MezzRail", (-6.0, 5.4, -48.5), (0.06, 0.06, 7.0), hc[2], collide=False, thickness=0.01)
box("Hotel", "MezzGlass", (-6.0, 4.5, -48.5), (0.05, 0.9, 7.0), hc[2], thickness=0.006)
box("Hotel", "MezzSofa", (-13, 4.5, -49), (1.0, 0.8, 3.0), hc[1])

# --- Rail Yard (north-west) ---------------------------------------------------------
group("RailYard")
rc = P["rail"]
box("RailYard", "TrackDeck", (-72, 5.5, -51), (76, 0.5, 4), rc[1], panel=0.4)
box("RailYard", "TrackBuffer", (-34.5, 6.0, -51), (1.0, 1.2, 4), rc[2])
for x in range(-70, -33, 9):
    box("RailYard", "Pillar", (x, 0, -51), (1.0, 5.5, 1.0), rc[1])
for dz in (-0.75, 0.75):
    box("RailYard", "Rail", (-72, 6.0, -51 + dz), (76, 0.08, 0.08), rc[2], collide=False, thickness=0.02)
train = S.node("Train", "Node3D", parent="RailYard", props={
    "transform": xf((-130, 6.1, -51)), "script": f'ExtResource("{MOVER}")',
    "travel": "Vector3(78, 0, 0)", "duration": 7.0, "wait_at_end": 8.0, "wait_at_start": 22.0, "start_delay": 4.0})
for i in range(3):
    box(path_of("RailYard", train), f"Car{i}", (-12.2 * i, 0, 0), (11.6, 3.0, 3.0), rc[2], panel=0.8,
        collide=False, dynamic=True)
    box(path_of("RailYard", train), f"Windows{i}", (-12.2 * i, 1.6, 1.52), (9.5, 0.6, 0.04), rc[0], glow=True,
        collide=False, dynamic=True)
# Platform by the buffer stop.
box("RailYard", "Platform", (-44, 0, -56.5), (16, 1.0, 4), rc[1], panel=0.4)
# Signal gantry.
for dz in (-4, 4):
    box("RailYard", "GantryPost", (-60, 0, -51 + dz), (0.4, 9.5, 0.4), rc[0])
box("RailYard", "GantryBeam", (-60, 9.5, -51), (0.4, 0.4, 8.4), rc[0])
box("RailYard", "Signal", (-60, 8.6, -48.5), (0.3, 0.6, 0.3), rc[2], glow=True, collide=False)
# Container maze (north and south of the track).
for zc in (-66, -61.5, -40.5, -36):
    x = -70.0
    while x < -36:
        if rng.random() < 0.8:
            stack = rng.choice([1, 1, 2, 2, 3])
            for k in range(stack):
                box("RailYard", "Container", (x + 3, k * 2.6, zc), (6, 2.6, 2.5), rng.choice(rc), panel=0.3,
                    rot=(0, rng.choice([0, 0, 3, -3]), 0))
        x += rng.uniform(7, 9.5)
# Fence along the street sides with a gate.
for a, b in [(-72, -40), (-36, -30)]:
    box("RailYard", "Fence", ((a + b) / 2, 0, -30.5), (b - a, 2.2, 0.1), rc[1], thickness=0.012)
for a, b in [(-72, -56), (-50, -31)]:
    box("RailYard", "Fence", (-30.5, 0, (a + b) / 2), (0.1, 2.2, b - a), rc[1], thickness=0.012)

# --- Nightclub "PRISM" (north-east) ---------------------------------------------------
group("Nightclub")
cc = P["club"]
shell("Nightclub", 34, 68, -66, -38, 10.0, hexc("6a1fb0"), door=("s", 49, 53))
# Facade: vertical PRISM sign, triangle logo, queue rails, bouncer booth.
box("Nightclub", "PrismSignFrame", (40, 0.5, -37.3), (2.2, 19, 0.4), cc[0], collide=False)
box("Nightclub", "PrismSign", (40, 1.0, -37.05), (1.6, 18, 0.1), cc[1], glow=True, collide=False)
for rz in (0, 60, -60):
    off = {0: (0, -0.9), 60: (-0.78, 0.45), -60: (0.78, 0.45)}[rz]
    box("Nightclub", "Logo", (51 + off[0], 6.4 + off[1], -37.1), (3.0, 0.12, 0.08), cc[2], rot=(0, 0, rz), glow=True, collide=False)
for x in range(42, 49, 2):
    box("Nightclub", "QueuePost", (x, 0, -34.5), (0.1, 1.0, 0.1), cc[1], thickness=0.012)
box("Nightclub", "QueueRope", (45, 0.9, -34.5), (6, 0.05, 0.05), cc[1], collide=False, thickness=0.01)
box("Nightclub", "BouncerBooth", (55.5, 0, -35.5), (1.6, 2.4, 1.6), cc[0], panel=0.4)
# Interior: stage + DJ booth + speakers.
box("Nightclub", "Stage", (51, 0, -63), (14, 0.9, 4.4), cc[0], panel=0.4)
box("Nightclub", "DJBooth", (51, 0.9, -62.2), (4, 1.1, 1.2), cc[1])
box("Nightclub", "Decks", (51, 2.0, -62.2), (3.0, 0.08, 0.8), cc[2], glow=True, collide=False)
# Club controller (music, beat, strobe, lasers, speaker pulse, mirror ball, haze).
CX, CZ = 51.0, -52.0
club = S.node("ClubController", "Node3D", parent="Nightclub", props={"transform": xf((CX, 0, CZ)), "script": f'ExtResource("{CLUB}")'})
CP = f"Nightclub/{club}"
S.node("Strobe", "OmniLight3D", parent=CP, props={"transform": xf((0, 9, 0)), "light_energy": 0.0, "omni_range": 24.0,
                                                  "light_volumetric_fog_energy": 2.5, "shadow_enabled": "false"})
S.node("Pulse", "Node3D", parent=CP)
S.node("Lasers", "Node3D", parent=CP)
for fi, (fx, col) in enumerate([(-6, cc[2]), (6, cc[1])]):
    fan = S.node(f"Fan{fi}", "Node3D", parent=f"{CP}/Lasers", props={"transform": xf((fx, 9.4, -6))})
    beam_mesh = S.sub_res("BoxMesh", {"size": "Vector3(0.03, 0.03, 18)"})
    for bi in range(6):
        a = -30 + bi * 12
        dx, dz = 9 * math.sin(math.radians(a)), 9 * math.cos(math.radians(a))
        S.node(f"Beam{bi}", "MeshInstance3D", parent=f"{CP}/Lasers/{fan}", props={
            "transform": xf((dx, 0, dz), (0, a, 0)), "mesh": f'SubResource("{beam_mesh}")',
            "material_override": f'ExtResource("{LINE_MAT}")', "cast_shadow": 0,
            "instance_shader_parameters/line_color": f"Color({fmt(tuple(c * 2.2 for c in col))}, 1)"})
ball_mesh = S.sub_res("SphereMesh", {"radius": 0.45, "height": 0.9, "radial_segments": 10, "rings": 6})
S.node("MirrorBall", "MeshInstance3D", parent=CP, props={
    "transform": xf((0, 8.4, 0)), "mesh": f'SubResource("{ball_mesh}")', "material_override": f'ExtResource("{LINE_MAT}")',
    "cast_shadow": 0, "instance_shader_parameters/line_color": "Color(0.9, 0.85, 1, 1)"})
box(f"{CP}/MirrorBall", "BallWire", (0, 0.4, 0), (0.02, 1.2, 0.02), hexc("e8e4ff"), collide=False, thickness=0.006, dynamic=True)
dance_mat = S.sub_res("ShaderMaterial", {"shader": f'ExtResource("{DANCE_SHADER}")',
                                         "shader_parameter/color_a": f"Color({fmt(cc[0])}, 1)",
                                         "shader_parameter/color_b": f"Color({fmt(cc[1])}, 1)",
                                         "shader_parameter/color_c": f"Color({fmt(cc[2])}, 1)"})
dance_mesh = S.sub_res("PlaneMesh", {"material": f'SubResource("{dance_mat}")', "size": "Vector2(12, 12)"})
S.node("DanceFloor", "MeshInstance3D", parent=CP, props={"transform": xf((0, 0.02, 0)), "mesh": f'SubResource("{dance_mesh}")', "cast_shadow": 0})
fog_mat = S.sub_res("FogMaterial", {"density": 0.05, "albedo": "Color(0.75, 0.45, 1, 1)", "height_falloff": 0.15})
S.node("Haze", "FogVolume", parent=CP, props={"transform": xf((0, 5, 0)), "size": "Vector3(33, 10, 27)", "material": f'SubResource("{fog_mat}")'})
for x in (44.8, 57.2):
    box("Nightclub", "Speaker", (x, 0.9, -63.2), (1.6, 3.4, 1.4), cc[0], panel=0.3)
    for y in (1.9, 3.3):
        box(f"{CP}/Pulse", "Cone", (x - CX, 0.9 + y - 0.35, -62.45 - CZ), (0.7, 0.7, 0.06), cc[1], rot=(0, 0, 45),
            collide=False, thickness=0.012, dynamic=True)
# Bar along the east wall with glowing bottle shelves.
box("Nightclub", "Bar", (63.5, 0, -52), (1.2, 1.1, 16), cc[1])
box("Nightclub", "BackShelf", (67.2, 0, -52), (0.5, 3.2, 16), cc[0])
for y in (1.4, 2.2, 3.0):
    for z in range(-59, -44):
        if rng.random() < 0.7:
            box("Nightclub", "Bottle", (66.85, y, z + rng.uniform(-0.2, 0.2)), (0.1, 0.35, 0.1),
                rng.choice(cc), glow=True, collide=False, thickness=0.008)
# VIP mezzanine along the west wall + stairs along the south wall.
box("Nightclub", "VIPDeck", (37.3, 4.2, -52), (5.4, 0.3, 27.4), cc[0], panel=0.4)
box("Nightclub", "VIPRail", (40.0, 5.4, -53.5), (0.06, 0.06, 24.0), cc[2], collide=False, thickness=0.01)
box("Nightclub", "VIPGlass", (40.0, 4.5, -53.5), (0.05, 0.9, 24.0), cc[2], thickness=0.006)
for i in range(10):
    box("Nightclub", "Step", (46.0 - i * 0.6, 0, -39.6), (0.6, 0.45 * (i + 1), 2.0), cc[0], collide=False)
collider("StairRamp", "Nightclub", (43.3, 2.25 - 0.1, -39.6), (math.hypot(6, 4.5), 0.2, 2.0), rot=(0, 0, -math.degrees(math.atan2(4.5, 6))))
for z in (-60, -52, -44):
    box("Nightclub", "VIPSofa", (35.6, 4.5, z), (1.0, 0.8, 3.0), cc[1])
# Dance-floor frame (tiles are the DanceFloor shader under the controller).
for dx, dz, sx, sz in [(0, -6.1, 12.4, 0.1), (0, 6.1, 12.4, 0.1), (-6.1, 0, 0.1, 12.2), (6.1, 0, 0.1, 12.2)]:
    box("Nightclub", "DanceFloorEdge", (51 + dx, 0, -52 + dz), (sx, 0.05, sz), cc[1], glow=True, collide=False)

# --- Docks & Canal (south) ------------------------------------------------------------
group("Docks")
dc = P["docks"]
for x in (-58, -30, -2, 26, 54):
    w = rng.uniform(15, 18)
    box("Docks", "Warehouse", (x, 0, 37), (w, 9, 12), dc[0], panel=1.0)
    box("Docks", "Roof", (x, 9, 37), (w, 0.4, 12.4), dc[0])
    box("Docks", "DoorStrip", (x, 5.2, 43.05), (5, 0.25, 0.1), dc[1], glow=True, collide=False)
    box("Docks", "Door", (x, 0, 43.0), (5, 5, 0.1), dc[1], panel=0.3)
for x in range(-70, 71, 6):
    box("Docks", "Bollard", (x, 0, 56.8), (0.4, 0.6, 0.4), dc[1])
box("Docks", "Railing", (0, 1.0, 57.6), (144, 0.06, 0.06), dc[2], collide=False, thickness=0.012)
for x in range(-72, 73, 4):
    box("Docks", "RailPost", (x, 0, 57.6), (0.06, 1.0, 0.06), dc[2], collide=False, thickness=0.01)
box("Docks", "QuayWall", (0, -1.2, 58.25), (144, 1.2, 0.5), dc[0], panel=0.5)
collider("CanalBarrier", "Docks", (0, 1.5, 58.2), (150, 3, 0.4))
# Gantry crane spanning the canal.
for z in (55, 79):
    for x in (4, 12):
        box("Docks", "CraneLeg", (x, 0 if z < 70 else 0, z), (1.0, 20, 1.0), dc[1])
for x in (4, 12):
    box("Docks", "CraneBeam", (x, 20, 66), (1.0, 1.0, 32), dc[1])
for z in (52, 66, 80):
    box("Docks", "CraneTie", (8, 20, z), (9, 0.8, 0.8), dc[1])
box("Docks", "Trolley", (8, 18.6, 63), (3, 1.4, 2.4), dc[1], panel=0.4)
box("Docks", "Cable", (8, 9.6, 63), (0.04, 9, 0.04), dc[2], collide=False, thickness=0.01)
box("Docks", "Hook", (8, 8.6, 63), (0.6, 1.0, 0.3), dc[2], glow=True, collide=False)
# Moored boats.
for x, z in [(-40, 64), (-15, 68), (35, 65)]:
    box("Docks", "Hull", (x, -1.0, z), (10, 1.4, 3.4), dc[0], panel=0.3)
    box("Docks", "Cabin", (x - 1.5, 0.4, z), (4, 2.0, 2.6), dc[2], panel=0.3)
    box("Docks", "CabinLight", (x - 1.5, 1.6, z + 1.32), (2.8, 0.25, 0.04), dc[1], glow=True, collide=False)

# --- Encounters + area zones ------------------------------------------------------------
def encounter(area, waves, color, trigger_pos, trigger_size, spawns):
    """A WaveSpawner that starts when the player enters its Trigger volume."""
    n = S.node(f"{area}Encounter", parent="Encounters", instance=WAVES, props={
        "autostart": "false",
        "waves": "Array[int]([" + ", ".join(str(w) for w in waves) + "])",
        "enemy_color": f"Color({fmt(color)}, 1)",
    })
    path = f"Encounters/{n}"
    trig = S.node("Trigger", "Area3D", parent=path, props={"transform": xf(trigger_pos)})
    shape = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt(trigger_size)})"})
    S.node("Shape", "CollisionShape3D", parent=f"{path}/{trig}", props={"shape": f'SubResource("{shape}")'})
    for i, sp in enumerate(spawns):
        S.node(f"Spawn{i + 1}", "Marker3D", parent=path, props={"transform": xf(sp)})


def zone(label, color, x0, x1, z0, z1):
    n = S.node(label.replace(" ", "").replace('"', "") + "Zone", parent="Zones", instance=ZONE, props={
        "transform": xf(((x0 + x1) / 2, 4, (z0 + z1) / 2)),
        "area_name": f'"{label}"', "color": f"Color({fmt(color)}, 1)"})
    shape = S.sub_res("BoxShape3D", {"size": f"Vector3({x1 - x0:g}, 8, {z1 - z0:g})"})
    S.node("Shape", "CollisionShape3D", parent=f"Zones/{n}", props={"shape": f'SubResource("{shape}")'})


group("Encounters")
encounter("Alley", [2, 3], ENEMY["alley"], (-51, 1.5, -3), (9, 3, 4),
          [(-51, 0, -16), (-48.5, 0, -12), (-53.5, 0, -11)])
encounter("Market", [3, 3], ENEMY["market"], (35.5, 1.5, 0), (4, 3, 8),
          [(63, 0, -5), (63, 0, 5), (50, 0, -5.2), (50, 0, 5.2)])
encounter("Plaza", [3, 4, 4], ENEMY["plaza"], (0, 1.5, 0), (18, 3, 18),
          [(-25.5, 0, -25.5), (25.5, 0, -25.5), (25.5, 0, 25.5), (-25.5, 0, 25.5), (5, 0, -15)])
encounter("Hotel", [2, 3], ENEMY["hotel"], (0, 1.5, -37.5), (10, 3, 4),
          [(-10.5, 4.5, -50), (8, 0, -48), (-3, 0, -46), (11, 0, -36.5)])
encounter("RailYard", [3, 3], ENEMY["rail"], (-50, 1.5, -51), (34, 3, 7),
          [(-66, 0, -48.5), (-56, 0, -53.5), (-44, 1, -56.5), (-64, 0, -53.5)])
encounter("Nightclub", [3, 4], ENEMY["club"], (51, 1.5, -41), (6, 3, 4),
          [(51, 0, -55), (37, 4.5, -58), (37, 4.5, -46), (60.5, 0, -58)])
encounter("Docks", [3, 4], ENEMY["docks"], (0, 1.5, 50), (140, 3, 12),
          [(-45, 0, 52), (15, 0, 50), (45, 0, 52), (-15, 0, 53)])

group("Zones")
zone("The Alley", P["alley"][0], -72, -30, -21, 21)
zone("Plaza", P["plaza"][0], -21, 21, -21, 21)
zone("Night Market", P["market"][0], 30, 72, -21, 21)
zone("Zenith Hotel", P["hotel"][2], -21, 21, -72, -30)
zone("Rail Yard", P["rail"][0], -72, -30, -72, -30)
zone("PRISM", P["club"][1], 30, 72, -72, -30)
zone("Docks", P["docks"][2], -72, 72, 30, 58)

# --- Navigation + batching -------------------------------------------------------------
S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH)

S.write("scenes/district/district.tscn")
print(f"wrote scenes/district/district.tscn: {COUNT['boxes']} boxes")
