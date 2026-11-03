"""Generates scenes/missions/complex.tscn: the prologue government complex ("The Last Job").

Run from the project root:  PYTHONDONTWRITEBYTECODE=1 python3 tools/gen_complex.py
Layout, rooms, flow and music sync: docs/specs/09-prologue-complex.md.
Re-running overwrites the scene, so edit this file, not the .tscn.

Route (forward is mostly -Z):
  B  lobby (start)        x -20..20,  z 0..30, 12 m      the clerk, the alarm, the cutscene fight
  C  security corridor    x -3..3,    z -24..0           + guard office x 3..10
  D  server hall          x -18..18,  z -52..-24         exit west
  E  office floor         x -52..-18, z -52..-20         exit north
  H  elevator lobby       x -52..-16, z -72..-52         the glass elevator (60 m ride)
  U  sky lobby (y 60)     x -52..-16, z -84..-66
  F  executive corridor   x -38..-30, z -100..-84
  G  target office        x -52..-16, z -124..-100
Outside: a city grid of towers, streets with traffic streaks and lamps far below (non-walkable).
"""
import math
import random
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
SPAWN_DOOR = S.ext_res("Script", "res://scripts/world/spawn_door.gd")
FLICKER = S.ext_res("Script", "res://scripts/world/flicker.gd")
LANE = S.ext_res("Script", "res://scripts/world/traffic_lane.gd")
CITY_TRAFFIC = S.ext_res("Script", "res://scripts/world/city_traffic.gd")
CLERK = S.ext_res("Script", "res://scripts/story/clerk.gd")
CULL = S.ext_res("Script", "res://scripts/world/backdrop_cull.gd")
STORY = S.ext_res("Script", "res://scripts/story/prologue_story.gd")
LOBBY_GUARD = S.ext_res("PackedScene", "res://scenes/missions/lobby_guard.tscn")

WHITE = hexc("e6f2ff")
ICE = hexc("73d9ff")
STEEL = hexc("4073e6")
DEEP = hexc("2a4a9a")
ALARM = hexc("ff2633")
GOLD = hexc("ffd98c")
AMBER = hexc("ffb347")
ENEMY_SEC = hexc("ff7319")
ENEMY_ELITE = hexc("ffcc40")
MAG, VIO, CYAN, PINK = hexc("ff26d9"), hexc("9933ff"), hexc("1accff"), hexc("ff6fb5")
NEON = [MAG, CYAN, VIO, GOLD, PINK, hexc("39ffb0")]
TOP = 60.0  # executive level floor height (spec 09)
SX, SZ = -34.0, -63.0  # elevator shaft centre
FACE_N, FACE_S, FACE_W, FACE_E = 0, 180, 90, -90  # prop/door yaw: front faces -Z / +Z / -X / +X
R = neon_gen.rng

S.node("Complex", "Node3D", parent=None, groups=["navigation_source"])
for g in ("Floors", "Ground", "Rooms", "Doors", "Lights", "Waypoints", "Checkpoints"):
    group(g)
# The backdrop (city + front avenue) lives under City: its own StaticBatcher, kept out of the
# main one (group dynamic), hidden by BackdropCull in the windowless interiors.
S.node("City", "Node3D", parent=".", groups=["dynamic"])
group("Street", "City")  # moved under City/South by the backdrop post-pass


# =======================================================================================
# HELPERS
# =======================================================================================
def marker(parent, name, pos, yaw=0.0):
    return S.node(name, "Marker3D", parent=parent, props={"transform": xf(pos, (0, yaw, 0))})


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
    """A glowing tube (solid light), dynamic so Flicker can blink it."""
    box(parent, "Tube", pos, size, color, rot=rot, glow=True, collide=False, dynamic=True)


def flicker_tube(parent, name, pos, size, color, light_off=(0, -0.4, 0), energy=0.9, rng_=7.0, pattern="dying"):
    f = flicker(parent, name, pattern)
    tube(f"{parent}/{f}", pos, size, color)
    omni(f"{parent}/{f}", (pos[0] + light_off[0], pos[1] + light_off[1], pos[2] + light_off[2]), color, energy, rng_)


def label(parent, text, pos, yaw=0.0, size=96, px=0.006, color=WHITE, glow=1.8, name="Sign"):
    """Glowing sign lettering (Label3D, unshaded, HDR colour so it blooms)."""
    c = tuple(v * glow for v in color)
    return S.node(name, "Label3D", parent=parent, props={
        "transform": xf(pos, (0, yaw, 0)), "text": f'"{text}"', "font_size": size, "pixel_size": px,
        "modulate": f"Color({fmt(c)}, 1)", "outline_size": 0, "double_sided": "false"})


def seal(parent, pos, r, color, star=WHITE, yaw=0.0, glow=True):
    """The civic seal: a ring of eight blades around a diamond, on a wall facing +Z (yaw 0)."""
    th0 = math.radians(yaw)
    for k in range(8):
        th = math.radians(k * 45)
        dx, dy = r * math.cos(th), r * math.sin(th)
        p = (pos[0] + dx * math.cos(th0), pos[1] + dy, pos[2] - dx * math.sin(th0))
        box(parent, "Seal", p, (r * 0.8, r * 0.07, 0.05), color, rot=(0, yaw, k * 45 + 90 + 22.5), glow=glow,
            collide=False)
    box(parent, "SealStar", pos, (r * 0.55, r * 0.55, 0.04), star, rot=(0, yaw, 45), glow=glow, collide=False)


def door(name, x, z, width=4.0, axis_z=False, y=0.0):
    """Locked sliding door at a doorway (between two wall slabs)."""
    n = S.node(name, "Node3D", parent="Doors", props={
        "transform": xf((x, y, z)), "script": f'ExtResource("{DOOR_SCRIPT}")',
        "width": width, "axis_z": "true" if axis_z else "false"})
    size = (0.3, 3.2, width / 2) if axis_z else (width / 2, 3.2, 0.3)
    for leaf in ("LeafL", "LeafR"):
        box(f"Doors/{n}", leaf, (0, 0, 0), size, ALARM, panel=0.4, dynamic=True)
    strip = (0.12, 0.12, width + 0.4) if axis_z else (width + 0.4, 0.12, 0.12)
    box("Doors", f"{name}Strip", (x, y + 3.25, z), strip, ALARM, glow=True, collide=False)
    return n


def glass_wall(parent, side, fixed, a, b, y0, height, color, spacing=4.5, sill=0.35):
    """Floor-to-ceiling glass: slim mullions every `spacing` m, a sill and a head, a thin
    collider. Far less clutter than shell()'s mullion grid, so the city reads through it."""
    along_x = side in "ns"
    span = b - a
    n = max(1, round(span / spacing))
    for i in range(n + 1):
        p = a + span * i / n
        pos = (p, y0, fixed) if along_x else (fixed, y0, p)
        box(parent, "Mullion", pos, (0.1, height, 0.1), color, collide=False)
    for y, h in ((0.0, sill), (height - 0.12, 0.12)):
        pos = ((a + b) / 2, y0 + y, fixed) if along_x else (fixed, y0 + y, (a + b) / 2)
        box(parent, "Transom", pos, (span, h, 0.14) if along_x else (0.14, h, span), color, collide=False)
    pos = ((a + b) / 2, y0, fixed) if along_x else (fixed, y0, (a + b) / 2)
    gname = S.node("Glass", "StaticBody3D", parent=parent, props={"transform": xf(pos)})
    shape = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt((span, height, 0.12) if along_x else (0.12, height, span))})"})
    S.node("Shape", "CollisionShape3D", parent=path_of(parent, gname),
           props={"transform": xf((0, height / 2, 0)), "shape": f'SubResource("{shape}")'})


def room(parent, x0, x1, z0, z1, height, color, door=None, glass="", glass_color=None, y0=0.0, accent=None,
         lit=0.25, spacing=4.5, ceiling=True):
    """shell() for the solid walls, glass_wall() for the sides in `glass` (one call: shell builds
    the solid sides; the glass sides are passed to shell as full-width doors and then glazed)."""
    doors = [] if door is None else ([door] if isinstance(door, tuple) else list(door))
    thick = 0.5
    # shell() puts lintels over door openings (3.2 m up); glass sides are drawn separately, so
    # keep them out of shell entirely by building the four walls ourselves where glazed.
    if not glass:
        shell(parent, x0, x1, z0, z1, height, color, door=doors, y0=y0, accent=accent, lit=lit, ceiling=ceiling)
        return
    # Solid sides via shell on a "glass_side" basis would draw the busy grid, so: shell with
    # the glazed sides removed (glass_side draws nothing but its own grid), then our glass.
    shell_glass = "".join(s for s in "nswe" if s in glass)
    _shell_no_glass(parent, x0, x1, z0, z1, height, color, doors, shell_glass, y0, accent, lit, ceiling)
    gc = glass_color or color
    for s in glass:
        if s == "n":
            glass_wall(parent, "n", z0 + thick / 2, x0, x1, y0, height, gc, spacing)
        elif s == "s":
            glass_wall(parent, "s", z1 - thick / 2, x0, x1, y0, height, gc, spacing)
        elif s == "w":
            glass_wall(parent, "w", x0 + thick / 2, z0 + thick, z1 - thick, y0, height, gc, spacing)
        else:
            glass_wall(parent, "e", x1 - thick / 2, z0 + thick, z1 - thick, y0, height, gc, spacing)


def _shell_no_glass(parent, x0, x1, z0, z1, height, color, doors, skip, y0, accent, lit, ceiling):
    """shell() but the sides in `skip` are left open (glazed by the caller)."""
    mark = len(S.nodes)
    shell(parent, x0, x1, z0, z1, height, color, door=doors, glass_side=skip, y0=y0, accent=accent, lit=lit,
          ceiling=ceiling)
    # Drop the mullion grid shell() drew for the skipped sides (Mullion/Transom/Glass nodes).
    keep = []
    drop = {"Mullion", "Transom", "Glass", "Shape"}
    dropped_glass = set()
    for n in S.nodes[mark:]:
        head = n.split("\n", 1)[0]
        name = head.split('name="', 1)[1].split('"', 1)[0]
        base = name.rstrip("0123456789")
        par = head.split('parent="', 1)[1].split('"', 1)[0] if 'parent="' in head else ""
        if base in ("Mullion", "Transom", "Glass") and par == parent:
            if base == "Glass":
                dropped_glass.add(f"{parent}/{name}")
            continue
        if base == "Shape" and par in dropped_glass:
            continue
        keep.append(n)
    S.nodes[mark:] = keep


def spawn_door(enc, name, pos, yaw, width=1.6, walk_out=2.2, frame=STEEL, leaf=hexc("33415e")):
    """An inaccessible door enemies come out of (SpawnDoor, spec 21): pos on the wall face at
    floor level, yaw so its local -Z points out of the wall."""
    path = f"{enc}/" + S.node(name, "Marker3D", parent=enc, props={
        "transform": xf(pos, (0, yaw, 0)), "script": f'ExtResource("{SPAWN_DOOR}")',
        "width": width, "walk_out": walk_out})
    h = 2.4
    box(path, "Dark", (0, 0, 0.32), (width, h, 0.2), (0.04, 0.03, 0.06), collide=False)
    box(path, "Leaf", (0, 0, 0.06), (width, h, 0.08), leaf, panel=0.35, collide=False, dynamic=True)
    for x in (-width / 2 - 0.06, width / 2 + 0.06):
        box(path, "Jamb", (x, 0, 0.0), (0.12, h + 0.12, 0.16), frame, collide=False)
    box(path, "Lintel", (0, h, 0.0), (width + 0.24, 0.12, 0.16), frame, collide=False)
    box(path, "Lamp", (0, h + 0.22, -0.05), (0.5, 0.08, 0.08), ALARM, glow=True, collide=False, dynamic=True)


def lines(*ls):
    return "Array[String]([" + ", ".join(f'"{l}"' for l in ls) + "])"


def door_encounter(area, count, color, trigger_pos, trigger_size, doors, forward=(0, 0, -1), stagger=0.7,
                   min_ahead=5.0, **kw):
    """ONE group of `count` enemies filing out of `doors` [(name, pos, yaw, walk_out)] ahead of
    the player (DECISIONS #31): WaveSpawner with a single wave, stagger and route_forward."""
    extra = kw.pop("extra", {})
    extra.update({"stagger": stagger, "route_forward": f"Vector3({fmt(forward)})", "min_ahead": min_ahead,
                  "first_delay": 0.5})
    encounter(area, [count], color, trigger_pos, trigger_size, [], extra=extra, **kw)
    enc = f"Encounters/{area}Encounter"
    for name, pos, yaw, walk in doors:
        spawn_door(enc, name, pos, yaw, walk_out=walk)
    return enc


def fear(lines_, flee=0.0, speaker="RADIO"):
    out = {"on_start_lines": lines(*lines_)}
    if speaker != "RADIO":
        out["chatter_speaker"] = f'"{speaker}"'
    if flee:
        out["flee_chance"] = flee
    return out


# =======================================================================================
# THE CITY (backdrop; nothing out here collides)
# =======================================================================================
# A street grid around the complex block. Seen from the lobby glass (the front avenue, its
# traffic and the shopfronts across it) and above all from the 60 m executive level: rooftops
# below with neon edges and clutter, a few towers rising past you, streets of moving light,
# and a far skyline ring on the horizon.
VIEW = (-34.0, -95.0)  # the executive level, where the city is seen from
X_ROADS = [-264, -200, -136, -72, 37, 101, 165, 229]
Z_ROADS = [-335, -271, -207, -143, -79, -15, 43, 107, 171]
ROAD_W, WALK = 16.0, 4.0
CITY_X = (-300, 265)
CITY_Z = (-372, 208)
FRONT_Z = 43.0  # the front avenue (real cars)
CB = (-72, 37, -143, 43)  # the complex's own block (spans three z intervals)

floor_plane("CityGround", CITY_X[0] - 40, CITY_X[1] + 40, CITY_Z[0] - 40, CITY_Z[1] + 40, hexc("ff6fb5"),
            hexc("1accff"), y=-0.05, energy=0.4, paving=1)
# The complex's own grounds (the part the complex buildings stand on): one collider.
collider("Ground", "Ground", (-16, -0.5, -45), (110, 1, 180), surface="tile")


def city_box(pos, size, color, panel=0.25, glow=False, name="Bldg"):
    return box("City", name, pos, size, color, panel=panel, glow=glow, collide=False)


def city_kit(pos, size, color, style, faces, accent, lit=0.35):
    kit("City", "Bldg", pos, size, color, style, faces=faces, accent=accent, lit=lit)
    S.nodes[-1] += "\ncollide = false"


def roof_dressing(x, z, sx, sz, h, near):
    """Neon roof edges and rooftop clutter (read from above), sometimes a sign or a helipad."""
    c = R.choice(NEON)
    for dx, dz, ex, ez in ((0, sz / 2, sx, 0.12), (0, -sz / 2, sx, 0.12), (sx / 2, 0, 0.12, sz), (-sx / 2, 0, 0.12, sz)):
        box("City", "RoofEdge", (x + dx, h, z + dz), (ex, 0.12, ez), c, glow=True, collide=False)
    if not near:
        return
    for _ in range(R.randint(1, 3)):
        w, d = R.uniform(2, 5), R.uniform(2, 5)
        px = x + R.uniform(-sx / 2 + w, sx / 2 - w) if sx > 2 * w + 1 else x
        pz = z + R.uniform(-sz / 2 + d, sz / 2 - d) if sz > 2 * d + 1 else z
        city_box((px, h, pz), (w, R.uniform(1.2, 3.5), d), DEEP, panel=0.5, name="RoofBox")
    roll = R.random()
    if roll < 0.18 and min(sx, sz) > 18:
        # Helipad: a ring of glow segments and an H.
        r = min(sx, sz) * 0.32
        for k in range(12):
            a = math.radians(k * 30)
            box("City", "Helipad", (x + r * math.cos(a), h + 0.05, z + r * math.sin(a)), (r * 0.45, 0.06, 0.25),
                WHITE, rot=(0, -k * 30 + 90, 0), glow=True, collide=False)
        for dx in (-r * 0.3, r * 0.3):
            box("City", "HeliH", (x + dx, h + 0.05, z), (0.35, 0.06, r * 0.9), GOLD, glow=True, collide=False)
        box("City", "HeliH", (x, h + 0.05, z), (r * 0.6, 0.06, 0.35), GOLD, glow=True, collide=False)
    elif roll < 0.5:
        w = max(sx, sz) * R.uniform(0.35, 0.7)
        sign = (w, R.uniform(2.0, 4.5), 0.2) if sx > sz else (0.2, R.uniform(2.0, 4.5), w)
        box("City", "RoofSign", (x, h + 1.2, z), sign, R.choice(NEON), glow=True, collide=False)
        box("City", "RoofSignLeg", (x, h, z), (0.4, 1.2, 0.4), DEEP, collide=False)


def face_bands(x, z, sx, sz, h, toward, count, color):
    """Lit window bands on the face(s) toward `toward` (x, z)."""
    faces = []
    dx, dz = toward[0] - x, toward[1] - z
    faces.append("e" if dx > 0 else "w")
    faces.append("s" if dz > 0 else "n")
    for f in faces:
        for _ in range(count):
            by = R.uniform(0.08, 0.95) * h
            if f in "ns":
                bw = sx * R.uniform(0.3, 0.9)
                pos = (x + R.uniform(-(sx - bw) / 2, (sx - bw) / 2), by, z + (sz / 2 + 0.1) * (1 if f == "s" else -1))
                size = (bw, R.uniform(0.4, 1.2), 0.12)
            else:
                bw = sz * R.uniform(0.3, 0.9)
                pos = (x + (sx / 2 + 0.1) * (1 if f == "e" else -1), by, z + R.uniform(-(sz - bw) / 2, (sz - bw) / 2))
                size = (0.12, R.uniform(0.4, 1.2), bw)
            box("City", "Band", pos, size, color if R.random() < 0.75 else R.choice(NEON), glow=True, collide=False)


def vertical_sign(x, z, sx, sz, h, toward):
    """A tall blade sign on a corner toward the viewer."""
    fx = x + (sx / 2 + 0.6) * (1 if toward[0] > x else -1)
    fz = z + (sz / 2 - 1.5) * (1 if toward[1] > z else -1)
    hh = min(h * 0.45, 22)
    y = R.uniform(h * 0.25, h - hh - 2) if h - hh - 2 > h * 0.25 else h * 0.2
    box("City", "Blade", (fx, y, fz), (0.3, hh, 2.2), R.choice(NEON), glow=True, collide=False)
    box("City", "BladeFrame", (fx, y - 0.2, fz), (0.5, hh + 0.4, 2.6), DEEP, collide=False)


def building(x, z, sx, sz, h, color):
    d = math.hypot(x - VIEW[0], z - VIEW[1])
    near = d < 160
    if d < 105 and h < 58:
        style = R.choice(["tower", "tenement", "shop"]) if h < 30 else "tower"
        city_kit((x, 0, z), (sx, h, sz), color, style, ALL_FACES, R.choice(NEON), lit=0.3)
    else:
        city_box((x, 0, z), (sx, h, sz), color, panel=0.22 if d < 260 else 0.1)
        face_bands(x, z, sx, sz, h, VIEW, R.randint(2, 6) if h > 40 else R.randint(1, 3), R.choice(NEON))
    if h < 75 or near:
        roof_dressing(x, z, sx, sz, h, near and h < 75)
    if h > 70:
        box("City", "Mast", (x, h, z), (0.3, R.uniform(4, 12), 0.3), STEEL, collide=False)
        box("City", "Beacon", (x, h + 12.5, z), (0.7, 0.7, 0.7), ALARM, glow=True, collide=False)
        box("City", "Crown", (x, h - 1.2, z), (sx + 0.2, 0.25, sz + 0.2), R.choice(NEON), glow=True, collide=False)
    if d < 260 and R.random() < 0.35:
        vertical_sign(x, z, sx, sz, h, VIEW)


def height_for(x, z):
    """Rooftops below the 60 m executive level out to ~330 m (you look down across them onto
    the lit streets); the skyline proper stands beyond, plus a few hero towers (HERO)."""
    d = math.hypot(x - VIEW[0], z - VIEW[1])
    for hx, hz, hh in HERO:
        if abs(x - hx) < 14 and abs(z - hz) < 14:
            return hh
    if d < 110:
        return R.uniform(10, 34)
    if d < 210:
        return R.uniform(16, 50)
    if d < 330:
        return R.uniform(90, 135) if R.random() < 0.1 else R.uniform(22, 62)
    return R.uniform(70, 170) if R.random() < 0.45 else R.uniform(30, 70)


# Hero towers framing the views (west, north-west, north-east, east of the executive level).
HERO = [(-104, -175, 128.0), (40, -190, 112.0), (-170, -90, 104.0), (110, -100, 120.0)]


def fill_block(x0, x1, z0, z1):
    """Splits a block lot into 1-4 buildings with alleys between."""
    w, d = x1 - x0, z1 - z0
    nx = 2 if w > 26 and R.random() < 0.7 else 1
    nz = 2 if d > 26 and R.random() < 0.7 else 1
    gap = 3.0
    xs = [x0 + (w + gap) * i / nx for i in range(nx + 1)]
    zs = [z0 + (d + gap) * i / nz for i in range(nz + 1)]
    for i in range(nx):
        for j in range(nz):
            a0, a1 = xs[i], xs[i + 1] - gap
            b0, b1 = zs[j], zs[j + 1] - gap
            cx, cz = (a0 + a1) / 2, (b0 + b1) / 2
            t = (cx - CITY_X[0]) / (CITY_X[1] - CITY_X[0])
            col = gradient([hexc("3a5cff"), hexc("7a3aff"), hexc("ff3ad0")], t)
            building(cx, cz, a1 - a0, b1 - b0, height_for(cx, cz), col)


for xa, xb in zip(X_ROADS, X_ROADS[1:]):
    for za, zb in zip(Z_ROADS, Z_ROADS[1:]):
        if (xa, xb) == (CB[0], CB[1]) and CB[2] <= za and zb <= CB[3]:
            continue
        bx0, bx1 = xa + ROAD_W / 2, xb - ROAD_W / 2
        bz0, bz1 = za + ROAD_W / 2, zb - ROAD_W / 2
        # Kerb plinth: its edge lines outline the sidewalks from above.
        box("City", "Block", ((bx0 + bx1) / 2, 0, (bz0 + bz1) / 2), (bx1 - bx0, 0.15, bz1 - bz0), hexc("1f6f8a"),
            collide=False)
        fill_block(bx0 + WALK, bx1 - WALK, bz0 + WALK, bz1 - WALK)

# The complex's own block, outside the complex: an annex east of the tower (seen from the
# sky lobby's east glass, a helipad on its roof) and a low wing west of the office floor.
city_kit((7, 0, -95), (36, 22, 62), STEEL, "tower", NZ | PX | PZ, GOLD, lit=0.4)
roof_dressing(7, -95, 36, 62, 22, True)
for k in range(12):
    a = math.radians(k * 30)
    box("City", "Helipad", (7 + 8 * math.cos(a), 22.05, -95 + 8 * math.sin(a)), (3.6, 0.06, 0.25), WHITE,
        rot=(0, -k * 30 + 90, 0), glow=True, collide=False)
city_kit((-58, 0, -100), (8, 14, 50), STEEL, "tower", NX, GOLD, lit=0.4)
city_kit((25, 0, -38), (8, 16, 28), STEEL, "tower", PX | NZ, GOLD, lit=0.4)

# The far ring: tall silhouettes on the horizon with window bands and beacons.
for k in range(64):
    a = 2 * math.pi * k / 64 + R.uniform(-0.02, 0.02)
    r = R.uniform(430, 540)
    x, z = -20 + r * math.cos(a), -70 + r * math.sin(a)
    w, d, h = R.uniform(24, 50), R.uniform(24, 50), R.uniform(80, 270)
    col = gradient([hexc("1accff"), hexc("9933ff"), hexc("ff26d9")], (math.cos(a) + 1) / 2)
    city_box((x, 0, z), (w, h, d), col, panel=0.12, name="Far")
    face_bands(x, z, w, d, h, VIEW, R.randint(3, 7), R.choice(NEON))
    box("City", "Beacon", (x, h, z), (1.2, 1.2, 1.2), ALARM, glow=True, collide=False)
# Landmark: the tallest tower in town, due north of the office, a giant blade sign down it.
city_box((-30, 0, -300), (30, 290, 30), hexc("5a46ff"), panel=0.2, name="Landmark")
box("City", "LandmarkSign", (-30, 150, -284.7), (5, 120, 0.4), MAG, glow=True, collide=False)
box("City", "LandmarkCrown", (-30, 290, -300), (31, 2.0, 31), CYAN, glow=True, collide=False)
for y in range(40, 290, 18):
    box("City", "LandmarkBand", (-30, y, -284.8), (30.2, 0.5, 0.2), hexc("7aa0ff"), glow=True, collide=False)
# Hologram billboards: big glowing screens on towers facing the executive level.
for (x, y, z, w, hh, yaw, c) in ((-150, 70, -175, 22, 12, 60, CYAN), (90, 62, -170, 26, 13, -55, MAG),
                                 (-170, 55, -60, 20, 11, 90, GOLD), (110, 80, -60, 24, 12, -90, VIO)):
    box("City", "Billboard", (x, y, z), (w, hh, 0.3), c, rot=(0, yaw, 0), glow=True, collide=False)
    box("City", "BillboardFrame", (x, y - 0.4, z), (w + 1.0, hh + 0.8, 0.5), DEEP, rot=(0, yaw, 0), collide=False)

# Traffic streaks and street lamps on every road (the front avenue near the lobby has real
# cars instead, so its streaks stop short of the lobby view).
roads = []
for x in X_ROADS:
    roads.append((x, CITY_Z[0], x, CITY_Z[1]))
for z in Z_ROADS:
    if z == FRONT_Z:
        roads.append((CITY_X[0], z, -205, z))
        roads.append((205, z, CITY_X[1], z))
    elif CB[2] < z < CB[3]:  # cross streets stop at the complex block
        roads.append((CITY_X[0], z, CB[0], z))
        roads.append((CB[1], z, CITY_X[1], z))
    else:
        roads.append((CITY_X[0], z, CITY_X[1], z))
S.node("CityTraffic", "Node3D", parent="City", props={
    "script": f'ExtResource("{CITY_TRAFFIC}")',
    "roads": "PackedVector4Array(" + ", ".join(fmt(r) for r in roads) + ")"})

# --- The front avenue (seen through the lobby glass) ----------------------------------------
sidewalk("FrontWalk", -200, 200, 30, 35, hexc("1f6f8a"), hexc("2a4a9a"), kerb="s", energy=0.35, cell=1.5)  # docs/rendering.md
sidewalk("FarWalk", -200, 200, 51, 56, hexc("1f6f8a"), hexc("2a4a9a"), kerb="n", energy=0.35, cell=1.5)
floor_plane("FrontRoad", -200, 200, 35, 51, AMBER, WHITE, y=0.0, paving=1)
for z in (35.0, 51.0):
    box("City/Street", "Kerb", (0, 0.0, z), (400, 0.14, 0.25), hexc("6a6a80"), collide=False, thickness=0.008)
x = -198.0
while x < 198:
    box("City/Street", "Dash", (x, 0.005, 43.0), (2.5, 0.01, 0.12), (0.55, 0.55, 0.6), glow=True, collide=False)
    x += 6.0
for i, z in enumerate((37.2, 40.8)):
    S.node(f"LaneEB{i + 1}", "Node3D", parent="City/Street", props={
        "transform": xf((-215, 0, z), (0, -90, 0)), "script": f'ExtResource("{LANE}")', "length": 430.0,
        "interval": f"Vector2({2.6 + i:g}, {6.0 + i:g})"}, groups=["dynamic"])
for i, z in enumerate((45.2, 48.8)):
    S.node(f"LaneWB{i + 1}", "Node3D", parent="City/Street", props={
        "transform": xf((215, 0, z), (0, 90, 0)), "script": f'ExtResource("{LANE}")', "length": 430.0,
        "interval": f"Vector2({3.0 + i:g}, {6.5 + i:g})"}, groups=["dynamic"])
for x in range(-36, 40, 12):
    prop("City/Street", "lamp_post", (x, 0, 34.3), rot=(0, FACE_S, 0), color=hexc("8a7a6a"), glow=AMBER, collide=False)
    prop("City/Street", "lamp_post", (x + 6, 0, 51.8), rot=(0, FACE_N, 0), color=hexc("8a7a6a"), glow=AMBER,
         collide=False)
for x in range(-30, 31, 3):
    if abs(x) > 4:
        prop("City/Street", "bollard", (x, 0, 31.0), color=ICE, collide=False)
omni("City/Street", (0, 6, 33), AMBER, 1.6, 16)
omni("City/Street", (-24, 6, 33), AMBER, 1.2, 14)
omni("City/Street", (24, 6, 33), AMBER, 1.2, 14)
for (px, name, yaw, col) in ((-9, "street_bin", FACE_S, AMBER), (11, "hydrant", 0, MAG), (16, "street_sign", FACE_S, CYAN),
                             (-17, "vending_machine", FACE_S, CYAN)):
    prop("City/Street", name, (px, 0, 33.6), rot=(0, yaw, 0), color=col, glow=col if name == "vending_machine" else None,
         collide=False)
# Crosswalk and signals in front of the entrance.
for i in range(8):
    box("City/Street", "Zebra", (0, 0.004, 36.0 + i * 2.0), (5.0, 0.01, 0.9), (0.2, 0.2, 0.25), glow=True, collide=False)
prop("City/Street", "traffic_light", (-4.5, 0, 34.6), rot=(0, FACE_S, 0), color=hexc("8a8aa0"), glow=AMBER, collide=False)
prop("City/Street", "traffic_light", (4.5, 0, 51.4), rot=(0, FACE_N, 0), color=hexc("8a8aa0"), glow=AMBER, collide=False)
# Across the avenue: shopfronts and towers facing the lobby, signs and awnings.
p = -60.0
while p < 60:
    w = R.uniform(9, 15)
    h = R.uniform(14, 30) if abs(p) < 30 else R.uniform(20, 46)
    city_kit((p + w / 2, 0, 63.0), (w - 0.4, h, 14), gradient([hexc("6a3dff"), hexc("ff3ad0"), hexc("2ab8ff")],
             (p + 60) / 120), "shop" if h < 26 else "tower", NZ, R.choice(NEON), lit=0.45)
    if R.random() < 0.7:
        prop("City/Street", R.choice(["neon_sign_box", "neon_sign_vertical"]), (p + w / 2, R.uniform(4.5, 8), 55.9),
             rot=(0, FACE_S + 180, 0), color=R.choice(NEON), glow=R.choice(NEON), scale=1.8)
    p += w
for x in (-28, -6, 14, 32):
    omni("City/Street", (x, 4, 54), R.choice(NEON), 1.4, 12)

# =======================================================================================
# B: THE LOBBY (start)
# =======================================================================================
BP = "Rooms/" + group("Lobby", "Rooms")
interior_floor("LobbyFloor", -20, 20, 0, 30, ICE, STEEL, kind="lobby", energy=0.45, cell=2.5)
room(BP, -20, 20, 0, 30, 12.0, STEEL, door=("n", -2, 2), glass="s", glass_color=WHITE, spacing=5.0,
     accent=ICE)
# Entrance vestibule (behind Rhett): glass doors in a lit portal.
for sx in (-1, 1):
    box(BP, "PortalPost", (sx * 3.2, 0, 29.4), (0.3, 3.6, 0.6), WHITE, panel=0.4)
    for x in (sx * 0.06, sx * 2.95):  # glass door edges only: the street shows through
        box(BP, "EntryDoorEdge", (x, 0, 29.55), (0.06, 3.2, 0.06), ICE, collide=False)
    box(BP, "EntryDoorPull", (sx * 0.35, 0.9, 29.5), (0.04, 1.3, 0.04), WHITE, glow=True, collide=False)
box(BP, "PortalHead", (0, 3.6, 29.4), (6.7, 0.4, 0.6), WHITE, panel=0.4)
box(BP, "PortalGlow", (0, 3.55, 29.05), (6.2, 0.06, 0.06), ICE, glow=True, collide=False)
box(BP, "EntryMat", (0, 0, 27.6), (5.0, 0.02, 2.4), DEEP, collide=False)
# Runner inlay from the entrance to the desk.
for sx in (-1.3, 1.3):
    box(BP, "Runner", (sx, 0.005, 21.0), (0.06, 0.01, 12.0), ICE, glow=True, collide=False)
# The reception: the grand desk (visitor side +Z) under a ring chandelier, the feature wall behind.
DESK_Z = 13.0
prop(BP, "grand_desk", (0, 0, DESK_Z), rot=(0, 180, 0), color=hexc("8fb4e8"), glow=ICE)
for k in range(8):
    a = math.radians(k * 45 + 22.5)
    box(BP, "Chandelier", (3.6 * math.cos(a), 9.0, DESK_Z + 0.5 + 3.6 * math.sin(a)), (2.8, 0.08, 0.08), WHITE,
        rot=(0, -k * 45 - 22.5 + 90, 0), glow=True, collide=False)
    if k % 2 == 0:
        box(BP, "ChandelierRod", (3.6 * math.cos(a), 9.0, DESK_Z + 0.5 + 3.6 * math.sin(a)), (0.02, 3.0, 0.02),
            STEEL, collide=False)
box(BP, "FeatureWall", (0, 0, 6.75), (18, 7.0, 0.5), STEEL, panel=0.3)
box(BP, "FeatureCap", (0, 7.0, 6.75), (18.4, 0.2, 0.7), WHITE, collide=False)

seal(BP, (0, 4.15, 7.06), 1.35, ICE)
label(BP, "CIVIC  TOWER", (0, 6.15, 7.06), size=110, px=0.006, color=WHITE, glow=2.6)
label(BP, "OFFICE OF THE DEPUTY MINISTER  .  LEVELS 1 - 60", (0, 2.35, 7.06), size=40, px=0.006, color=ICE, glow=2.0)
for sx in (-1, 1):
    prop(BP, "wall_display", (sx * 6.2, 2.4, 7.04), rot=(0, 180, 0), color=STEEL, glow=ICE)
    for k in range(4):
        box(BP, "WallFin", (sx * (2.8 + k * 0.5), 2.4, 7.1), (0.08, 3.6, 0.12), ICE if k % 2 else WHITE,
            glow=k % 2 == 1, collide=False)
# Staff side: filing, a printer, the back counter.
for x in (-4.0, -3.4, 3.4, 4.0):
    prop(BP, "filing_cabinet", (x, 0, 7.4), rot=(0, FACE_S, 0), color=STEEL)
prop(BP, "printer", (5.2, 0, 7.5), rot=(0, FACE_S, 0), color=STEEL)
# Security line between the feature wall and the security door (north).
for x in (-1.6, 1.6):
    prop(BP, "security_scanner", (x, 0, 3.2), color=WHITE, glow=ICE)
for x in (-3.6, -4.8, 3.6, 4.8):
    prop(BP, "turnstile", (x, 0, 3.2), color=WHITE, glow=ICE)
label(BP, "SECURITY", (0, 3.75, 0.3), size=64, px=0.006, color=ALARM, glow=1.6)
# Queue posts in front of the desk.
for sx in (-1, 1):
    for z in (16.6, 18.6):
        prop(BP, "stanchion", (sx * 4.6 - (1.6 if sx > 0 else 0), 0, z), color=GOLD)
# Columns with lit bands, sculptures flanking the runner, kiosks, plants.
for x in (-8, 8):
    for z in (4, 12, 20):
        box(BP, "Column", (x, 0, z), (1.2, 12, 1.2), WHITE, panel=0.5)
        for y in (0.3, 11.4):
            box(BP, "ColumnBand", (x, y, z), (1.26, 0.08, 1.26), ICE, glow=True, collide=False)
for x in (-5.5, 5.5):
    prop(BP, "lobby_sculpture", (x, 0, 22.5), color=STEEL, glow=ICE, scale=0.9)
for x, yaw in ((-10.5, FACE_E), (10.5, FACE_W)):
    prop(BP, "kiosk", (x, 0, 25.5), rot=(0, yaw, 0), color=WHITE, glow=ICE)
# Waiting areas under the mezzanines.
for sx in (-1, 1):
    for z in (16.0, 23.5):
        prop(BP, "sofa", (sx * 18.9, 0, z), rot=(0, sx * 90, 0), color=ICE)
        prop(BP, "sofa", (sx * 15.4, 0, z), rot=(0, -sx * 90, 0), color=ICE)
        prop(BP, "coffee_table", (sx * 17.15, 0, z), rot=(0, 90, 0), color=WHITE)
    for z in (27.0, 20.0, 1.2):
        prop(BP, "potted_plant", (sx * 19.1, 0, z), color=ICE, collide=False)
    prop(BP, "planter", (sx * 13.5, 0, 28.6), color=ICE)
prop(BP, "water_cooler", (19.5, 0, 12.5), rot=(0, 90, 0), color=ICE)
# Mezzanines on both sides (ramps up from the entrance end), glass rails, under-glow.
for sx in (-1, 1):
    x_mezz = sx * 16.0
    box(BP, "Mezzanine", (x_mezz, 4.7, 15), (8, 0.3, 28.6), STEEL, panel=0.4, surface="metal")
    box(BP, "MezzGlass", (sx * 12.0, 5.0, 8.5), (0.05, 0.95, 13), ICE, thickness=0.006)
    box(BP, "MezzRail", (sx * 12.0, 5.95, 8.5), (0.06, 0.06, 13), ICE, collide=False, thickness=0.01)
    L = math.hypot(8, 5)
    box(BP, "Ramp", (sx * 10.25, 2.5 - 0.15, 23), (2.5, 0.3, L), WHITE, rot=(math.degrees(math.atan2(5, 8)), 0, 0),
        surface="metal")
    box(BP, "Landing", (sx * 10.5, 4.7, 18), (3.0, 0.3, 2.2), STEEL, surface="metal")
    # Offices off the mezzanine: glazed fronts with desks behind (visual only).
    for z in (5.0, 11.0):
        box(BP, "MezzOfficeGlass", (sx * 19.6, 5.0, z), (0.05, 2.6, 4.6), ICE, thickness=0.006, collide=False)
        box(BP, "MezzOfficeLight", (sx * 19.6, 7.7, z), (0.06, 0.05, 4.4), WHITE, glow=True, collide=False)
    for z in (21.0, 26.0):
        prop(BP, "sofa", (sx * 19.0, 5.0, z), rot=(0, sx * 90, 0), color=WHITE)
    for z in (3.0, 14.0, 28.0):
        box(BP, "Banner", (sx * 19.7, 7.0, z), (0.05, 4.2, 1.8), ICE if (z > 10) == (sx > 0) else WHITE, glow=True,
            collide=False)
# Ceiling pendants down the hall.
for x in (-4.0, 4.0):
    for z in (19.0, 24.0, 28.0):
        prop(BP, "linear_pendant", (x, 12.0, z), rot=(0, 90, 0), color=STEEL, glow=WHITE, scale=1.4)

# Lobby lighting with purpose: a warm key on the desk and the clerk, cool fills, rim light on the
# feature wall. HouseLights dim when the alarm goes; AlarmLights (red) pulse on the beat.
FX = group("LobbyFx")
HL = f"{FX}/" + group("HouseLights", FX)
spot(HL, (0, 8.5, 17.5), (-62, 0, 0), hexc("ffe2b0"), 3.0, 16, 30)
omni(HL, (0, 3.2, 11.5), hexc("ffd9a0"), 1.0, 7)
omni(HL, (-12, 8, 14), ICE, 1.0, 20)
omni(HL, (12, 8, 14), ICE, 1.0, 20)
omni(HL, (0, 6, 8.5), WHITE, 0.8, 10)
omni(HL, (0, 6, 25), ICE, 0.8, 14)
AL = f"{FX}/" + group("AlarmLights", FX)
for pos in ((-13, 8, 8), (13, 8, 8), (-13, 8, 22), (13, 8, 22), (0, 6, 15)):
    omni(AL, pos, ALARM, 4.5, 24, 0.8)
BC = f"{FX}/" + group("Beacons", FX)
for pos, size in (((-19.6, 10, 8), (0.25, 0.5, 0.5)), ((-19.6, 10, 22), (0.25, 0.5, 0.5)),
                  ((19.6, 10, 8), (0.25, 0.5, 0.5)), ((19.6, 10, 22), (0.25, 0.5, 0.5)),
                  ((-11, 10, 0.4), (0.5, 0.5, 0.25)), ((11, 10, 0.4), (0.5, 0.5, 0.25)),
                  ((0, 0.02, 21.0), (0.08, 0.01, 12.0))):
    box(BC, "Beacon", pos, size, ALARM, glow=True, collide=False, dynamic=True)
AS = f"{FX}/" + group("AlarmStrips", FX)
for pos, size in (((0, 0.05, 7.05), (17.6, 0.05, 0.05)), ((0, 6.85, 7.05), (17.6, 0.05, 0.05)),
                  ((-12.05, 4.65, 15), (0.05, 0.05, 28.6)), ((12.05, 4.65, 15), (0.05, 0.05, 28.6)),
                  ((-19.65, 11.4, 15), (0.05, 0.08, 29.0)), ((19.65, 11.4, 15), (0.05, 0.08, 29.0)),
                  ((0, 11.4, 0.55), (39.0, 0.08, 0.05)), ((0, 11.55, 28.98), (39.5, 0.05, 0.05))):
    box(AS, "Strip", pos, size, ICE, glow=True, collide=False, dynamic=True)
SH = f"{FX}/" + group("Shutters", FX)
for i in range(5):
    x = -16 + i * 8
    box(SH, "Shutter", (x, 12.2, 29.25), (7.96, 11.9, 0.18), hexc("8090b0"), panel=0.9, collide=False, dynamic=True)
box(f"{FX}", "ShutterHousing", (0, 11.6, 29.25), (40, 0.4, 0.5), STEEL, collide=False)

# The clerk behind the desk; he runs round the feature wall to the staff side when the alarm goes.
S.node("Clerk", "Node3D", parent=BP, props={
    "transform": xf((0.5, 0, 11.75), (0, 180, 0)), "script": f'ExtResource("{CLERK}")',
    "escape_path": "PackedVector3Array(" + fmt((-3.0, 0, 11.0)) + ", " + fmt((-7.4, 0, 9.3)) + ", " +
                   fmt((-9.7, 0, 7.6)) + ", " + fmt((-9.7, 0, 4.6)) + ", " + fmt((-6.5, 0, 1.8)) + ")"})
# Guard posts for the cutscene: on the floor ahead and to the sides, and along both mezzanines.
LP = group("LobbyPosts")
for pos in ((-3.5, 0, 9.3), (3.5, 0, 9.3), (-6.8, 0, 9.4), (6.8, 0, 9.4), (-6.6, 0, 16.8), (6.6, 0, 16.8),
            (-12.6, 0, 9.0), (12.6, 0, 9.0), (-13.2, 5.0, 6.0), (13.2, 5.0, 6.0), (-13.2, 5.0, 11.0),
            (13.2, 5.0, 11.0), (-13.2, 5.0, 16.0), (13.2, 5.0, 16.0)):
    marker(LP, "Post", pos)

# =======================================================================================
# C: SECURITY CORRIDOR + GUARD OFFICE
# =======================================================================================
CP = "Rooms/" + group("Security", "Rooms")
floor_plane("SecurityFloor", -3, 10, -24, 0, STEEL, ICE, energy=0.5, cell=1.0, surface="tile")
shell(CP, -3, 3, -24, 0, 4.0, STEEL, door=[("s", -2, 2), ("n", -2, 2), ("e", -14, -10)], accent=ICE)
shell(CP, 3, 10, -16, -8, 4.0, STEEL, door=("w", -14, -10), accent=ICE)
for a, b in [(-2.5, -1.1), (1.1, 2.5)]:
    box(CP, "Glass", ((a + b) / 2, 0, -6), (b - a, 3.0, 0.04), ICE, thickness=0.006)
prop(CP, "security_scanner", (0, 0, -6), color=WHITE, glow=ICE)
for x in (-1.0, 1.0):
    prop(CP, "turnstile", (x * 2.2, 0, -12), color=WHITE, glow=ICE)
box(CP, "CheckpointGlass", (0, 0, -12), (0.04, 3.0, 0.04), ICE, collide=False)
label(CP, "CHECKPOINT  B", (0, 3.4, -0.3), yaw=180, size=40, color=ICE)
label(CP, "AUTHORISED PERSONNEL ONLY", (0, 3.4, -23.7), size=36, color=ALARM, glow=1.4)
# Guard office: a monitor wall facing the desks, chairs, lockers, a rack of rifles.
prop(CP, "monitor_wall", (6.5, 0, -15.6), rot=(0, 180, 0), color=STEEL, glow=ICE)
for z in (-12.8, -11.2):
    prop(CP, "office_desk", (7.7, 0, z), rot=(0, -90, 0), color=WHITE)
    prop(CP, "office_chair", (8.6, 0, z), rot=(0, 90 + (12 if z < -12 else -10), 0), color=STEEL, collide=False)
for z in (-9.6, -9.1, -8.6):
    prop(CP, "filing_cabinet", (9.4, 0, z), rot=(0, 90, 0), color=STEEL)
box(CP, "GunRack", (3.5, 1.0, -9.0), (0.2, 1.4, 1.6), STEEL, panel=0.5)
for k in range(4):
    box(CP, "RackRifle", (3.65, 1.1, -9.6 + k * 0.4), (0.06, 1.1, 0.08), ENEMY_SEC, glow=True, collide=False)
for z in (-4, -20):
    box(CP, "CeilingLight", (0, 3.8, z), (1.4, 0.08, 0.3), WHITE, glow=True, collide=False)
omni(CP, (0, 3.3, -4), WHITE, 0.8, 7)
omni(CP, (0, 3.3, -18), ICE, 0.9, 8)
for z in (-8.0, -16.0, -20.0):
    box(CP, "WallStrip", (-2.72, 1.1, z), (0.04, 0.04, 2.5), ICE, glow=True, collide=False)
    box(CP, "WallStrip", (2.72, 1.1, z), (0.04, 0.04, 2.5), ICE, glow=True, collide=False)
prop(CP, "wall_display", (-2.7, 1.4, -3.2), rot=(0, -90, 0), color=STEEL, glow=ALARM, scale=0.6)
label(CP, "LOCKDOWN", (-2.66, 1.85, -3.2), yaw=-90, size=36, color=ALARM, glow=2.2)
omni(CP, (6.5, 3.2, -12), ICE, 0.8, 7)
flicker_tube(CP, "RedTube", (-2.7, 2.8, -15.0), (0.06, 0.06, 2.4), ALARM, (0.5, -0.3, 0), 1.0, 7, "buzz")
flicker_tube(CP, "DyingTube", (0, 3.75, -12), (1.4, 0.06, 0.06), WHITE, (0, -0.5, 0), 0.7, 6, "dying")

# =======================================================================================
# D: SERVER HALL
# =======================================================================================
DP = "Rooms/" + group("ServerHall", "Rooms")
floor_plane("ServerFloor", -18, 18, -52, -24, hexc("1accff"), DEEP, energy=0.55, cell=0.6, surface="tile")
shell(DP, -18, 18, -52, -24, 5.0, STEEL, door=[("s", -2, 2), ("w", -46, -42)], accent=ICE)
RACK_W = 0.6
# The racks and trays (most of the hall's geometry) batch on their own and are hidden unless
# the player is somewhere they can be seen from (RoomCull below): otherwise they would render
# through the walls from the lobby, which lies straight south of the hall.
RK = f"{DP}/" + S.node("Racks", "Node3D", parent=DP, groups=["dynamic"])
for x in (-10, -6, 6, 10):
    face_neg_x = x in (6, -10)
    for zc in (-32.5, -43.5):
        for run in (-1, 1):
            for k in range(7):
                z = zc + run * (0.3 + RACK_W * (k + 0.5))
                glow = ALARM if (x, zc, run, k) in ((10, -32.5, 1, 3), (-14, -43.5, -1, 5), (6, -43.5, 1, 1)) else None
                prop(RK, "server_rack_lite", (x, 0, z), rot=(0, 90 if face_neg_x else -90, 0), color=ICE if abs(x) != 10 else STEEL,
                     glow=glow)
        for dz in (-3.0, 0.0, 3.0):
            prop(RK, "cable_tray", (x, 5.0, zc + dz), rot=(0, 90, 0), color=STEEL)
S.node("Batcher", parent=RK, instance=BATCH, props={"exclude_group": '&"no_such_group"'})
# Outer aisles: cooling units and cable runs instead of a third rack row.
for sx in (-1, 1):
    for z in (-30.5, -37.0, -45.5):
        prop(DP, "crac_unit", (sx * 14.2, 0, z), rot=(0, sx * 90, 0), color=STEEL, glow=CYAN)
    for z in (-28.0, -34.0, -40.0, -46.0):
        prop(DP, "cable_tray", (sx * 14.0, 5.0, z), rot=(0, 90, 0), color=STEEL)
# Cold aisles: floor light strips; cooling units on the north wall; a NOC screen wall at the entry.
for x in (-8, 0, 8):
    for zc in (-32.5, -43.5):
        box(DP, "AisleStrip", (x, 0.005, zc), (0.08, 0.01, 8.0), CYAN, glow=True, collide=False)
for x in (-8.0, 0.0, 8.0):
    prop(DP, "crac_unit", (x, 0, -51.2), rot=(0, 180, 0), color=STEEL, glow=CYAN)
prop(DP, "monitor_wall", (-9.0, 0, -24.6), color=STEEL, glow=CYAN)
prop(DP, "monitor_wall", (9.0, 0, -24.6), color=STEEL, glow=CYAN)
label(DP, "DATA HALL 2", (0, 4.2, -24.3), yaw=180, size=56, color=CYAN)
for z in (-28, -38, -48):
    box(DP, "AisleLight", (0, 4.85, z), (4, 0.06, 0.4), ICE, glow=True, collide=False)
for z in (-31, -45):
    omni(DP, (0, 4.2, z), CYAN, 1.2, 15)
flicker_tube(DP, "AlarmTube", (17.7, 3.6, -46), (0.06, 0.06, 3.0), ALARM, (-0.5, -0.3, 0), 1.1, 9, "buzz")
CW = 3.0
for sx, (r0, r1), (c0, c1) in ((-1, (-25.0, -33.0), (-33.0, -51.5)), (1, (-51.5, -43.5), (-43.5, -24.5))):
    x = sx * 16.7
    box(DP, "Catwalk", (x, CW - 0.2, (c0 + c1) / 2), (1.6, 0.2, abs(c1 - c0)), STEEL, panel=0.5, surface="metal")
    L = math.hypot(CW, r1 - r0)
    pitch = math.degrees(math.atan2(CW, abs(r1 - r0))) * (1 if r1 < r0 else -1)
    box(DP, "CatwalkRamp", (x, CW / 2 - 0.1, (r0 + r1) / 2), (1.6, 0.2, L), STEEL, rot=(pitch, 0, 0), surface="metal")
    box(DP, "CatwalkRail", (sx * 15.9, CW + 1.0, (c0 + c1) / 2), (0.05, 0.05, abs(c1 - c0)), ICE, glow=True,
        collide=False)
    for z in range(int(math.ceil(min(c0, c1))) + 1, int(max(c0, c1)), 3):
        box(DP, "CatwalkPost", (sx * 15.9, CW, z), (0.05, 1.0, 0.05), STEEL, collide=False)
        box(DP, "CatwalkLight", (sx * 17.45, CW + 0.1, z), (0.04, 0.05, 0.9), ICE, glow=True, collide=False)

# =======================================================================================
# E: OFFICE FLOOR
# =======================================================================================
EP = "Rooms/" + group("Offices", "Rooms")
interior_floor("OfficeFloor", -52, -18, -52, -20, WHITE, STEEL, kind="office", energy=0.4, cell=3.2)
shell(EP, -52, -18, -52, -20, 4.5, STEEL, door=[("e", -46, -42), ("n", -36, -32)], accent=ICE)


def pod(parent, x, z):
    for dx in (-0.83, 0.83):
        prop(parent, "cubicle_partition", (x + dx, 0, z), color=WHITE)
    prop(parent, "cubicle_partition", (x - 1.7, 0, z), rot=(0, 90, 0), color=WHITE)
    for side in (-1, 1):
        for dx in (-0.8, 0.8):
            prop(parent, "office_desk", (x + dx, 0, z + side * 0.45), rot=(0, 0 if side < 0 else 180, 0), color=ICE)
            yaw = (180 if side < 0 else 0) + R.uniform(-25, 25)
            prop(parent, "office_chair", (x + dx + R.uniform(-0.1, 0.1), 0, z + side * 1.25), rot=(0, yaw, 0),
                 color=STEEL, collide=False)


PODS = f"{EP}/" + S.node("Pods", "Node3D", parent=EP, groups=["dynamic"])
for x in (-46, -40, -30, -24):
    for z in (-44, -38, -32, -26):
        if (x, z) != (-24, -44):
            pod(PODS, x, z)
S.node("Batcher", parent=PODS, instance=BATCH, props={"exclude_group": '&"no_such_group"'})
# Meeting room (west, glass): a conference table and chairs, a screen.
box(EP, "MeetingGlass", (-45.25, 0, -46), (8.5, 3.0, 0.04), ICE, thickness=0.006)
prop(EP, "conference_table", (-45.25, 0, -49.0), color=WHITE, glow=ICE, scale=0.8)
for x in (-47.0, -45.2, -43.4):
    prop(EP, "office_chair", (x, 0, -48.1), rot=(0, 0, 0), color=STEEL, collide=False)
    prop(EP, "office_chair", (x, 0, -49.9), rot=(0, 180, 0), color=STEEL, collide=False)
prop(EP, "wall_display", (-45.25, 1.2, -51.7), color=STEEL, glow=ICE)
# Lounge (east): sofa, armchairs, coffee table; a kitchenette counter with a coffee machine.
box(EP, "LoungeGlass", (-23.5, 0, -46), (7.0, 3.0, 0.04), ICE, thickness=0.006)
prop(EP, "sofa", (-23.5, 0, -51.1), rot=(0, 180, 0), color=ICE)
prop(EP, "coffee_table", (-23.5, 0, -49.4), color=WHITE)
for x, yaw in ((-26.0, -90), (-21.0, 90)):
    prop(EP, "armchair", (x, 0, -49.4), rot=(0, yaw, 0), color=ICE)
box(EP, "Kitchenette", (-18.6, 0, -24.5), (0.7, 0.95, 4.0), WHITE, panel=0.4)
box(EP, "KitchenTop", (-18.6, 0.95, -24.5), (0.75, 0.04, 4.05), ICE, glow=True, collide=False)
box(EP, "CoffeeMachine", (-18.6, 0.99, -23.4), (0.4, 0.5, 0.35), STEEL, panel=0.4, collide=False)
box(EP, "CoffeeLed", (-18.8, 1.3, -23.4), (0.02, 0.05, 0.12), GOLD, glow=True, collide=False)
prop(EP, "printer", (-50.5, 0, -20.7), color=STEEL)
prop(EP, "printer", (-49.6, 0, -20.7), color=STEEL)
prop(EP, "water_cooler", (-35.0, 0, -20.6), color=ICE)
for k in range(6):
    prop(EP, "filing_cabinet", (-48.2 + k * 0.5, 0, -20.6), color=STEEL)
for x, z in ((-37.0, -20.9), (-31.0, -20.9), (-36.8, -51.2), (-31.2, -51.2), (-51.2, -22.0), (-18.9, -40.6),
             (-21.5, -20.9)):
    prop(EP, "potted_plant", (x, 0, z), color=ICE, collide=False)
for x in (-46, -40, -30, -24):
    for z in (-41.0, -35.0, -29.0, -23.0):
        prop(EP, "linear_pendant", (x, 4.5, z), color=STEEL, glow=WHITE)
for x in (-43, -27):
    omni(EP, (x, 3.6, -32), hexc("dfefff"), 0.9, 12)
omni(EP, (-35, 3.6, -45), hexc("dfefff"), 0.7, 10)
prop(EP, "wall_display", (-35.0, 1.6, -20.3), rot=(0, 180, 0), color=STEEL, glow=ICE)
label(EP, "POLICY  &  PLANNING", (-35.0, 3.55, -20.3), yaw=180, size=40, color=WHITE, glow=1.4)
flicker_tube(EP, "DyingTube", (-46, 4.3, -44.5), (0.4, 0.05, 2.4), WHITE, (0, -0.6, 0), 0.8, 7, "dying")
flicker_tube(EP, "AlarmTube", (-51.7, 3.2, -32), (0.06, 0.06, 3.0), ALARM, (0.5, -0.3, 0), 1.0, 8, "buzz")

# =======================================================================================
# H: ELEVATOR LOBBY (the tower's ground floor)
# =======================================================================================
HP = "Rooms/" + group("ElevatorLobby", "Rooms")
interior_floor("ElevatorLobbyFloor", -52, -16, -72, -52, GOLD, hexc("8a6a3a"), kind="lobby", energy=0.45, cell=2.0)
shell(HP, -52, -16, -72, -52, 6.0, STEEL, door=("s", -36, -32), ceiling=False, accent=GOLD)
for name, pos, size in (("Ceiling", (-44.5, 6, -62), (15, 0.4, 20)), ("Ceiling", (-23.5, 6, -62), (15, 0.4, 20)),
                        ("Ceiling", (SX, 6, -69), (6, 0.4, 6)), ("Ceiling", (SX, 6, -56), (6, 0.4, 8))):
    box(HP, name, pos, size, STEEL, panel=0.5)
for x in (-44, -24):
    for z in (-56, -68):
        box(HP, "Column", (x, 0, z), (1.0, 6, 1.0), WHITE, panel=0.5)
        box(HP, "ColumnBand", (x, 2.6, z), (1.06, 0.08, 1.06), GOLD, glow=True, collide=False)
        box(HP, "ColumnBand", (x, 5.6, z), (1.06, 0.08, 1.06), GOLD, glow=True, collide=False)
for x, ry in ((-47.5, 180), (-20.5, 180)):
    prop(HP, "reception_desk", (x - 1.02, 0, -56.5), rot=(0, ry, 0), color=GOLD)
    prop(HP, "reception_desk", (x + 1.02, 0, -56.5), rot=(0, ry, 0), color=GOLD)
for sx in (-1, 1):
    xw = SX + sx * 16.9
    for z in (-62.5, -66.0):
        prop(HP, "bench", (xw, 0, z), rot=(0, sx * 90, 0), color=WHITE)
    for z in (-53.2, -70.8):
        prop(HP, "planter", (xw, 0, z), color=GOLD)
    prop(HP, "potted_plant", (SX + sx * 5.0, 0, -70.9), color=GOLD, collide=False)
    box(HP, "WallGlow", (SX + sx * 17.45, 3.6, -62), (0.04, 0.06, 18), GOLD, glow=True, collide=False)
    prop(HP, "wall_display", (SX + sx * 9.0, 2.2, -71.7), color=STEEL, glow=GOLD)
    prop(HP, "lobby_sculpture", (SX + sx * 8.5, 0, -61.0), color=WHITE, glow=GOLD, scale=0.75)
for x in (-46, -22):
    for z in (-58, -62, -66):
        prop(HP, "linear_pendant", (x, 6.0, z), rot=(0, 90, 0), color=STEEL, glow=GOLD)
label(HP, "EXECUTIVE  LIFT", (SX, 4.3, -66.6), yaw=0, size=48, color=GOLD)
label(HP, "60", (SX, 5.1, -66.6), yaw=0, size=72, color=WHITE)
box(HP, "Guide", (SX, 0, -57), (1.2, 0.02, 5.6), ICE, glow=True, collide=False, thickness=0.01)
for x in (-44, -24):
    omni(HP, (x, 4.8, -62), GOLD, 1.0, 13)
spot(HP, (SX, 5.6, -58.5), (-55, 180, 0), hexc("ffe2b0"), 2.2, 12, 35)
flicker_tube(HP, "AlarmTube", (-16.3, 3.6, -58), (0.06, 0.06, 3.0), ALARM, (-0.5, -0.3, 0), 1.0, 8, "buzz")

# --- The shaft and the tower ----------------------------------------------------------
TP = "Rooms/" + group("Tower", "Rooms")
SHAFT_TOP = TOP + 7.5
SC = 3.25
for x in (SX - SC, SX + SC):
    for z in (SZ - SC, SZ + SC):
        box(TP, "ShaftColumn", (x, 0, z), (0.3, SHAFT_TOP, 0.3), STEEL, panel=0.4, collide=False)
        for k in range(1, int(SHAFT_TOP / 2.5)):
            box(TP, "ShaftLight", (x, k * 2.5, z), (0.5, 0.08, 0.5), GOLD if k % 6 == 0 else ICE, glow=True,
                collide=False)
for y in range(12, int(SHAFT_TOP), 12):
    box(TP, "ShaftBeam", (SX, y, SZ + SC), (2 * SC, 0.18, 0.18), STEEL, collide=False)
    for x in (SX - SC, SX + SC):
        box(TP, "ShaftBeam", (x, y, SZ), (0.18, 0.18, 2 * SC), STEEL, collide=False)
box(TP, "ShaftCap", (SX, SHAFT_TOP, SZ), (7.2, 0.5, 7.2), STEEL, panel=0.4, collide=False)
box(TP, "ShaftCapGlow", (SX, SHAFT_TOP - 0.05, SZ), (7.3, 0.06, 7.3), GOLD, glow=True, collide=False)
collider("ShaftGuardS", TP, (SX, 2.5, SZ + 3.05), (6.4, 5, 0.1))
collider("ShaftGuardE", TP, (SX + 3.05, 2.5, SZ), (0.1, 5, 6.4))
collider("ShaftGuardW", TP, (SX - 3.05, 2.5, SZ), (0.1, 5, 6.4))
for y in (0.0, TOP):
    for sx in (-1, 1):
        box(TP, "LandingPost", (SX + sx * 2.1, y, SZ - 3.25), (1.8, 3.2, 0.3), STEEL, panel=0.4)
    box(TP, "LandingHeader", (SX, y + 2.6, SZ - 3.25), (2.4, 0.6, 0.3), STEEL)
    box(TP, "LandingGlow", (SX, y + 3.0, SZ - 3.42), (2.6, 0.06, 0.04), GOLD, glow=True, collide=False)
collider("TopSill", TP, (SX, TOP - 0.15, SZ - 2.85), (2.6, 0.3, 0.3))
kit(TP, "TowerBody", (SX, 0, -98), (36, TOP, 52), STEEL, "tower", faces=NZ | PX | NX, accent=GOLD, lit=0.35,
    roof=False)
kit(TP, "TowerFront", (SX, 6, -69), (36, TOP - 6, 6), STEEL, "tower", faces=PZ, accent=GOLD, lit=0.35,
    roof=False, clear=(-3.6, 3.6, TOP))
for y in (TOP - 0.6, TOP + 6.4):
    for x in (-52.05, -15.95):
        box(TP, "CrownBand", (x, y, -95), (0.08, 0.1, 58), GOLD, glow=True, collide=False)
box(TP, "Roof", (SX, TOP + 6.0, -95), (36.4, 0.6, 58.4), STEEL, panel=0.4, collide=False)
box(TP, "RoofEdge", (SX, TOP + 6.6, -95), (36.6, 0.1, 58.6), GOLD, glow=True, collide=False)

# --- The elevator --------------------------------------------------------------------
ride_lines = ["RADIO|He's in the elevator. He's coming up.",
              "RADIO|Command, we need more men on sixty!",
              "COMMAND|Everyone we have IS on sixty."]
S.node("Elevator", "Node3D", parent=".", props={
    "transform": xf((SX, 0, SZ)), "script": f'ExtResource("{ELEVATOR}")',
    "floors": f"PackedFloat32Array(0, {TOP:g})", "door_width": 2.4,
    "ride_lines": "Array[String]([" + ", ".join(f'"{l}"' for l in ride_lines) + "])"})
S.node("Cab", "AnimatableBody3D", parent="Elevator", groups=["dynamic"], props={"metadata/surface": '"metal"'})
CAB = "Elevator/Cab"


def shape(parent, name, center, size):
    sh = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt(size)})"})
    S.node(name, "CollisionShape3D", parent=parent, props={"transform": xf(center), "shape": f'SubResource("{sh}")'})


def cbox(name, pos, size, color, **kw):
    box(CAB, name, pos, size, color, collide=False, dynamic=True, **kw)


h = 2.7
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
for sx in (-1, 1):
    cbox("CabPanel", (sx * 1.95, 0, -h + 0.05), (1.5, 3.0, 0.1), STEEL, panel=0.4)
cbox("CabHeader", (0, 2.6, -h + 0.05), (2.4, 0.4, 0.1), STEEL)
for sz in (-1, 1):
    cbox("CabLight", (0, 2.95, sz * 2.0), (4.4, 0.03, 0.08), ICE, glow=True)
cbox("CabTrim", (0, 0.0, h - 0.2), (5.0, 0.02, 0.05), GOLD, glow=True)
for sx, side in ((-1, "L"), (1, "R")):
    cbox(f"Door{side}", (sx * 0.6, 0, -h + 0.15), (1.2, 2.6, 0.08), ALARM, panel=0.3)
    shape(CAB, f"Door{side}Shape", (sx * 0.6, 1.3, -h + 0.15), (1.2, 2.6, 0.08))
for i in range(8):
    cbox(f"Pip{i}", (-0.84 + i * 0.24, 2.72, -h + 0.22), (0.16, 0.08, 0.03), STEEL, glow=True)
zone_n = S.node("RideZone", "Area3D", parent=CAB, props={"transform": xf((0, 1.2, 0))})
shape(f"{CAB}/{zone_n}", "Shape", (0, 0, 0), (4.6, 2.2, 4.4))
for i, y in enumerate((0.0, TOP)):
    ln = S.node(f"Landing{i}", "Node3D", parent="Elevator", props={"transform": xf((0, y, -3.25))})
    for sx, side in ((-1, "L"), (1, "R")):
        box(f"Elevator/{ln}", f"Leaf{side}", (sx * 0.6, 0, 0), (1.2, 2.6, 0.12), ALARM, panel=0.3, dynamic=True)

# =======================================================================================
# U: SKY LOBBY (executive level)
# =======================================================================================
UP = "Rooms/" + group("SkyLobby", "Rooms")
interior_floor("SkyLobbyFloor", -52, -16, -84, -66, GOLD, hexc("6a5030"), kind="plank", y=TOP + 0.004, energy=0.4,
               surface="wood")
room(UP, -52, -16, -84, -66, 6.0, STEEL, door=[("s", SX - 1.2, SX + 1.2), ("n", -36, -32)], glass="we",
     glass_color=GOLD, y0=TOP, accent=GOLD, spacing=4.4)
prop(UP, "reception_desk", (SX - 1.02, TOP, -78.0), rot=(0, 180, 0), color=GOLD)
prop(UP, "reception_desk", (SX + 1.02, TOP, -78.0), rot=(0, 180, 0), color=GOLD)
seal(UP, (SX, TOP + 4.4, -83.7), 1.1, GOLD)
label(UP, "LEVEL  60", (SX, TOP + 5.5, -83.7), size=48, color=GOLD)
for sx in (-1, 1):
    xg = SX + sx * 13.2
    for z in (-70.0, -79.5):
        prop(UP, "sofa", (xg, TOP, z), rot=(0, -sx * 90, 0), color=WHITE)
        prop(UP, "coffee_table", (xg + sx * 1.9, TOP, z), rot=(0, 90, 0), color=GOLD)
        prop(UP, "armchair", (xg - sx * 0.2, TOP, z + 2.0), rot=(0, -sx * 90 + sx * 30, 0), color=WHITE)
    for z in (-67.2, -82.8):
        prop(UP, "planter", (SX + sx * 9.0, TOP, z), color=GOLD)
    box(UP, "Column", (SX + sx * 8.0, TOP, -72.5), (1.0, 6.0, 1.0), WHITE, panel=0.5)
    for y in (0.3, 2.6, 5.6):
        box(UP, "ColumnBand", (SX + sx * 8.0, TOP + y, -72.5), (1.06, 0.08, 1.06), GOLD, glow=True, collide=False)
    prop(UP, "bookshelf", (SX + sx * 7.0, TOP, -83.5), color=STEEL, glow=GOLD)
    prop(UP, "wall_display", (SX + sx * 11.5, TOP + 2.0, -83.7), color=STEEL, glow=GOLD)
    for z in (-70.0, -75.0, -80.0):
        prop(UP, "linear_pendant", (SX + sx * 8.0, TOP + 6.0, z), color=STEEL, glow=GOLD)
prop(UP, "lobby_sculpture", (SX, TOP, -72.0), color=WHITE, glow=GOLD, scale=0.7)
for sx in (-1, 1):
    omni(UP, (SX + sx * 9, TOP + 4.5, -75), GOLD, 1.0, 14)
spot(UP, (SX, TOP + 5.6, -74), (-60, 0, 0), hexc("ffe2b0"), 2.0, 10, 40)

# =======================================================================================
# F: EXECUTIVE CORRIDOR
# =======================================================================================
FP = "Rooms/" + group("Executive", "Rooms")
interior_floor("ExecFloor", -38, -30, -100, -84, GOLD, hexc("6a5030"), kind="plank", y=TOP + 0.004, energy=0.45,
               surface="wood")
shell(FP, -38, -30, -100, -84, 5.0, STEEL, door=[("s", -36, -32), ("n", -36, -32)], y0=TOP, accent=GOLD)
box(FP, "Runner", (SX, TOP, -92), (2.2, 0.02, 15), hexc("8a3a2a"), collide=False)
for sx in (-1.15, 1.15):
    box(FP, "RunnerEdge", (SX + sx, TOP + 0.01, -92), (0.04, 0.01, 15), GOLD, glow=True, collide=False)
for z in (-97.5, -86.5):
    for x, ry in ((-37.45, 90), (-30.55, -90)):
        box(FP, "Portrait", (x, TOP + 1.6, z), (1.2, 1.6, 0.05), GOLD, rot=(0, ry, 0), collide=False)
        box(FP, "PortraitLight", (x + (0.15 if x < SX else -0.15), TOP + 3.4, z), (0.05, 0.06, 0.8), WHITE,
            glow=True, collide=False)
for x in (-37.3, -30.7):
    prop(FP, "potted_plant", (x, TOP, -99.2), color=GOLD, collide=False)
for z in (-87, -92, -97):
    omni(FP, (SX, TOP + 4.2, z), GOLD, 0.8, 7)
flicker_tube(FP, "DyingTube", (SX, TOP + 4.85, -94), (1.6, 0.05, 0.06), WHITE, (0, -0.6, 0), 0.6, 6, "dying")

# =======================================================================================
# G: TARGET OFFICE (top floor, glass on three sides)
# =======================================================================================
GP = "Rooms/" + group("Office", "Rooms")
interior_floor("TargetFloor", -52, -16, -124, -100, GOLD, hexc("6a5030"), kind="panels", y=TOP + 0.004, energy=0.35,
               cell=2.0, surface="wood")
room(GP, -52, -16, -124, -100, 6.0, STEEL, door=("s", -36, -32), glass="nwe", glass_color=GOLD, y0=TOP,
     accent=GOLD, spacing=4.5)
DZ = -117.0
prop(GP, "exec_desk", (SX, TOP, DZ), rot=(0, 180, 0), color=WHITE, glow=GOLD)
prop(GP, "exec_chair", (SX, TOP, DZ - 1.45), rot=(0, 180, 0), color=STEEL, collide=False)  # he sits in it: shots must reach him
for x in (SX - 4.5, SX + 4.5):
    box(GP, "FlagPole", (x, TOP, DZ - 3.0), (0.1, 3.2, 0.1), GOLD)
    box(GP, "Flag", (x + 0.45, TOP + 2.1, DZ - 3.0), (0.8, 1.0, 0.03), WHITE if x < SX else ICE, panel=0.6,
        collide=False)
for x in (-49.6, -47.1, -44.6, -41.0, -23.4, -20.9, -18.4):
    prop(GP, "bookshelf", (x, TOP, -100.5), rot=(0, 180, 0), color=STEEL, glow=GOLD)
prop(GP, "wall_display", (-27.0, TOP + 1.6, -100.35), rot=(0, 180, 0), color=STEEL, glow=GOLD)
seal(GP, (SX, TOP + 4.5, -100.3), 0.9, GOLD, yaw=180)
prop(GP, "sofa", (-50.0, TOP, -111), rot=(0, -90, 0), color=WHITE)
prop(GP, "coffee_table", (-47.8, TOP, -111), rot=(0, 90, 0), color=GOLD)
prop(GP, "armchair", (-47.8, TOP, -108.6), rot=(0, 0, 0), color=WHITE)
prop(GP, "armchair", (-47.8, TOP, -113.4), rot=(0, 180, 0), color=WHITE)
prop(GP, "conference_table", (-21.0, TOP, -111), rot=(0, 90, 0), color=WHITE, glow=GOLD, scale=0.8)
for z in (-112.4, -111.0, -109.6):
    prop(GP, "office_chair", (-22.1, TOP, z), rot=(0, -90, 0), color=STEEL, collide=False)
    prop(GP, "office_chair", (-19.9, TOP, z), rot=(0, 90, 0), color=STEEL, collide=False)
for x, z in ((-50.9, -101.8), (-17.1, -101.8), (-50.9, -122.9), (-17.1, -122.9)):
    prop(GP, "planter", (x, TOP, z), color=GOLD)
for dx, dz, sx, sz in [(0, -2.5, 8, 0.06), (0, 2.5, 8, 0.06), (-4, 0, 0.06, 5), (4, 0, 0.06, 5)]:
    box(GP, "Rug", (SX + dx, TOP, -109 + dz), (sx, 0.02, sz), GOLD, glow=True, collide=False)
for x in (-44, -24):
    for z in (-105.0, -110.0, -115.0):
        prop(GP, "linear_pendant", (x, TOP + 6.0, z), rot=(0, 90, 0), color=STEEL, glow=GOLD)
spot(GP, (SX, TOP + 5.6, DZ + 3.0), (-70, 0, 0), hexc("ffe2b0"), 2.6, 10, 30)
omni(GP, (SX, TOP + 1.5, DZ - 0.3), GOLD, 0.6, 4)
omni(GP, (-44, TOP + 4, -110), GOLD, 0.7, 12)
omni(GP, (-24, TOP + 4, -110), GOLD, 0.7, 12)
S.node("Target", parent=GP, instance=TARGET, props={"transform": xf((SX, TOP, DZ - 1.55), (0, 180, 0))})
box(GP, "Balcony", (SX, TOP - 0.3, -125.6), (22, 0.3, 3.2), WHITE, panel=0.3)
box(GP, "BalconyEdge", (SX, TOP - 0.05, -127.2), (22, 0.05, 0.05), GOLD, glow=True, collide=False)
box(GP, "BalconyRail", (SX, TOP + 1.05, -127.1), (22, 0.04, 0.04), GOLD, glow=True, collide=False)
for x in range(-44, -23, 2):
    box(GP, "BalconyPost", (x, TOP, -127.1), (0.04, 1.05, 0.04), WHITE, collide=False)
for x in (-43.5, -24.5):
    prop(GP, "planter", (x, TOP, -125.2), color=GOLD)

# --- Doors -------------------------------------------------------------------------------
door("DoorB", 0, 0)
door("DoorC", 0, -24)
door("DoorD", -18, -44, axis_z=True)
door("DoorE", -34, -52)
door("DoorF", -34, -84, y=TOP)
door("DoorG", -34, -100, y=TOP)

# =======================================================================================
# ENCOUNTERS: one group per area, out of doors ahead (DECISIONS #31)
# =======================================================================================
group("Encounters")
# The lobby: 12 guards file out of the side doors and onto the mezzanines during the alarm
# cutscene and hold their aim (LobbyGuard) until the drop. Started by the story, no trigger.
lobby = S.node("LobbyEncounter", parent="Encounters", instance=WAVES, props={
    "autostart": "false", "waves": "Array[int]([12])", "enemy_color": f"Color({fmt(ENEMY_SEC)}, 1)",
    "enemy_scene": f'ExtResource("{LOBBY_GUARD}")', "first_delay": 0.2, "stagger": 0.5,
    "variant_weights": 'Dictionary[String, float]({"grunt": 3.0, "armored": 1.3, "heavy": 0.5})',
    "heavy_from_wave": 0, "max_heavy_per_wave": 1, "flee_chance": 0.4, "flee_when_left": 2})
LE = f"Encounters/{lobby}"
for i, (pos, yaw) in enumerate((((-19.5, 0, 4.0), FACE_E), ((-19.5, 0, 10.0), FACE_E), ((19.5, 0, 4.0), FACE_W),
                                ((19.5, 0, 10.0), FACE_W), ((-7.0, 0, 0.5), FACE_S), ((7.0, 0, 0.5), FACE_S),
                                ((-19.5, 5.0, 7.0), FACE_E), ((-19.5, 5.0, 16.5), FACE_E),
                                ((19.5, 5.0, 7.0), FACE_W), ((19.5, 5.0, 16.5), FACE_W))):
    spawn_door(LE, f"Door{i + 1}", pos, yaw, walk_out=1.6)

door_encounter("Security", 6, ENEMY_SEC, (0, 1.5, -2.5), (5, 3, 2),
               [("DoorW1", (-2.5, 0, -17.0), FACE_E, 1.4), ("DoorW2", (-2.5, 0, -21.0), FACE_E, 1.4),
                ("DoorE1", (2.5, 0, -19.5), FACE_W, 1.4), ("OfficeDoor", (9.5, 0, -10.0), FACE_W, 1.8)],
               stagger=0.6, tiers={"grunt": 2, "armored": 1}, heavy_from=9,
               extra=fear(["Hold the checkpoint! HOLD IT!", "He went through twelve men in thirty seconds..."],
                          flee=0.35))
door_encounter("ServerHall", 12, ENEMY_SEC, (0, 1.5, -26.5), (5, 3, 2.5),
               [("NorthDoor1", (-12.0, 0, -51.5), FACE_S, 2.2), ("NorthDoor2", (-4.0, 0, -51.5), FACE_S, 2.2),
                ("NorthDoor3", (4.0, 0, -51.5), FACE_S, 2.2), ("NorthDoor4", (12.0, 0, -51.5), FACE_S, 2.2),
                ("CatwalkDoorE1", (17.5, CW, -30.0), FACE_W, 1.0), ("CatwalkDoorE2", (17.5, CW, -38.0), FACE_W, 1.0),
                ("CatwalkDoorW1", (-17.5, CW, -40.0), FACE_E, 1.0), ("CatwalkDoorW2", (-17.5, CW, -48.0), FACE_E, 1.0)],
               stagger=0.55, min_ahead=4.0, tiers={"grunt": 2, "armored": 2, "heavy": 1}, heavy_from=0, max_heavy=2,
               extra=fear(["Heavies to the data hall! Nobody touches the racks!",
                           "Command, we need more men on the ground floor!"], flee=0.3))
door_encounter("Offices", 12, ENEMY_SEC, (-20.5, 1.5, -44), (3, 3, 4),
               [("WestDoor1", (-51.5, 0, -24.0), FACE_E, 2.0), ("WestDoor2", (-51.5, 0, -30.0), FACE_E, 2.0),
                ("WestDoor3", (-51.5, 0, -41.5), FACE_E, 2.0), ("NorthDoor1", (-39.0, 0, -51.5), FACE_S, 2.0),
                ("NorthDoor2", (-29.5, 0, -51.5), FACE_S, 2.0)],
               forward=(-1, 0, 0), stagger=0.6, tiers={"grunt": 2, "armored": 2, "heavy": 1}, heavy_from=0, max_heavy=1,
               extra=fear(["Code black on the office floor! Get the staff out!",
                           "That's Rhett. THE Rhett. Somebody tell me that's not Rhett."], flee=0.35))
door_encounter("ElevatorLobby", 9, ENEMY_SEC, (SX, 1.5, -54.5), (5, 3, 3),
               [("NorthDoor1", (-46.0, 0, -71.5), FACE_S, 2.0), ("NorthDoor2", (-22.0, 0, -71.5), FACE_S, 2.0),
                ("WestDoor", (-51.5, 0, -59.0), FACE_E, 2.0), ("EastDoor", (-16.5, 0, -59.0), FACE_W, 2.0)],
               min_ahead=3.0, stagger=0.6, tiers={"grunt": 1, "armored": 2, "heavy": 1}, heavy_from=0, max_heavy=2,
               extra=fear(["Lock down the lift! Nobody goes up!",
                           "He's cutting through everyone. Command, send everything!"], flee=0.3))
door_encounter("SkyLobby", 10, ENEMY_ELITE, (SX, TOP + 1.5, -68.2), (6, 3, 2.5),
               [("NorthDoor1", (-47.5, TOP, -83.5), FACE_S, 2.0), ("NorthDoor2", (-41.5, TOP, -83.5), FACE_S, 2.0),
                ("NorthDoor3", (-26.5, TOP, -83.5), FACE_S, 2.0), ("NorthDoor4", (-20.5, TOP, -83.5), FACE_S, 2.0)],
               health=90.0, stagger=0.6, tiers={"armored": 2, "heavy": 1}, heavy_from=0, max_heavy=2,
               extra=fear(["EXEC DETAIL|Doors opening- it's him! Weapons free!",
                           "EXEC DETAIL|Nobody gets past this floor. Nobody!"], speaker="EXEC DETAIL"))
door_encounter("Executive", 6, ENEMY_ELITE, (SX, TOP + 1.5, -85.5), (6, 3, 2),
               [("WestDoor1", (-37.5, TOP, -93.0), FACE_E, 1.4), ("EastDoor1", (-30.5, TOP, -91.0), FACE_W, 1.4),
                ("WestDoor2", (-37.5, TOP, -89.5), FACE_E, 1.4), ("EastDoor2", (-30.5, TOP, -95.0), FACE_W, 1.4)],
               health=90.0, min_ahead=2.5, stagger=0.7, tiers={"armored": 1, "heavy": 1}, heavy_from=0, max_heavy=1,
               extra=fear(["EXEC DETAIL|Sir, lock your door. He's here.", "EXEC DETAIL|...Sir? SIR?"],
                          speaker="EXEC DETAIL"))

# --- Ambience zones (spec 18): silent, no banner; the scene default is amb_complex (Main). ---
group("Zones")
zone("Lobby", ICE, -20, 20, 0, 30, ambience="amb_hotel", banner=False, height=12.0)
zone("Server Hall", ICE, -18, 18, -52, -24, ambience="amb_servers", banner=False, height=5.0)
zone("Office Floor", WHITE, -52, -18, -52, -20, ambience="amb_office", banner=False, height=4.5)
zone("Elevator Lobby", GOLD, -52, -16, -72, -52, ambience="amb_office", banner=False, height=6.0)
zone("Elevator", ICE, SX - 3, SX + 3, SZ - 3, SZ + 3, ambience="amb_complex", banner=False, height=SHAFT_TOP)
zone("Sky Lobby", GOLD, -52, -16, -84, -66, ambience="amb_office", banner=False, y0=TOP, height=6.0)
zone("Executive", GOLD, -38, -30, -100, -84, ambience="amb_office", banner=False, y0=TOP, height=5.0)
zone("Target Office", GOLD, -52, -16, -124, -100, ambience="amb_office", banner=False, y0=TOP, height=6.0)

# --- Mission -------------------------------------------------------------------------------
waypoints = {
    "desk": marker("Waypoints", "WpDesk", (0, 1.4, 14.2)),
    "B": marker("Waypoints", "WpDoorB", (0, 1.6, 0)),
    "C": marker("Waypoints", "WpDoorC", (0, 1.6, -24)),
    "D": marker("Waypoints", "WpDoorD", (-18, 1.6, -44)),
    "E": marker("Waypoints", "WpDoorE", (-34, 1.6, -52)),
    "H": marker("Waypoints", "WpElevatorDoors", (SX, 1.6, SZ - 3.6)),
    "L": marker("Waypoints", "WpTopLanding", (SX, TOP + 1.6, SZ - 4.5)),
    "F": marker("Waypoints", "WpDoorF", (SX, TOP + 1.6, -84)),
    "X": marker("Waypoints", "WpDoorG", (SX, TOP + 1.6, -100)),
    "G": marker("Waypoints", "WpTarget", (SX, TOP + 1.3, DZ - 1.55)),
}
spawns = [
    marker("Checkpoints", "CpEntrance", (0, 0, 27.5)),
    marker("Checkpoints", "CpDesk", (0, 0, 15.3)),
    marker("Checkpoints", "CpSecurity", (0, 0, -1.5)),
    marker("Checkpoints", "CpServer", (0, 0, -26.0)),
    marker("Checkpoints", "CpOffices", (-20.5, 0, -44), yaw=90),
    marker("Checkpoints", "CpElevatorLobby", (SX, 0, -54.5)),
    marker("Checkpoints", "CpRide", (SX, 0, SZ - 5.5), yaw=180),
    marker("Checkpoints", "CpSkyLobby", (SX, TOP, -68.5)),
    marker("Checkpoints", "CpExecutive", (SX, TOP, -86.0)),
    marker("Checkpoints", "CpOffice", (SX, TOP, -102)),
]
S.node("Mission", "Node", parent=".", props={"script": f'ExtResource("{DIRECTOR}")',
                                             "mission_title": '"THE LAST JOB"',
                                             "complete_subtitle": '"Mission complete"'})
steps = [  # (text, waypoint, encounter, opens, target, condition)
    ("Check in at reception", "desk", None, None, None, "Story"),
    ("Clear the lobby", "B", "Lobby", "Doors/DoorB", None, None),
    ("Push through security", "C", "Security", "Doors/DoorC", None, None),
    ("Cross the data hall", "D", "ServerHall", "Doors/DoorD", None, None),
    ("Clear the office floor", "E", "Offices", "Doors/DoorE", None, None),
    ("Secure the elevator lobby", "H", "ElevatorLobby", "Elevator", None, None),
    ("Take the elevator up", "L", None, None, None, "Elevator"),
    ("Clear the sky lobby", "F", "SkyLobby", "Doors/DoorF", None, None),
    ("Take the executive corridor", "X", "Executive", "Doors/DoorG", None, None),
    ("Keep the appointment", "G", None, None, "Rooms/Office/Target", None),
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

S.node("Story", "Node", parent=".", props={
    "script": f'ExtResource("{STORY}")',
    "clerk_path": f'NodePath("../{BP}/Clerk")',
    "encounter_path": f'NodePath("../{LE}")',
    "posts_path": f'NodePath("../{LP}")',
    "fx_path": f'NodePath("../{FX}")'})
S.node("AltitudeFog", "Node", parent=".", props={"script": f'ExtResource("{ALT_FOG}")', "top_density": 0.0075,
                                                "haze_density": 0.012})
S.node("BackdropCull", "Node", parent=".", props={
    "script": f'ExtResource("{CULL}")', "backdrop": 'NodePath("../City/North")',
    "near_backdrop": 'NodePath("../City/South")', "visible_above": 4.5,
    "rects": "Array[AABB]([AABB(-21, -1, -1, 42, 14, 32.5)])"})
# Backdrop post-pass: every NeonBox/KitBuilding under City joins group dynamic (the main
# batcher skips it; the CityBatcher takes it), and the outdoor floors move under City.
# The city splits in two: South (the avenue and the blocks across it, seen from the lobby glass)
# and North (everything else, seen only from above the lobby roof).
SOUTH_Z = 47.0
city_i = next(i for i, n in enumerate(S.nodes) if n.startswith('[node name="City" '))
S.nodes.insert(city_i + 1, '[node name="North" type="Node3D" parent="City"]')
S.nodes.insert(city_i + 2, '[node name="South" type="Node3D" parent="City"]')
for half in ("North", "South"):
    S.node("Batcher", parent=f"City/{half}", instance=BATCH,
           props={"exclude_group": '&"no_such_group"', "kit_range": 140.0})
for i, n in enumerate(S.nodes):
    head, _, rest = n.partition("\n")
    if 'parent="' not in head:
        continue
    par = head.split('parent="', 1)[1].split('"', 1)[0]
    name = head.split('name="', 1)[1].split('"', 1)[0]
    if par == "Floors" and name in ("FrontWalk", "FarWalk", "FrontRoad"):
        head = head.replace('parent="Floors"', 'parent="City/South"')
    elif par == "Floors" and name == "CityGround":
        head = head.replace('parent="Floors"', 'parent="City/North"')
    elif par == "City" and name not in ("North", "South"):
        z = 0.0
        if "transform = Transform3D(" in rest:
            z = float(rest.split("transform = Transform3D(", 1)[1].split(")", 1)[0].split(",")[11])
        half = "South" if (name == "Street" or z > SOUTH_Z) else "North"
        head = head.replace('parent="City"', f'parent="City/{half}"')
    elif par.startswith("City/Street"):
        head = head.replace('parent="City/Street', 'parent="City/South/Street')
    par = head.split('parent="', 1)[1].split('"', 1)[0]
    if par.startswith("City") and "groups=" not in head and (f'instance=ExtResource("{BOX}")' in head
                                                                or f'ExtResource("{KIT}")' in rest):
        head = head[:-1] + ' groups=["dynamic"]]'
    S.nodes[i] = head + ("\n" + rest if rest else "")
# Interior culling: the racks show from the security corridor, the hall and the office floor
# (through door D); the office pods from the offices, the hall and the elevator lobby.
S.node("RackCull", "Node", parent=".", props={
    "script": f'ExtResource("{CULL}")', "near_backdrop": f'NodePath("../{RK}")', "visible_above": 1000.0,
    "rects": "Array[AABB]([AABB(-20, -1, -53, 40, 8, 53), AABB(-53, -1, -53, 37, 8, 34)])"})
S.node("PodCull", "Node", parent=".", props={
    "script": f'ExtResource("{CULL}")', "near_backdrop": f'NodePath("../{PODS}")', "visible_above": 1000.0,
    "rects": "Array[AABB]([AABB(-53, -1, -73, 38, 8, 54), AABB(-19, -1, -53, 38, 8, 30)])"})
S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH)

Path("scenes/missions").mkdir(parents=True, exist_ok=True)
S.write("scenes/missions/complex.tscn")
print(f"wrote scenes/missions/complex.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings), "
      f"{neon_props.COUNT['props']} props")
