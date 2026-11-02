"""Shared helpers for the neon level generators (gen_district.py, gen_complex.py).

Usage:  import neon_gen; neon_gen.init(); from neon_gen import *
Helpers reference this module's scene `S`, so call init() before importing names.
"""
import importlib.util
import math
import random
from pathlib import Path

rng = random.Random(2026)
COUNT = {"boxes": 0}


def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def lerp_c(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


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


S = None
BOX = FLOOR_SHADER = WATER_SHADER = NAV = BATCH = MOVER = CYCLER = WAVES = ZONE = None


def init(seed=2026):
    """Fresh scene + the shared ext resources (order is stable, so output is stable)."""
    global S, BOX, FLOOR_SHADER, WATER_SHADER, NAV, BATCH, MOVER, CYCLER, WAVES, ZONE
    rng.seed(seed)
    COUNT["boxes"] = 0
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
    door = (side, a, b) opening in along-axis metres, or a list of them;
    glass_side = side drawn as a mullion grid."""
    doors = [] if door is None else ([door] if isinstance(door, tuple) else list(door))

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
        openings = sorted((d[1], d[2]) for d in doors if d[0] == side)
        segments = []
        cursor = a
        for da, db in openings:
            segments.append((cursor, da))
            cursor = db
            # Lintel over the door.
            mid = (da + db) / 2
            pos = (mid, 3.2, fixed) if along_x else (fixed, 3.2, mid)
            span = db - da
            box(parent, "Lintel", pos, (span, height - 3.2, thick) if along_x else (thick, height - 3.2, span), color, panel=0.6)
        segments.append((cursor, b))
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


def encounter(area, waves, color, trigger_pos, trigger_size, spawns, health=0.0):
    """A WaveSpawner that starts when the player enters its Trigger volume."""
    props = {
        "autostart": "false",
        "waves": "Array[int]([" + ", ".join(str(w) for w in waves) + "])",
        "enemy_color": f"Color({fmt(color)}, 1)",
    }
    if health:
        props["enemy_health"] = health
    n = S.node(f"{area}Encounter", parent="Encounters", instance=WAVES, props=props)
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
