"""Shared helpers for the neon level generators (gen_district.py, gen_complex.py).

Usage:  import neon_gen; neon_gen.init(); from neon_gen import *
Helpers reference this module's scene `S`, so call init() before importing names.
"""
import importlib.util
import math
import random
from pathlib import Path

rng = random.Random(2026)
COUNT = {"boxes": 0, "kit": 0}

# KitBuilding styles (scripts/world/kit_building.gd, docs/specs/14-building-kit.md).
STYLES = {"tenement": 0, "shop": 1, "tower": 2, "warehouse": 3, "house": 4, "wall": 5, "interior": 6}
# Face bits: +Z, -Z, +X, -X.
PZ, NZ, PX, NX = 1, 2, 4, 8
ALL_FACES = 15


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
BOX = FLOOR_SHADER = WATER_SHADER = NAV = BATCH = MOVER = CYCLER = WAVES = ZONE = KIT = None
PAVING_SHADER = None  # registered on first use, so scenes without it keep stable ids


def init(seed=2026):
    """Fresh scene + the shared ext resources (order is stable, so output is stable)."""
    global S, BOX, FLOOR_SHADER, WATER_SHADER, NAV, BATCH, MOVER, CYCLER, WAVES, ZONE, KIT, PAVING_SHADER
    rng.seed(seed)
    PAVING_SHADER = None
    COUNT["boxes"] = 0
    COUNT["kit"] = 0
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
    KIT = S.ext_res("Script", "res://scripts/world/kit_building.gd")



def box(parent, name, pos, size, color, rot=(0, 0, 0), panel=0.0, glow=False, collide=True,
        thickness=None, dynamic=False, surface=None):
    """surface: footstep surface metadata on the box's StaticBody (metal, tile, grass, wood; spec 18)."""
    props = {"transform": xf(pos, rot), "size": f"Vector3({fmt(size)})", "line_color": f"Color({fmt(color)}, 1)"}
    if panel:
        props["panel_lines"] = panel
    if glow:
        props["solid_glow"] = "true"
    if not collide:
        props["collide"] = "false"
    if thickness:
        props["line_thickness"] = thickness
    if surface:
        props["metadata/surface"] = f'"{surface}"'
    COUNT["boxes"] += 1
    return S.node(name, parent=parent, instance=BOX, props=props, groups=["dynamic"] if dynamic else None)


def kit_seed(pos, size):
    """Stable per-building seed from its placement (never touches the layout rng)."""
    v = (round(pos[0] * 10), round(pos[1] * 10), round(pos[2] * 10), round(size[0] * 10), round(size[1] * 10))
    h = 1469598103
    for x in v:
        h = ((h ^ (x & 0xFFFFFFFF)) * 16777619) & 0x3FFFFFFF
    return h


def kit(parent, name, pos, size, color, style, faces=ALL_FACES, accent=None, lit=0.25, roof=True, panel=0.15,
        rot=(0, 0, 0), clear=None, outer=None, thickness=None):
    """A KitBuilding: a NeonBox (box collision + silhouette) dressed with facade pieces.
    style: key of STYLES; faces: bitmask of PZ/NZ/PX/NX; clear = (x0, x1, top) along-face
    range kept free of pieces; outer = (style, faces) second layout on other faces."""
    props = {"transform": xf(pos, rot), "script": f'ExtResource("{KIT}")', "size": f"Vector3({fmt(size)})",
             "line_color": f"Color({fmt(color)}, 1)", "kit_style": STYLES[style], "kit_faces": faces,
             "kit_seed": kit_seed(pos, size)}
    if panel:
        props["panel_lines"] = panel
    if thickness:
        props["line_thickness"] = thickness
    if accent is not None:
        props["accent_color"] = f"Color({fmt(accent)}, 1)"
    if lit != 0.25:
        props["lit_ratio"] = lit
    if not roof:
        props["kit_roof"] = "false"
    if clear is not None:
        props["kit_clear"] = f"Vector3({fmt(clear)})"
    if outer is not None:
        props["outer_style"] = STYLES[outer[0]]
        props["outer_faces"] = outer[1]
    COUNT["boxes"] += 1
    COUNT["kit"] += 1
    return S.node(name, "StaticBody3D", parent=parent, props=props)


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


# Face bits per ring side: (outward = away from the block centre, inward).
RING_FACES = {"n": (NZ, PZ), "s": (PZ, NZ), "w": (NX, PX), "e": (PX, NX)}


def ring(parent, x0, x1, z0, z1, cols, heights, depth=6.0, seg=(8, 14), gaps=(), sides="nsew",
         style=None, faces="both", accent=None, lit=0.25, tower_above=None, ends=True):
    """Buildings along a block's edges, leaving gaps: gaps = [(side, a, b)] in along-axis metres.
    style (a STYLES key) dresses them with the building kit on the "out", "in" or "both"
    faces (relative to the block); tower_above = height above which style becomes "tower";
    ends dresses the end faces at the run ends and next to gaps."""
    def gap_hit(side, a, b):
        return any(s == side and a < gb and b > ga for s, ga, gb in gaps)

    def face_bits(side, a, b, start, end, along_x, prev_gap, next_gap):
        out_bit, in_bit = RING_FACES[side]
        bits = (out_bit if faces in ("out", "both") else 0) | (in_bit if faces in ("in", "both") else 0)
        if ends:
            if a <= start + 0.01 or prev_gap:
                bits |= NX if along_x else NZ
            if b >= end - 0.01 or next_gap:
                bits |= PX if along_x else PZ
        return bits

    def run(side, start, end, fixed, along_x):
        p = start
        prev_gap = False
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
                if style is None:
                    box(parent, "Bldg", pos, size, gradient(cols, t), panel=1.0)
                else:
                    st = "tower" if tower_above is not None and h > tower_above else style
                    next_gap = gap_hit(side, b, b + 0.6)
                    kit(parent, "Bldg", pos, size, gradient(cols, t), st,
                        faces=face_bits(side, a, b, start, end, along_x, prev_gap, next_gap), accent=accent, lit=lit)
                prev_gap = False
            else:
                prev_gap = True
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


# Face bits per shell wall: (inside the room, outside).
SHELL_FACES = {"n": (PZ, NZ), "s": (NZ, PZ), "w": (PX, NX), "e": (NX, PX)}


def shell(parent, x0, x1, z0, z1, height, color, door=None, glass_side=None, thick=0.5, ceiling=True,
          trim="interior", outside=None, accent=None, lit=0.25, clear=None, y0=0.0):
    """Interior building shell from wall slabs (so walls render from inside).
    door = (side, a, b) opening in along-axis metres, or a list of them;
    glass_side = side(s) drawn as a mullion grid ("n", or several: "nwe").
    y0 = floor height (a room on an upper floor).
    trim = kit style for the inside faces (None = plain boxes); outside = {side: style}
    dresses the outside faces too; clear = {side: (a, b, top)} along-axis world range
    kept free of kit pieces on that wall."""
    doors = [] if door is None else ([door] if isinstance(door, tuple) else list(door))
    outside = outside or {}
    clear = clear or {}

    def wall_box(side, name, pos, size, along_x, mid):
        if trim is None and side not in outside:
            box(parent, name, pos, size, color, panel=0.6)
            return
        in_bit, out_bit = SHELL_FACES[side]
        c = None
        if side in clear:
            a, b, top = clear[side]
            # Along-face local x: faces +Z/-X run along +X/+Z, faces -Z/+X along -X/-Z.
            sign = 1 if in_bit in (PZ, NX) else -1
            lo, hi = sorted((sign * (a - mid), sign * (b - mid)))
            c = (lo, hi, top)
        st = trim if trim is not None else outside[side]
        bits = in_bit if trim is not None else out_bit
        outer = (outside[side], out_bit) if (trim is not None and side in outside) else None
        kit(parent, name, pos, size, color, st, faces=bits, accent=accent, lit=lit, roof=False,
            panel=0.0 if st == "interior" else 0.15, clear=c, outer=outer)

    def wall(side, fixed, a, b, along_x):
        if glass_side and side in glass_side:
            span = b - a
            n = max(2, int(span / 3))
            for i in range(n + 1):
                p = a + span * i / n
                pos = (p, y0, fixed) if along_x else (fixed, y0, p)
                box(parent, "Mullion", pos, (0.15, height, 0.15), color)
            for y in (0.0, height / 3, 2 * height / 3, height - 0.15):
                pos = ((a + b) / 2, y0 + y, fixed) if along_x else (fixed, y0 + y, (a + b) / 2)
                size = (span, 0.15, 0.15) if along_x else (0.15, 0.15, span)
                box(parent, "Transom", pos, size, color, collide=(y == 0.0))
            # Invisible-ish glass stops the player: a thin collider slab.
            pos = ((a + b) / 2, y0, fixed) if along_x else (fixed, y0, (a + b) / 2)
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
            pos = (mid, y0 + 3.2, fixed) if along_x else (fixed, y0 + 3.2, mid)
            span = db - da
            box(parent, "Lintel", pos, (span, height - 3.2, thick) if along_x else (thick, height - 3.2, span), color,
                panel=0.6 if trim is None else 0.0)
        segments.append((cursor, b))
        for sa, sb in segments:
            if sb - sa < 0.05:
                continue
            mid = (sa + sb) / 2
            pos = (mid, y0, fixed) if along_x else (fixed, y0, mid)
            size = (sb - sa, height, thick) if along_x else (thick, height, sb - sa)
            wall_box(side, "Wall", pos, size, along_x, mid)

    wall("n", z0 + thick / 2, x0, x1, True)
    wall("s", z1 - thick / 2, x0, x1, True)
    wall("w", x0 + thick / 2, z0 + thick, z1 - thick, False)
    wall("e", x1 - thick / 2, z0 + thick, z1 - thick, False)
    if ceiling:
        box(parent, "Ceiling", ((x0 + x1) / 2, y0 + height, (z0 + z1) / 2), (x1 - x0, 0.4, z1 - z0), color, panel=0.5)


def paving_shader():
    """The neon_paving shader's ext resource id, registered on first use."""
    global PAVING_SHADER
    if PAVING_SHADER is None:
        PAVING_SHADER = S.ext_res("Shader", "res://shaders/neon_paving.gdshader")
    return PAVING_SHADER


# --- Floor scheme (docs/rendering.md) ----------------------------------------------------
# Outdoors (roads, squares, open ground): line-free wet asphalt, floor_plane(paving=1).
# Sidewalks only: the dark floor with the glowing square grid, sidewalk() (kerbs included).
# Inside buildings: grid variants, floor_plane(variant=...) / interior_floor().
GRID_VARIANTS = {"grid": 0, "offset": 1, "panels": 2, "hex": 3, "major": 4}
# Interior presets for floor_plane(variant=<name>): shader variant + defaults. Explicit
# cell= / line_width= / params= arguments win over the preset.
INTERIOR = {
    "tile":    {"variant": "grid",   "cell": 1.0, "line_width": 0.022},                    # bathrooms, labs, servers
    "lobby":   {"variant": "panels", "cell": 3.0, "line_width": 0.03, "inset": 0.1},       # lobbies, halls
    "office":  {"variant": "major",  "cell": 4.0, "line_width": 0.035, "minor_div": 4.0},   # offices, open plan
    "plank":   {"variant": "offset", "cell": 0.5, "line_width": 0.014, "tile_aspect": 4.0, "tile_variation": 0.5},
    "brick":   {"variant": "offset", "cell": 0.6, "line_width": 0.02, "tile_aspect": 2.0, "tile_variation": 0.35},
    "hex":     {"variant": "hex",    "cell": 1.2, "line_width": 0.03},
    "service": {"variant": "panels", "cell": 2.0, "line_width": 0.04, "inset": 0.16, "minor_energy": 0.35},  # tunnels, back rooms
}
SIDEWALK = {"variant": "grid", "cell": 1.5, "line_width": 0.03, "tile_variation": 0.35, "surface_roughness": 0.07}
_GRID_PARAMS = ("inset", "minor_div", "minor_energy", "tile_aspect", "tile_variation", "surface_roughness",
                "light_streak")


def floor_plane(name, x0, x1, z0, z1, col_a, col_b, y=0.004, energy=0.7, cell=None, surface=None, paving=None,
                params=None, variant=None, line_width=None):
    """Visual floor. surface: footstep surface for this rect (group floor_surface; spec 18).
    Floor rects win over the ground collider's own surface when the feet are at their height.
    paving: None = the glowing grid (neon_floor); 0 flagstones, 1 wet asphalt (no lines,
    DECISIONS #27; the outdoor ground), 2 hex tiles, 3 matte grass (neon_paving).
    variant (grid only): a GRID_VARIANTS name/int ("grid", "offset", "panels", "hex", "major") or an
    INTERIOR preset ("tile", "lobby", "office", "plank", "brick", "hex", "service").
    cell: grid cell / paving scale in metres (default 2, or the preset's). line_width: grid line
    width in metres. params: extra shader parameters (Godot literals or numbers), e.g.
    {"puddle_amount": 0.0} or {"tile_variation": 0.4}."""
    shader = FLOOR_SHADER
    extra = {}
    pp = dict(params or {})
    if paving is not None:
        shader = paving_shader()
        extra = {"shader_parameter/pattern": paving}
    else:
        preset = {}
        if isinstance(variant, str) and variant in INTERIOR:
            preset = dict(INTERIOR[variant])
            variant = preset.pop("variant")
        elif isinstance(variant, dict):
            preset = dict(variant)
            variant = preset.pop("variant", None)
        if cell is None:
            cell = preset.pop("cell", None)
        else:
            preset.pop("cell", None)
        if line_width is None:
            line_width = preset.pop("line_width", None)
        else:
            preset.pop("line_width", None)
        for k, v in preset.items():
            pp.setdefault(k, v)
        v = GRID_VARIANTS.get(variant, variant) if variant is not None else 0
        if v:
            extra["shader_parameter/variant"] = v
        if line_width is not None:
            extra["shader_parameter/line_width"] = line_width
    extra.update({f"shader_parameter/{k}": v for k, v in pp.items()})
    mat = S.sub_res("ShaderMaterial", {
        "shader": f'ExtResource("{shader}")',
        **extra,
        "shader_parameter/line_color_a": f"Color({fmt(col_a)}, 1)",
        "shader_parameter/line_color_b": f"Color({fmt(col_b)}, 1)",
        "shader_parameter/gradient_start_x": x0,
        "shader_parameter/gradient_end_x": x1,
        "shader_parameter/line_energy": energy,
        "shader_parameter/cell_size": 2.0 if cell is None else cell,
    })
    mesh = S.sub_res("PlaneMesh", {"material": f'SubResource("{mat}")', "size": f"Vector2({x1 - x0:g}, {z1 - z0:g})"})
    props = {"transform": xf(((x0 + x1) / 2, y, (z0 + z1) / 2)), "mesh": f'SubResource("{mesh}")', "cast_shadow": 0}
    if surface:
        props["metadata/surface"] = f'"{surface}"'
    S.node(name, "MeshInstance3D", parent="Floors", props=props, groups=["floor_surface"] if surface else None)


def interior_floor(name, x0, x1, z0, z1, col_a, col_b=None, kind="lobby", y=0.006, energy=0.55, surface="tile",
                   **kw):
    """A floor inside a building: a grid variant from INTERIOR (kind) in the room's palette."""
    floor_plane(name, x0, x1, z0, z1, col_a, col_b or col_a, y=y, energy=energy, surface=surface, variant=kind, **kw)


def sidewalk(name, x0, x1, z0, z1, col_a, col_b=None, kerb="", kerb_color=None, energy=0.5, cell=None,
             variant=None, y=0.012, surface="concrete", kerb_h=0.14, kerb_w=0.25, parent="Floors", params=None):
    """A sidewalk: the dark glowing-grid floor (SIDEWALK preset) plus kerbs on the road sides.
    kerb: the edges that face a road, any of "n" (the z0 edge, -Z), "s" (z1, +Z), "w" (x0), "e" (x1).
    Kerbs are visual (no collision: the ground stays flat for the player and navigation)."""
    pre = dict(SIDEWALK)
    if variant is not None:
        pre = dict(INTERIOR[variant]) if isinstance(variant, str) and variant in INTERIOR else {"variant": variant}
    pre.update(params or {})
    floor_plane(name, x0, x1, z0, z1, col_a, col_b or col_a, y=y, energy=energy, cell=cell, surface=surface,
                variant=pre)
    kc = kerb_color or tuple(c * 0.7 for c in col_a)
    for side in kerb:
        if side in "ns":
            z = z0 if side == "n" else z1
            box(parent, "Kerb", ((x0 + x1) / 2, 0.0, z), (x1 - x0, kerb_h, kerb_w), kc, collide=False,
                thickness=0.008)
        else:
            x = x0 if side == "w" else x1
            box(parent, "Kerb", (x, 0.0, (z0 + z1) / 2), (kerb_w, kerb_h, z1 - z0), kc, collide=False,
                thickness=0.008)


def surface_area(name, x0, x1, z0, z1, surface, y=0.0, parent="Floors"):
    """An invisible footstep-surface rect (no floor plane): e.g. a tiled lobby inside a block."""
    S.node(name, "Node3D", parent=parent, groups=["floor_surface"], props={
        "transform": xf(((x0 + x1) / 2, y, (z0 + z1) / 2)),
        "metadata/surface": f'"{surface}"', "metadata/surface_size": f"Vector2({x1 - x0:g}, {z1 - z0:g})"})


def meta_last(key, value):
    """Adds `metadata/<key> = value` (a Godot literal) to the node written last (e.g. a prop)."""
    S.nodes[-1] += f"\nmetadata/{key} = {value}"


def surface_last(surface):
    """Footstep surface on the node written last (props are StaticBodies)."""
    meta_last("surface", f'"{surface}"')


_LOOP = {}


def loop_emitter(parent, name, pos, sound, volume_db=-12.0, unit_size=2.0, max_distance=0.0, motion=False,
                 full_speed=10.0):
    """A positional looping sound (LoopEmitter: buzz_neon, water_lap, train_rumble; spec 18)."""
    if S not in _LOOP:
        _LOOP.clear()
        _LOOP[S] = S.ext_res("Script", "res://scripts/audio/loop_emitter.gd")
    props = {"transform": xf(pos), "script": f'ExtResource("{_LOOP[S]}")', "sound": f'"{sound}"',
             "volume_db": volume_db, "unit_size": unit_size}
    if max_distance:
        props["max_distance"] = max_distance
    if motion:
        props["motion_gain"] = "true"
        props["full_speed"] = full_speed
    return S.node(name, "Node3D", parent=parent, props=props)


def collider(name, parent, pos, size, rot=(0, 0, 0), surface=None):
    """Invisible box collider centred on pos (ramps, barriers, ground). surface: footstep metadata."""
    shape = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt(size)})"})
    props = {"transform": xf(pos, rot)}
    if surface:
        props["metadata/surface"] = f'"{surface}"'
    n = S.node(name, "StaticBody3D", parent=parent, props=props)
    S.node("Shape", "CollisionShape3D", parent=path_of(parent, n), props={"shape": f'SubResource("{shape}")'})


def encounter(area, waves, color, trigger_pos, trigger_size, spawns, health=0.0,
              tiers=None, heavy_from=None, max_heavy=None, extra=None):
    """A WaveSpawner that starts when the player enters its Trigger volume.
    tiers = {"grunt": w, "armored": w, "heavy": w} enemy variant weights (spec 13).
    extra = more WaveSpawner properties as Godot literals (e.g. chatter lines, flee_chance)."""
    props = {
        "autostart": "false",
        "waves": "Array[int]([" + ", ".join(str(w) for w in waves) + "])",
        "enemy_color": f"Color({fmt(color)}, 1)",
    }
    if health:
        props["enemy_health"] = health
    if tiers:
        props["variant_weights"] = "Dictionary[String, float]({" + ", ".join(f'"{k}": {float(v)}' for k, v in tiers.items()) + "})"
    if heavy_from is not None:
        props["heavy_from_wave"] = heavy_from
    if max_heavy is not None:
        props["max_heavy_per_wave"] = max_heavy
    props.update(extra or {})
    n = S.node(f"{area}Encounter", parent="Encounters", instance=WAVES, props=props)
    path = f"Encounters/{n}"
    trig = S.node("Trigger", "Area3D", parent=path, props={"transform": xf(trigger_pos)})
    shape = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt(trigger_size)})"})
    S.node("Shape", "CollisionShape3D", parent=f"{path}/{trig}", props={"shape": f'SubResource("{shape}")'})
    for i, sp in enumerate(spawns):
        S.node(f"Spawn{i + 1}", "Marker3D", parent=path, props={"transform": xf(sp)})


def zone(label, color, x0, x1, z0, z1, ambience=None, banner=True, y0=0.0, height=8.0):
    """AreaZone: a HUD banner on entry and/or an ambience bed while inside (spec 18).
    banner=False makes a silent ambience-only zone; ambience "none" = no bed."""
    props = {"transform": xf(((x0 + x1) / 2, y0 + height / 2, (z0 + z1) / 2)),
             "area_name": f'"{label}"', "color": f"Color({fmt(color)}, 1)"}
    if not banner:
        props["show_banner"] = "false"
    if ambience:
        props["ambience"] = f'"{ambience}"'
    n = S.node(label.replace(" ", "").replace('"', "") + "Zone", parent="Zones", instance=ZONE, props=props)
    shape = S.sub_res("BoxShape3D", {"size": f"Vector3({x1 - x0:g}, {height:g}, {z1 - z0:g})"})
    S.node("Shape", "CollisionShape3D", parent=f"Zones/{n}", props={"shape": f'SubResource("{shape}")'})
