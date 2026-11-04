"""Generates scenes/levels/club_level.tscn: the sky bridge, PRISM and the roof (spec 23 scene 3, notes in
docs/specs/23c-club.md).

Run from the project root:  PYTHONDONTWRITEBYTECODE=1 python3 tools/gen_club.py
Re-running overwrites the scene, so edit this file, not the .tscn.

Everything is ~120 m up. Forward along the bridge is +X (Tower A, the hotel, is west; Tower B, PRISM, east);
the Plaza is far below to the south (+Z).
  BR  the sky bridge     x -38..36,  z -3..3,    y 120   glass tube between the towers; Silva checkpoint at the far end
  VE  PRISM sky door     x 36..42,   z -5..5,    y 120   vestibule, bouncers, coat check
  UP  upper level        x 42..88,   z -20..20,  y 120   west/north/south balconies + the catwalk over the hall
  VIP VIP lounges        x 50..88,   z 20..30,   y 120   three glass lounges, the city behind them
  ST  grand stair        x 72..88,   z 10.5..14  120->112 down into the hall
  HA  the hall           x 42..88,   z -20..20,  y 112   dance floor, DJ stage + LED wall (E), main bar (N), lounge (W), light bar (S)
  BH  back of house      x 42..88,   z -30..-20, y 112   corridor, kitchen, stock room, security office, lockers
  SW  service stairwell  x 88.5..96, z -24..-6   112->128 two flights to the roof
  RF  the roof           x 36..96,   z -30..30,  y 128   pool lounge (W), helipad + launch ramp (E); the jump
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
FIRE = S.ext_res("Script", "res://scripts/world/fire_fx.gd")
FLICKER = S.ext_res("Script", "res://scripts/world/flicker.gd")
SPAWN_DOOR = S.ext_res("Script", "res://scripts/world/spawn_door.gd")
DOOR = S.ext_res("Script", "res://scripts/world/door.gd")
CROWD = S.ext_res("Script", "res://scripts/world/crowd.gd")
PERSON = S.ext_res("Script", "res://scripts/world/crowd_person.gd")
COMMOTION = S.ext_res("Script", "res://scripts/market/commotion.gd")
FLAG = S.ext_res("Script", "res://scripts/market/flag_condition.gd")
ALLDONE = S.ext_res("Script", "res://scripts/market/all_done.gd")
DROPS = S.ext_res("Script", "res://scripts/market/cred_drops.gd")
CITY_TRAFFIC = S.ext_res("Script", "res://scripts/world/city_traffic.gd")
DANCE_SHADER = S.ext_res("Shader", "res://shaders/dance_floor.gdshader")
LINE_MAT = S.ext_res("Material", "res://assets/materials/neon_line.tres")
BEAT = S.ext_res("Script", "res://scripts/club/club_beat.gd")
SOUND = S.ext_res("Script", "res://scripts/club/club_sound.gd")
ATMOS = S.ext_res("Script", "res://scripts/club/club_atmosphere.gd")
HELI = S.ext_res("Script", "res://scripts/club/club_helicopter.gd")
JUMP = S.ext_res("Script", "res://scripts/club/jump_assist.gd")
BLINK = S.ext_res("Script", "res://scripts/club/beacon_blink.gd")

# --- Palettes (spec 23) ------------------------------------------------------------------
PURPLE, PINK, GREEN = hexc("b026ff"), hexc("ff2e9a"), hexc("4dff6a")   # PRISM
YELLOW = hexc("ffe53d")                                                 # PRISM enemies
ELITE = hexc("ffcc40")                                                  # Silva elites (Garett's own men)
VIOLET, BLUE, PALE = hexc("8c4dff"), hexc("3d7bff"), hexc("e8e4ff")     # the Zenith hotel
GOLD, CREAM, CYAN = hexc("ffd36b"), hexc("fff4d6"), hexc("2ee6ff")      # the Plaza
WALL_CLUB = hexc("6a1fb0")
DEEP = hexc("3a1a6a")
STEEL = hexc("5a5a8a")
WHITE = hexc("e6ecff")
ALARM = hexc("ff2633")
AMBER = hexc("ffb347")
WARM = hexc("ffc27a")
TEAL = hexc("2ee6c8")
BYSTANDER = hexc("e8dcc0")
POOL = hexc("33d6ff")
MAG, VIO, SKY = hexc("ff26d9"), hexc("9933ff"), hexc("1accff")
NEON = [MAG, SKY, VIO, GOLD, PINK, hexc("39ffb0")]

Y_BR = 120.0    # bridge deck and PRISM's upper level
Y_MAIN = 112.0  # the hall (main floor)
Y_ROOF = 128.0  # the roof
FACE_N, FACE_S, FACE_W, FACE_E = 0, 180, 90, -90  # prop yaw: front faces -Z / +Z / -X / +X
R = neon_gen.rng
PR = random.Random(2324)  # people

S.node("Club", "Node3D", parent=None, groups=["navigation_source"])
for g in ("Floors", "Ground", "Bridge", "Towers", "Interiors", "Dressing", "Signs", "Lights", "Show", "People",
          "Waypoints", "Checkpoints", "Doors", "Encounters", "Zones", "Mission", "Story"):
    group(g)
S.node("City", "Node3D", parent=".", groups=["dynamic"])


# =======================================================================================
# HELPERS
# =======================================================================================
def omni(parent, pos, color, energy=1.0, rng_=8.0, atten=1.2, name="Light"):
    return S.node(name, "OmniLight3D", parent=parent, props={
        "transform": xf(pos), "light_color": f"Color({fmt(color)}, 1)", "light_energy": energy,
        "omni_range": rng_, "omni_attenuation": atten, "shadow_enabled": "false", "light_volumetric_fog_energy": 0.0})


def spot(parent, pos, rot, color, energy=2.0, rng_=12.0, angle=35.0, name="Spot"):
    return S.node(name, "SpotLight3D", parent=parent, props={
        "transform": xf(pos, rot), "light_color": f"Color({fmt(color)}, 1)", "light_energy": energy,
        "spot_range": rng_, "spot_angle": angle, "shadow_enabled": "false"})


def flicker(parent, name, pattern="buzz"):
    return S.node(name, "Node3D", parent=parent, props={"script": f'ExtResource("{FLICKER}")',
                                                        "pattern": f'"{pattern}"'})


def fire(parent, pos, energy=1.8, rng_=7.0, radius=0.22):
    S.node("Fire", "Node3D", parent=parent, props={"transform": xf(pos), "script": f'ExtResource("{FIRE}")',
                                                   "kind": '"fire"', "light_energy": energy, "light_range": rng_,
                                                   "radius": radius})


def marker(parent, name, pos, yaw=0.0):
    return S.node(name, "Marker3D", parent=parent, props={"transform": xf(pos, (0, yaw, 0))})


def slab(parent, name, x0, x1, z0, z1, top, color, thick=0.5, panel=0.0, surface="concrete", collide=True):
    """A floor slab whose top surface is at `top`."""
    return box(parent, name, ((x0 + x1) / 2, top - thick, (z0 + z1) / 2), (x1 - x0, thick, z1 - z0), color,
               panel=panel, surface=surface, collide=collide)


def wall(parent, x0, z0, x1, z1, y0, h, color, openings=(), thick=0.4, panel=0.35, lintel=3.0, style=None,
         faces=None, accent=None, lit=0.25):
    """An axis-aligned wall from (x0, z0) to (x1, z1) with door openings [(a, b)] in along-axis world
    coordinates (lintels above them at y0 + lintel). style = kit style ("interior") for dressed faces."""
    along_x = abs(x1 - x0) > abs(z1 - z0)
    a0, a1 = (min(x0, x1), max(x0, x1)) if along_x else (min(z0, z1), max(z0, z1))
    fixed = z0 if along_x else x0
    segs, cur = [], a0
    for oa, ob in sorted(openings):
        segs.append((cur, oa))
        mid = (oa + ob) / 2
        if h - lintel > 0.05:
            pos = (mid, y0 + lintel, fixed) if along_x else (fixed, y0 + lintel, mid)
            size = (ob - oa, h - lintel, thick) if along_x else (thick, h - lintel, ob - oa)
            box(parent, "Lintel", pos, size, color, panel=0.0)
        cur = ob
    segs.append((cur, a1))
    for sa, sb in segs:
        if sb - sa < 0.05:
            continue
        mid = (sa + sb) / 2
        pos = (mid, y0, fixed) if along_x else (fixed, y0, mid)
        size = (sb - sa, h, thick) if along_x else (thick, h, sb - sa)
        if style:
            kit(parent, "Wall", pos, size, color, style, faces=faces if faces is not None else ((PZ | NZ) if along_x else (PX | NX)),
                accent=accent, lit=lit, roof=False, panel=0.0 if style == "interior" else 0.15)
        else:
            box(parent, "Wall", pos, size, color, panel=panel)


GLASS_MAT = S.sub_res("StandardMaterial3D", {
    "transparency": 1, "cull_mode": 2, "shading_mode": 0, "albedo_color": "Color(0.55, 0.6, 1, 0.035)",
    "metallic_specular": 0.9, "roughness": 0.04})
GLASS_FLOOR_MAT = S.sub_res("StandardMaterial3D", {
    "transparency": 1, "cull_mode": 2, "shading_mode": 0, "albedo_color": "Color(0.5, 0.75, 1, 0.05)",
    "metallic_specular": 1.0, "roughness": 0.02})
_GLASS_MESH = {}


def glass(parent, name, pos, size, rot=(0, 0, 0), collide=True, mat=None):
    """A clear glass pane (centre `pos`, box `size`): a faint transparent box plus a collider."""
    key = (tuple(round(s, 3) for s in size), mat)
    if key not in _GLASS_MESH:
        _GLASS_MESH[key] = S.sub_res("BoxMesh", {"size": f"Vector3({fmt(size)})",
                                                 "material": f'SubResource("{mat or GLASS_MAT}")'})
    S.node(name, "MeshInstance3D", parent=parent, props={
        "transform": xf(pos, rot), "mesh": f'SubResource("{_GLASS_MESH[key]}")', "cast_shadow": 0})
    if collide:
        collider(name + "Col", parent, pos, size, rot=rot)


def balustrade(parent, x0, z0, x1, z1, y, color, h=1.1, posts=2.5, glow=None, pane=True):
    """A glass balustrade: posts, a glowing handrail, clear glass, a collider up to the rail."""
    along_x = abs(x1 - x0) > abs(z1 - z0)
    ln = abs(x1 - x0) if along_x else abs(z1 - z0)
    n = max(1, round(ln / posts))
    for i in range(n + 1):
        t = i / n
        box(parent, "Post", (x0 + (x1 - x0) * t, y, z0 + (z1 - z0) * t), (0.08, h, 0.08), color, collide=False)
    mid = ((x0 + x1) / 2, y, (z0 + z1) / 2)
    size = (ln, 0.035, 0.05) if along_x else (0.05, 0.035, ln)
    box(parent, "Rail", (mid[0], y + h, mid[2]), size, glow or color, glow=glow is not None, collide=False)
    gsize = (ln, h - 0.1, 0.03) if along_x else (0.03, h - 0.1, ln)
    if pane:
        glass(parent, "Pane", (mid[0], y + h / 2, mid[2]), gsize, collide=False)
    else:
        box(parent, "MidRail", (mid[0], y + h * 0.5, mid[2]), size, color, collide=False)
    collider("BalCol", parent, (mid[0], y + 0.7, mid[2]), (ln, 1.4, 0.15) if along_x else (0.15, 1.4, ln))


def tube(parent, pos, size, color, rot=(0, 0, 0), dynamic=False):
    box(parent, "Tube", pos, size, color, rot=rot, glow=True, collide=False, dynamic=dynamic)


def sign(parent, text, pos, yaw, color, size=1.0, energy=1.5, outline=True, pitch=0.0):
    """Glowing text (Label3D, unshaded) like a neon tube sign; faces +Z rotated by yaw."""
    c = tuple(v * energy for v in color)
    props = {"transform": xf(pos, (pitch, yaw, 0)), "text": f'"{text}"', "font_size": 96,
             "pixel_size": round(0.006 * size, 5), "modulate": f"Color({fmt(c)}, 1)", "shaded": "false",
             "double_sided": "false", "outline_size": 18 if outline else 0,
             "outline_modulate": f"Color({fmt(tuple(v * 0.35 for v in color))}, 1)",
             "texture_filter": 4, "render_priority": 1}
    return S.node("Sign", "Label3D", parent=parent, props=props)


def sign_board(parent, text, pos, yaw, color, w, h, frame=None, size=1.0, light=True):
    """A framed sign board on a wall: dark panel, glowing border, glowing text; pos = centre."""
    rad = math.radians(yaw)
    fx, fz = math.sin(rad), math.cos(rad)
    rx, rz = math.cos(rad), -math.sin(rad)
    frame = frame or color
    box(parent, "Board", (pos[0], pos[1] - h / 2, pos[2]), (w, h, 0.12), tuple(v * 0.5 for v in frame),
        rot=(0, yaw, 0), collide=False)
    for s in (-1, 1):
        box(parent, "BoardEdge", (pos[0] + rx * s * w / 2 + fx * 0.07, pos[1] - h / 2, pos[2] + rz * s * w / 2 + fz * 0.07),
            (0.05, h, 0.04), frame, rot=(0, yaw, 0), glow=True, collide=False)
        box(parent, "BoardEdge", (pos[0] + fx * 0.07, pos[1] + (h / 2 - 0.05 if s > 0 else -h / 2), pos[2] + fz * 0.07),
            (w, 0.05, 0.04), frame, rot=(0, yaw, 0), glow=True, collide=False)
    sign("Signs", text, (pos[0] + fx * 0.1, pos[1], pos[2] + fz * 0.1), yaw, color, size)
    if light:
        omni("Lights", (pos[0] + fx * 1.2, pos[1], pos[2] + fz * 1.2), color, 0.7, 6)


def cable(parent, a, b, sag=0.6, color=(0.3, 0.3, 0.4), segs=6):
    pts = []
    for i in range(segs + 1):
        t = i / segs
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t), a[2] + (b[2] - a[2]) * t))
    for p, q in zip(pts, pts[1:]):
        mid = tuple((p[i] + q[i]) / 2 for i in range(3))
        dx, dy, dz = q[0] - p[0], q[1] - p[1], q[2] - p[2]
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        yaw = math.degrees(math.atan2(-dx, -dz))
        pitch = math.degrees(math.atan2(dy, math.hypot(dx, dz)))
        box(parent, "Cable", (mid[0], mid[1] - 0.015, mid[2]), (0.03, 0.03, ln), color, rot=(pitch, yaw, 0),
            collide=False, thickness=0.004)


def bulb_line(parent, a, b, sag=0.5, every=0.9, color=WARM):
    """Festoon string lights: a sagging cable with glowing bulbs (no lights of their own)."""
    cable(parent, a, b, sag, color=(0.3, 0.28, 0.3), segs=6)
    ln = math.dist(a, b)
    n = max(2, int(ln / every))
    for i in range(1, n):
        t = i / n
        x, z = a[0] + (b[0] - a[0]) * t, a[2] + (b[2] - a[2]) * t
        y = a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t)
        box(parent, "Bulb", (x, y - 0.12, z), (0.07, 0.1, 0.07), color, glow=True, collide=False)


def grunt(parent, name, pos, yaw, color=YELLOW, kind="gun", variant="grunt", pose="guard", neutral=False,
          bystander=False, accessories=None, unaware=False, drops=None, patrol=None):
    props = {"transform": xf(pos, (0, yaw, 0)), "faction_color": f"Color({fmt(color)}, 1)",
             "variant": f'"{variant}"', "weapon_kind": f'"{kind}"', "idle_pose": f'"{pose}"'}
    if neutral:
        props["neutral"] = "true"
    if unaware:
        props["unaware"] = "true"
    if bystander:
        props["bystander"] = "true"
    if drops:
        props["drops"] = f'"{drops}"'
    if patrol:
        props["patrol"] = "PackedVector3Array(" + ", ".join(fmt(p) for p in patrol) + ")"
    if accessories is not None:
        props["accessories"] = "Array[String]([" + ", ".join(f'"{a}"' for a in accessories) + "])"
    return S.node(name, parent=parent, instance=GRUNT, props=props)


def lines(*ls):
    return "Array[String]([" + ", ".join(f'"{l}"' for l in ls) + "])"


def squad(name, alert_lines, speaker="SILVA", trigger=None, flee=0.0):
    props = {"script": f'ExtResource("{SQUAD}")', "on_alert_lines": lines(*alert_lines),
             "chatter_speaker": f'"{speaker}"'}
    if flee:
        props["flee_chance"] = flee
    path = "Encounters/" + S.node(name, "Node3D", parent="Encounters", props=props)
    if trigger:
        pos, size = trigger
        t = S.node("Trigger", "Area3D", parent=path, props={"transform": xf(pos)})
        shape = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt(size)})"})
        S.node("Shape", "CollisionShape3D", parent=f"{path}/{t}", props={"shape": f'SubResource("{shape}")'})
    return path


def spawn_door(enc, name, pos, yaw, width=1.6, walk_out=2.2, frame=WALL_CLUB, leaf=hexc("4a2a6a")):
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


def door_encounter(area, count, color, doors, forward, trigger=None, stagger=0.8, **kw):
    """One group of `count` enemies that file out of `doors` [(name, pos, yaw, walk_out)] ahead along
    `forward`. Started by a Commotion (trigger None: the volume sits far away) or a trigger box."""
    extra = kw.pop("extra", {})
    extra.update({"stagger": stagger, "route_forward": f"Vector3({fmt(forward)})", "min_ahead": 5.0,
                  "first_delay": 1.0})
    tpos, tsize = trigger if trigger else ((0, -50, 0), (1, 1, 1))
    encounter(area, [count], color, tpos, tsize, [], extra=extra, **kw)
    enc = f"Encounters/{area}Encounter"
    for name, pos, yaw, walk in doors:
        spawn_door(enc, name, pos, yaw, walk_out=walk)
    return enc


def sliding_door(name, x, y, z, width=3.0, axis_z=False, color=PINK):
    """A locked sliding double door (Door): red until a MissionStep opens it."""
    n = S.node(name, "Node3D", parent="Doors", props={
        "transform": xf((x, y, z)), "script": f'ExtResource("{DOOR}")', "width": width,
        "height": 3.0, "axis_z": "true" if axis_z else "false"})
    size = (0.2, 3.0, width / 2) if axis_z else (width / 2, 3.0, 0.2)
    for leaf in ("LeafL", "LeafR"):
        box(f"Doors/{n}", leaf, (0, 0, 0), size, ALARM, panel=0.4, dynamic=True)
    strip = (0.12, 0.12, width + 0.4) if axis_z else (width + 0.4, 0.12, 0.12)
    box("Doors", f"{name}Strip", (x, y + 3.05, z), strip, color, glow=True, collide=False)
    return n


def stair_flight(parent, x0, x1, z0, z1, y_low, y_high, color, along="x", rail=None):
    """A flight of steps from the low end to the high end with an invisible ramp collider.
    along "x": rises from x0 to x1 (x1 may be < x0); "z": from z0 to z1."""
    h = y_high - y_low
    if along == "x":
        run = x1 - x0
        n = max(6, int(abs(run) / 0.32))
        zc, w = (z0 + z1) / 2, abs(z1 - z0)
        for i in range(n):
            xa = x0 + run * i / n
            box(parent, "Step", (xa + run / n / 2, y_low + h * i / n, zc), (abs(run) / n + 0.01, h / n + 0.02, w),
                color, collide=False, panel=0.0)
        ang = math.degrees(math.atan2(h, abs(run)))
        rz = ang if run > 0 else -ang
        collider("StairRamp", parent, ((x0 + x1) / 2, y_low + h / 2 - 0.08, zc), (math.hypot(run, h), 0.2, w),
                 rot=(0, 0, rz), surface="metal")
        # Stringers (side beams) under the steps.
        for zz in (min(z0, z1) + 0.06, max(z0, z1) - 0.06):
            box(parent, "Stringer", ((x0 + x1) / 2, y_low + h / 2 - 0.4, zz), (math.hypot(run, h), 0.35, 0.12),
                color, rot=(0, 0, rz), collide=False)
            if rail:
                box(parent, "StairRail", ((x0 + x1) / 2, y_low + h / 2 + 1.0, zz), (math.hypot(run, h), 0.05, 0.05),
                    rail, rot=(0, 0, rz), glow=True, collide=False)
    else:
        run = z1 - z0
        n = max(6, int(abs(run) / 0.32))
        xc, w = (x0 + x1) / 2, abs(x1 - x0)
        for i in range(n):
            za = z0 + run * i / n
            box(parent, "Step", (xc, y_low + h * i / n, za + run / n / 2), (w, h / n + 0.02, abs(run) / n + 0.01),
                color, collide=False, panel=0.0)
        ang = math.degrees(math.atan2(h, abs(run)))
        rx = -ang if run > 0 else ang
        collider("StairRamp", parent, (xc, y_low + h / 2 - 0.08, (z0 + z1) / 2), (w, 0.2, math.hypot(run, h)),
                 rot=(rx, 0, 0), surface="metal")
        for xx in (min(x0, x1) + 0.06, max(x0, x1) - 0.06):
            box(parent, "Stringer", (xx, y_low + h / 2 - 0.4, (z0 + z1) / 2), (0.12, 0.35, math.hypot(run, h)),
                color, rot=(rx, 0, 0), collide=False)
            if rail:
                box(parent, "StairRail", (xx, y_low + h / 2 + 1.0, (z0 + z1) / 2), (0.05, 0.05, math.hypot(run, h)),
                    rail, rot=(rx, 0, 0), glow=True, collide=False)


def backbar(pos, facing, glow):
    """A cheap 2 m bay of lit back-bar shelving (boxes batch; the bottle_shelf prop is ~40k triangles)."""
    x, y, z = pos
    along_x = facing[0] == "z"
    sgn = 1 if facing[1] == "+" else -1
    w = (2.0, 0.3) if along_x else (0.3, 2.0)
    box("Interiors", "BackBar", (x, y, z), (w[0], 2.2, w[1]), PURPLE, panel=0.0, collide=True)
    for k, yy in enumerate((0.95, 1.4, 1.85)):
        off = 0.17 * sgn
        p = (x, y + yy, z + off) if along_x else (x + off, y + yy, z)
        box("Interiors", "BackShelf", p, (1.9, 0.03, 0.05) if along_x else (0.05, 0.03, 1.9), glow, glow=True,
            collide=False)
        for j in range(4):
            d = -0.7 + j * 0.45 + PR.uniform(-0.08, 0.08)
            bp = (x + d, y + yy + 0.03, z + off * 0.6) if along_x else (x + off * 0.6, y + yy + 0.03, z + d)
            box("Interiors", "Bottles", bp, (0.22, PR.uniform(0.2, 0.3), 0.08) if along_x else (0.08, PR.uniform(0.2, 0.3), 0.22),
                PR.choice([AMBER, GREEN, PINK, CYAN, PALE]), collide=False)


def color_civ():
    return hsv(PR.random(), PR.uniform(0.3, 0.6), 1.0)


def hsv(h, s, v):
    import colorsys
    return colorsys.hsv_to_rgb(h, s, v)


def face_to(p, q):
    return math.degrees(math.atan2(-(q[0] - p[0]), -(q[1] - p[1])))


# =======================================================================================
# BR: THE SKY BRIDGE (y 120, x -38..36)
# =======================================================================================
BX0, BX1 = -38.0, 36.0
BW = 3.0  # half width
collider("DeckCol", "Bridge", ((BX0 + BX1) / 2, Y_BR - 0.2, 0), (BX1 - BX0, 0.4, 2 * BW), surface="tile")
GLASS_X = (-24.0, 22.0)  # the glass-floored middle (see the Plaza 120 m below)
for z0, z1 in ((-BW, -1.0), (1.0, BW)):
    box("Bridge", "Deck", ((BX0 + BX1) / 2, Y_BR - 0.35, (z0 + z1) / 2), (BX1 - BX0, 0.35, z1 - z0), STEEL,
        collide=False)
for x0, x1 in ((BX0, GLASS_X[0]), (GLASS_X[1], BX1)):
    box("Bridge", "Deck", ((x0 + x1) / 2, Y_BR - 0.35, 0), (x1 - x0, 0.35, 2.0), STEEL, collide=False)
for z0, z1 in ((-BW, -1.0), (1.0, BW)):
    floor_plane(f"BridgeFloor{'N' if z0 < 0 else 'S'}", BX0, BX1, z0, z1, VIOLET, PURPLE, y=Y_BR + 0.006,
                energy=0.45, variant="lobby", cell=2.4, surface="tile")
for x0, x1 in ((BX0, GLASS_X[0]), (GLASS_X[1], BX1)):
    floor_plane("BridgeFloorEnd", x0, x1, -1.0, 1.0, VIOLET, PURPLE, y=Y_BR + 0.008, energy=0.45, variant="lobby",
                cell=2.4, surface="tile")
# The glass floor strip: clear panes on a frame, the deck edges glowing either side.
for i in range(int((GLASS_X[1] - GLASS_X[0]) / 2.3)):
    x = GLASS_X[0] + 1.15 + i * 2.3
    glass("Bridge", "FloorGlass", (x, Y_BR - 0.03, 0), (2.25, 0.04, 1.96), collide=False, mat=GLASS_FLOOR_MAT)
    box("Bridge", "GlassFrame", (x + 1.15, Y_BR - 0.3, 0), (0.08, 0.3, 2.0), STEEL, collide=False)
for z in (-1.0, 1.0):
    tube("Bridge", ((GLASS_X[0] + GLASS_X[1]) / 2, Y_BR - 0.02, z), (GLASS_X[1] - GLASS_X[0], 0.03, 0.05), CYAN)
# Under-deck girders and bracing (seen through the glass and from the ends).
for z in (-2.6, 2.6):
    box("Bridge", "Girder", ((BX0 + BX1) / 2, Y_BR - 2.2, z), (BX1 - BX0, 1.85, 0.6), DEEP, panel=0.3, collide=False)
x = BX0 + 3
while x < BX1 - 3:
    box("Bridge", "Brace", (x + 2.4, Y_BR - 2.0, 0), (0.2, 0.2, 5.0), DEEP, rot=(0, 30, 0), collide=False)
    box("Bridge", "Brace", (x + 2.4, Y_BR - 2.0, 0), (0.2, 0.2, 5.0), DEEP, rot=(0, -30, 0), collide=False)
    x += 4.8
# Portal ribs every 4.8 m: posts, a faceted arch, glass between; a glowing handrail and kick strip.
RIB_H, RIB_TOP = 3.4, 4.5
ribs = []
x = BX0 + 2.0
while x < BX1 - 1.0:
    ribs.append(x)
    x += 4.8
for i, x in enumerate(ribs):
    t = (x - BX0) / (BX1 - BX0)
    col = lerp_c(VIOLET, PURPLE, t)
    for s in (-1, 1):
        box("Bridge", "RibPost", (x, Y_BR, s * BW), (0.22, RIB_H, 0.22), col, collide=False)
        # Slanted shoulder from the post top to the ridge.
        dz, dy = BW - 1.3, RIB_TOP - RIB_H
        ln = math.hypot(dz, dy)
        ang = math.degrees(math.atan2(dy, dz))
        box("Bridge", "RibArm", (x, Y_BR + RIB_H + dy / 2 - 0.1, s * (1.3 + dz / 2)), (0.2, 0.2, ln), col,
            rot=(s * ang, 0, 0), collide=False)
    box("Bridge", "RibRidge", (x, Y_BR + RIB_TOP - 0.1, 0), (0.2, 0.2, 2.6), col, collide=False)
# Glass skin: one long pane per side (the roof is open framing: the sky shows between the ribs).
for s_ in (-1, 1):
    glass("Bridge", "SideGlass", ((BX0 + BX1) / 2, Y_BR + RIB_H / 2, s_ * BW), (BX1 - BX0, RIB_H, 0.03), collide=False)
for s in (-1, 1):
    collider("SideGlassCol", "Bridge", ((BX0 + BX1) / 2, Y_BR + 2.0, s * (BW + 0.05)), (BX1 - BX0, 4.0, 0.12))
    box("Bridge", "Handrail", ((BX0 + BX1) / 2, Y_BR + 1.0, s * (BW - 0.12)), (BX1 - BX0, 0.06, 0.08), STEEL,
        collide=False)
    box("Bridge", "KickStrip", ((BX0 + BX1) / 2, Y_BR + 0.05, s * (BW - 0.05)), (BX1 - BX0, 0.04, 0.04), VIOLET,
        glow=True, collide=False)
    box("Bridge", "Sill", ((BX0 + BX1) / 2, Y_BR, s * (BW - 0.03)), (BX1 - BX0, 0.12, 0.1), STEEL, collide=False)
    box("Bridge", "Eave", ((BX0 + BX1) / 2, Y_BR + RIB_H - 0.08, s * BW), (BX1 - BX0, 0.12, 0.14), STEEL, collide=False)
box("Bridge", "RidgeLine", ((BX0 + BX1) / 2, Y_BR + RIB_TOP, 0), (BX1 - BX0, 0.04, 0.04), PALE, glow=True,
    collide=False)
# Planters and benches along the walls (cover), light pillars between.
for i, x in enumerate((-30.0, -19.0, -8.0, 4.0, 15.0)):
    s = -1 if i % 2 == 0 else 1
    prop("Dressing", "planter", (x, Y_BR, s * 2.15), rot=(0, 45, 0), color=lerp_c(VIOLET, PURPLE, (x - BX0) / 74),
         glow=GREEN)
    prop("Dressing", "bench", (x + 3.6, Y_BR, -s * 2.4), rot=(0, 0 if s > 0 else 180, 0), color=PALE)
# Key lights: cool pale at the hotel end turning PRISM purple/pink at the far end, alternating sides.
for i, x in enumerate((-33.0, -21.0, -9.0, 3.0, 15.0)):
    t = (x - BX0) / (BX1 - BX0)
    c = lerp_c(PALE, PURPLE, t)
    s = -1 if i % 2 == 0 else 1
    omni("Lights", (x, Y_BR + 3.2, s * 2.2), c, 1.1, 11)
    box("Bridge", "Downlight", (x, Y_BR + RIB_H - 0.05, s * 2.6), (0.6, 0.05, 0.25), c, glow=True, collide=False)
# Signs on the bridge.
sign("Signs", "ZENITH  SKYWALK", (-36.0, Y_BR + 3.1, 0), 90, PALE, size=0.9)
sign("Signs", "PRISM  ->", (-30.0, Y_BR + 2.8, -2.92), 0, PINK, size=0.8)
sign("Signs", "PRISM  ->", (-30.0, Y_BR + 2.8, 2.92), 180, PINK, size=0.8)

# --- The Silva checkpoint at the PRISM end (cover for the bridge fight) -------------------
prop("Dressing", "jersey_barrier", (25.0, Y_BR, -1.2), rot=(0, 75, 0), color=YELLOW)
prop("Dressing", "jersey_barrier", (27.5, Y_BR, 1.6), rot=(0, 100, 0), color=YELLOW)
prop("Dressing", "crate_stack", (31.0, Y_BR, -1.9), rot=(0, 90, 0), color=hexc("8a6a4a"))
prop("Dressing", "security_scanner", (33.4, Y_BR, 0.9), rot=(0, FACE_W, 0), color=YELLOW, glow=ALARM)
prop("Dressing", "cardboard_boxes", (21.5, Y_BR, 2.2), rot=(0, 20, 0), color=hexc("8a6a4a"))
for z in (-2.2, 2.2):
    prop("Dressing", "stanchion", (29.0, Y_BR, z), rot=(0, 0, 0), color=PINK)
# A portable work light glaring down the bridge (the enemies' end is lit harsh and white).
box("Dressing", "WorkLightMast", (34.2, Y_BR, -2.2), (0.12, 2.6, 0.12), STEEL, collide=False)
box("Dressing", "WorkLightLamp", (34.2, Y_BR + 2.6, -2.2), (0.5, 0.35, 0.2), WHITE, glow=True, collide=False,
    rot=(0, 70, 0))
spot("Lights", (33.8, Y_BR + 2.65, -2.0), (-12, 95, 0), WHITE, 2.2, 26, 24)
omni("Lights", (30.0, Y_BR + 3.0, 0), WARM, 1.0, 9)

# =======================================================================================
# TOWERS (Tower A: the Zenith hotel, west; Tower B: PRISM, east)
# =======================================================================================
TA = (-72.0, -38.0, -17.0, 17.0)
box("Towers", "TowerALower", ((TA[0] + TA[1]) / 2, 0, 0), (TA[1] - TA[0], 112.0, TA[3] - TA[2]), VIOLET, panel=1.0)
kit("Towers", "TowerATop", ((TA[0] + TA[1]) / 2, 112.0, 0), (TA[1] - TA[0], 26.0, TA[3] - TA[2]), VIOLET, "tower",
    faces=PX | PZ | NZ, accent=BLUE, lit=0.45, clear=(-4.0, 4.0, 13.0))
box("Towers", "TowerACrown", ((TA[0] + TA[1]) / 2, 138.0, 0), (TA[1] - TA[0] + 0.4, 0.3, TA[3] - TA[2] + 0.4), BLUE,
    glow=True, collide=False)
prop("Dressing", "beacon_mast", (-55.0, 138.3, 0.0), color=STEEL, glow=ALARM, collide=False)
# The penthouse bridge door (closed behind Rhett) in a gold frame, the ZENITH name over it.
box("Towers", "PenthouseDoor", (TA[1] + 0.05, Y_BR, 0), (0.2, 3.0, 3.0), hexc("2a2050"), panel=0.4, collide=False)
for z in (-1.6, 1.6):
    box("Towers", "DoorJamb", (TA[1] + 0.1, Y_BR, z), (0.25, 3.3, 0.2), GOLD, collide=False)
box("Towers", "DoorHead", (TA[1] + 0.1, Y_BR + 3.2, 0), (0.25, 0.2, 3.4), GOLD, glow=True, collide=False)
sign("Signs", "ZENITH", (TA[1] + 0.15, Y_BR + 9.0, 0), 90, GOLD, size=5.0)
# Lit window bands down the hotel's east and south faces (seen from the bridge).
for k in range(26):
    y = 8 + k * 4.0 + R.uniform(-0.5, 0.5)
    if R.random() < 0.7:
        bw = R.uniform(8, 30)
        box("Towers", "Band", (TA[1] + 0.12, y, R.uniform(-16 + bw / 2, 16 - bw / 2) if bw < 32 else 0),
            (0.1, R.uniform(0.4, 1.0), min(bw, 33)), R.choice([VIOLET, BLUE, PALE, GOLD]), glow=True, collide=False)
    if R.random() < 0.7:
        bw = R.uniform(8, 30)
        box("Towers", "Band", ((TA[0] + TA[1]) / 2 + R.uniform(-(33 - bw) / 2, (33 - bw) / 2), y, TA[3] + 0.12),
            (bw, R.uniform(0.4, 1.0), 0.1), R.choice([VIOLET, BLUE, PALE, GOLD]), glow=True, collide=False)

TB = (36.0, 96.0, -30.0, 30.0)
box("Towers", "TowerBLower", ((TB[0] + TB[1]) / 2, 0, 0), (TB[1] - TB[0], Y_MAIN - 0.5, TB[3] - TB[2]), WALL_CLUB,
    panel=1.0)
for k in range(24):
    y = 6 + k * 4.2 + R.uniform(-0.5, 0.5)
    for face in ("w", "s"):
        if R.random() < 0.6:
            bw = R.uniform(8, 40)
            if face == "w":
                box("Towers", "Band", (TB[0] - 0.12, y, R.uniform(-30 + bw / 2, 30 - bw / 2)), (0.1, 0.6, bw),
                    R.choice([PURPLE, PINK, GREEN]), glow=True, collide=False)
            else:
                box("Towers", "Band", (R.uniform(36 + bw / 2, 96 - bw / 2), y, TB[3] + 0.12), (bw, 0.6, 0.1),
                    R.choice([PURPLE, PINK, GREEN]), glow=True, collide=False)
# The club storeys' outer walls (y 111.5..128): west face with the sky door, glass to the south (VIP).
OUT_H = Y_ROOF - Y_MAIN + 0.5
wall("Towers", TB[0], TB[2], TB[0], -5.0, Y_MAIN - 0.5, OUT_H, WALL_CLUB, thick=0.5, panel=0.5)
wall("Towers", TB[0], 5.0, TB[0], TB[3], Y_MAIN - 0.5, OUT_H, WALL_CLUB, thick=0.5, panel=0.5)
box("Towers", "SkyDoorBelow", (TB[0], Y_MAIN - 0.5, 0), (0.5, Y_BR - Y_MAIN + 0.5, 10.0), WALL_CLUB, panel=0.5)
box("Towers", "SkyDoorAbove", (TB[0], Y_BR + 3.4, 0), (0.5, Y_ROOF - Y_BR - 3.4, 10.0), WALL_CLUB, panel=0.5)
for z0, z1 in ((-5.0, -1.5), (1.5, 5.0)):  # glass either side of the sliding door
    glass("Towers", "SkyGlass", (TB[0], Y_BR + 1.7, (z0 + z1) / 2), (0.05, 3.4, z1 - z0))
    box("Towers", "SkyMullion", (TB[0], Y_BR, z0), (0.12, 3.4, 0.12), PINK, collide=False)
wall("Towers", TB[1], TB[2], TB[1], TB[3], Y_MAIN - 0.5, OUT_H, WALL_CLUB, thick=0.5, panel=0.5)
wall("Towers", TB[0], TB[2], TB[1], TB[2], Y_MAIN - 0.5, OUT_H, WALL_CLUB, thick=0.5, panel=0.5)
wall("Towers", TB[0], TB[3], 50.0, TB[3], Y_MAIN - 0.5, OUT_H, WALL_CLUB, thick=0.5, panel=0.5)
wall("Towers", 88.0, TB[3], TB[1], TB[3], Y_MAIN - 0.5, OUT_H, WALL_CLUB, thick=0.5, panel=0.5)
box("Towers", "VipUnder", (69.0, Y_MAIN - 0.5, TB[3]), (38.0, Y_BR - Y_MAIN + 0.5, 0.5), WALL_CLUB, panel=0.5)
sliding_door("SkyDoor", TB[0], Y_BR, 0.0, width=3.0, axis_z=True)
# PRISM's name on the west face over the sky door, a tall blade sign down the south-west corner.
sign("Signs", "PRISM", (TB[0] - 0.3, Y_BR + 5.6, 0), -90, PINK, size=6.0)
for k, c in enumerate((PURPLE, PINK, GREEN)):
    box("Signs", "Chevron", (TB[0] - 0.3, Y_BR + 4.0 - k * 0.25, -4.4 + k * 0.5), (0.08, 0.12, 2.2), c, glow=True,
        collide=False, rot=(35, 0, 0))
    box("Signs", "Chevron", (TB[0] - 0.3, Y_BR + 4.0 - k * 0.25, 4.4 - k * 0.5), (0.08, 0.12, 2.2), c, glow=True,
        collide=False, rot=(-35, 0, 0))
box("Signs", "BladeFrame", (TB[0] - 0.8, 78.0, TB[3] - 1.6), (0.6, 46.0, 3.0), DEEP, collide=False)
box("Signs", "Blade", (TB[0] - 1.15, 79.0, TB[3] - 1.6), (0.1, 44.0, 2.2), PINK, glow=True, collide=False)
for k, ch in enumerate("PRISM"):
    sign("Signs", ch, (TB[0] - 1.25, 118.0 - 3.4 - k * 8.6, TB[3] - 1.6), -90, WHITE, size=7.0, energy=2.0)
omni("Lights", (TB[0] - 2.5, Y_BR + 4.0, 0), PINK, 1.2, 10)

# =======================================================================================
# VE: THE SKY DOOR VESTIBULE (y 120, x 36..42)
# =======================================================================================
slab("Interiors", "VestibuleFloor", 36.0, 42.0, -5.0, 5.0, Y_BR, DEEP)
interior_floor("VestibuleTile", 36.25, 42.0, -5.0, 5.0, PINK, PURPLE, kind="hex", y=Y_BR + 0.008, energy=0.45)
wall("Interiors", 36.0, -5.0, 42.0, -5.0, Y_BR, 4.0, WALL_CLUB, thick=0.3)
wall("Interiors", 36.0, 5.0, 42.0, 5.0, Y_BR, 4.0, WALL_CLUB, thick=0.3)
box("Interiors", "VestibuleCeil", (39.0, Y_BR + 4.0, 0), (6.0, 0.3, 10.0), WALL_CLUB, panel=0.4)
prop("Interiors", "reception_desk", (40.6, Y_BR, -3.4), rot=(0, FACE_E, 0), color=PINK, glow=GREEN, scale=0.8)
sign("Signs", "COAT CHECK", (41.0, Y_BR + 2.6, -4.82), 0, GREEN, size=0.55)
for k in range(5):  # the logo wall: stacked chevrons in the club colours
    box("Interiors", "LogoBar", (39.0, Y_BR + 1.2 + k * 0.35, 4.82), (3.2 - k * 0.5, 0.08, 0.04),
        [PURPLE, PINK, GREEN, PINK, PURPLE][k], glow=True, collide=False)
sign("Signs", "PRISM", (39.0, Y_BR + 3.2, 4.8), 180, WHITE, size=1.2)
for z in (-1.8, 1.8):
    prop("Interiors", "stanchion", (38.6, Y_BR, z), rot=(0, FACE_W if z < 0 else FACE_E, 0), color=PINK)
omni("Lights", (39.0, Y_BR + 3.2, 0), PINK, 1.0, 7)
box("Interiors", "VestibuleStrip", (39.0, Y_BR + 3.82, 0), (5.4, 0.04, 0.06), PINK, glow=True, collide=False)

# =======================================================================================
# HA + UP: THE HALL (main floor y 112) AND THE UPPER LEVEL (balconies y 120)
# =======================================================================================
HX0, HX1, HZ0, HZ1 = 42.0, 88.0, -20.0, 20.0
slab("Interiors", "MainSlab", TB[0], TB[1], TB[2], TB[3], Y_MAIN, DEEP, thick=0.5)
# Hall walls. West: the main entrance (crowd exit) below, the sky-door opening above.
wall("Interiors", HX0, HZ0, HX0, HZ1, Y_MAIN, 8.0, WALL_CLUB, openings=[(-3.0, 3.0)], style="interior",
     faces=PX, accent=PINK, lit=0.2)
wall("Interiors", HX0, HZ0, HX0, HZ1, Y_BR, Y_ROOF - Y_BR, WALL_CLUB, openings=[(-2.0, 2.0)], lintel=3.4,
     panel=0.25)
# North wall (the back of house behind it): a door to the corridor at the west end, spawn doors.
wall("Interiors", HX0, HZ0, HX1, HZ0, Y_MAIN, 8.0, WALL_CLUB, openings=[(44.5, 47.5), (55.2, 56.8), (77.2, 78.8)],
     style="interior", faces=PZ, accent=GREEN, lit=0.15)
wall("Interiors", HX0, HZ0, HX1, HZ0, Y_BR, Y_ROOF - Y_BR, WALL_CLUB, openings=[(61.2, 62.8), (73.2, 74.8)],
     panel=0.25)
# South wall (VIP above, restrooms below).
wall("Interiors", HX0, HZ1, HX1, HZ1, Y_MAIN, 8.0, WALL_CLUB, openings=[(46.0, 48.0)], style="interior", faces=NZ,
     accent=PINK, lit=0.15)
# East wall: behind the stage and the LED wall.
wall("Interiors", HX1, HZ0, HX1, HZ1, Y_MAIN, Y_ROOF - Y_MAIN, WALL_CLUB, panel=0.25)
# Upper-level slabs: west, north and south balconies, the catwalk.
slab("Interiors", "WestBalcony", HX0, 50.0, HZ0, HZ1, Y_BR, DEEP, panel=0.3)
slab("Interiors", "NorthBalcony", 50.0, HX1, HZ0, -14.0, Y_BR, DEEP, panel=0.3)
slab("Interiors", "SouthBalcony", 50.0, HX1, 14.0, HZ1, Y_BR, DEEP, panel=0.3)
slab("Interiors", "Catwalk", 64.0, 67.0, -14.0, 14.0, Y_BR, STEEL, thick=0.3, panel=0.2, surface="metal")
slab("Interiors", "StairLanding", 86.0, HX1, 10.5, 14.0, Y_BR, DEEP, thick=0.4, surface="metal")
interior_floor("WestBalconyFloor", HX0 + 0.2, 50.0, HZ0 + 0.2, HZ1 - 0.2, PURPLE, PINK, kind="plank", y=Y_BR + 0.006,
               energy=0.3, surface="wood")
interior_floor("NorthBalconyFloor", 50.0, HX1 - 0.2, HZ0 + 0.2, -14.0, PURPLE, PINK, kind="plank", y=Y_BR + 0.008,
               energy=0.3, surface="wood")
interior_floor("SouthBalconyFloor", 50.0, HX1 - 0.2, 14.0, HZ1 - 0.2, PURPLE, PINK, kind="plank", y=Y_BR + 0.008,
               energy=0.3, surface="wood")
interior_floor("CatwalkFloor", 64.0, 67.0, -14.0, 14.0, GREEN, PURPLE, kind="tile", y=Y_BR + 0.006, energy=0.35,
               surface="metal", cell=0.5)
# Balustrades along the balcony edges (gaps where the catwalk and the grand stair join).
balustrade("Interiors", 50.0, -14.0, 50.0, 14.0, Y_BR, PURPLE, glow=PINK)
for a, b in ((50.0, 64.0), (67.0, HX1)):
    balustrade("Interiors", a, -14.0, b, -14.0, Y_BR, PURPLE, glow=PINK)
for a, b in ((50.0, 64.0), (67.0, 86.0)):
    balustrade("Interiors", a, 14.0, b, 14.0, Y_BR, PURPLE, glow=PINK)
balustrade("Interiors", 64.0, -14.0, 64.0, 14.0, Y_BR, STEEL, glow=GREEN, pane=False)
balustrade("Interiors", 67.0, -14.0, 67.0, 14.0, Y_BR, STEEL, glow=GREEN, pane=False)
balustrade("Interiors", 86.0, 10.5, HX1, 10.5, Y_BR, PURPLE, glow=PINK)
# Balcony fascia: glowing strips on the slab edges, seen from the floor.
for x0, z0, x1, z1 in ((50.0, -14.0, 50.0, 14.0), (50.0, -14.0, HX1, -14.0), (50.0, 14.0, HX1, 14.0)):
    along_x = abs(x1 - x0) > 1
    box("Interiors", "Fascia", ((x0 + x1) / 2, Y_BR - 0.42, (z0 + z1) / 2),
        (x1 - x0, 0.06, 0.06) if along_x else (0.06, 0.06, z1 - z0), PINK, glow=True, collide=False)
for x in (64.0, 67.0):
    box("Interiors", "CatwalkEdge", (x, Y_BR - 0.3, 0), (0.06, 0.05, 28.0), GREEN, glow=True, collide=False)
# Columns under the balconies (they carry the upper level).
for z in (-14.0, -4.0, 4.0, 14.0):
    box("Interiors", "Column", (50.0, Y_MAIN, z), (0.6, 7.5, 0.6), WALL_CLUB, panel=0.4)
for x in (58.0, 72.0, 80.0):
    for z in (-14.0, 14.0):
        box("Interiors", "Column", (x, Y_MAIN, z), (0.6, 7.5, 0.6), WALL_CLUB, panel=0.4)
for x, z in ((50.0, -14.0), (50.0, 14.0), (72.0, -14.0), (72.0, 14.0)):
    tube("Interiors", (x + (0.32 if x < 60 else 0), Y_MAIN + 0.4, z + (0.32 if z < 0 else -0.32)), (0.04, 6.6, 0.04),
         PINK)
# Ceiling: the roof slab's underside with a lighting grid and the truss rig.
box("Interiors", "HallCeiling", ((HX0 + HX1) / 2, Y_ROOF - 0.4, 0), (HX1 - HX0, 0.05, HZ1 - HZ0), DEEP, panel=0.6,
    collide=False)
for z in (-8.0, 0.0, 8.0):
    for k in range(7):
        prop("Show", "truss_segment", (55.5 + k * 3.0, Y_ROOF - 2.4, z), color=STEEL, collide=False)
for x in (55.5, 65.5, 76.5):
    box("Show", "CrossBeam", (x, Y_ROOF - 2.0, 0.0), (0.4, 0.4, 16.0), STEEL, collide=False)
for x in (53.0, 75.0):
    for z in (-8.0, 8.0):
        box("Show", "TrussDrop", (x, Y_ROOF - 2.4, z), (0.05, 2.0, 0.05), STEEL, collide=False)

# --- The dance floor and the DJ stage ----------------------------------------------------
DFX0, DFX1, DFZ0, DFZ1 = 54.0, 78.0, -10.0, 10.0
DCX, DCZ = (DFX0 + DFX1) / 2, (DFZ0 + DFZ1) / 2
interior_floor("HallFloor", HX0 + 0.25, HX1 - 0.25, HZ0 + 0.25, HZ1 - 0.25, PURPLE, PINK, kind="major",
               y=Y_MAIN + 0.006, energy=0.35, cell=4.0, surface="tile")
box("Interiors", "DanceDeck", (DCX, Y_MAIN, DCZ), (DFX1 - DFX0 + 0.4, 0.1, DFZ1 - DFZ0 + 0.4), DEEP, surface="metal")
for dx, dz, sx, sz in [(0, -(DFZ1 - DFZ0) / 2 - 0.15, DFX1 - DFX0 + 0.4, 0.08), (0, (DFZ1 - DFZ0) / 2 + 0.15, DFX1 - DFX0 + 0.4, 0.08),
                       (-(DFX1 - DFX0) / 2 - 0.15, 0, 0.08, DFZ1 - DFZ0 + 0.4), ((DFX1 - DFX0) / 2 + 0.15, 0, 0.08, DFZ1 - DFZ0 + 0.4)]:
    box("Interiors", "DanceEdge", (DCX + dx, Y_MAIN + 0.1, DCZ + dz), (sx, 0.04, sz), PINK, glow=True, collide=False)
dance_mat = S.sub_res("ShaderMaterial", {"shader": f'ExtResource("{DANCE_SHADER}")',
                                         "shader_parameter/color_a": f"Color({fmt(PURPLE)}, 1)",
                                         "shader_parameter/color_b": f"Color({fmt(PINK)}, 1)",
                                         "shader_parameter/color_c": f"Color({fmt(GREEN)}, 1)",
                                         "shader_parameter/tile_size": 1.2, "shader_parameter/energy": 1.0})
dance_mesh = S.sub_res("PlaneMesh", {"material": f'SubResource("{dance_mat}")',
                                     "size": f"Vector2({DFX1 - DFX0:g}, {DFZ1 - DFZ0:g})"})
S.node("DanceFloor", "MeshInstance3D", parent="Interiors", props={
    "transform": xf((DCX, Y_MAIN + 0.105, DCZ)), "mesh": f'SubResource("{dance_mesh}")', "cast_shadow": 0},
    groups=["floor_surface"])
S.nodes[-1] += '\nmetadata/surface = "metal"'
for x, z in ((DFX0 - 1.2, DFZ0 - 1.2), (DFX0 - 1.2, DFZ1 + 1.2), (DFX1 + 1.2, DFZ0 - 1.2), (DFX1 + 1.2, DFZ1 + 1.2)):
    prop("Interiors", "gogo_podium", (x, Y_MAIN, z), color=PURPLE, glow=PINK)
# DJ stage against the east wall, the LED wall behind it, speaker stacks and flown arrays.
STX0 = 80.5
box("Interiors", "Stage", ((STX0 + HX1) / 2, Y_MAIN, 0), (HX1 - STX0, 1.2, 18.0), WALL_CLUB, panel=0.3, surface="metal")
box("Interiors", "StageLip", (STX0 - 0.02, Y_MAIN + 1.12, 0), (0.06, 0.06, 18.0), GREEN, glow=True, collide=False)
prop("Interiors", "dj_booth", (83.6, Y_MAIN + 1.2, 0), rot=(0, FACE_W, 0), color=PINK, glow=GREEN, scale=1.3)
for z in (-7.4, 7.4):
    prop("Interiors", "speaker_stack", (81.6, Y_MAIN + 1.2, z), rot=(0, FACE_W, 0), color=PURPLE, glow=GREEN,
         scale=1.4, node_name="Stack", dynamic=True)
    for k in range(4):
        box("Show", "FlownArray", (80.8, Y_ROOF - 3.6 - k * 0.62, z * 1.1), (1.0, 0.55, 1.4), WALL_CLUB, collide=False,
            rot=(0, 0, -4 * k))
    box("Show", "ArrayRig", (80.8, Y_ROOF - 3.0, z * 1.1), (0.08, 3.0, 0.08), STEEL, collide=False)
for z in (-12.0, 12.0):
    prop("Interiors", "speaker_stack", (86.8, Y_MAIN, z), rot=(0, FACE_W, 0), color=PURPLE, glow=GREEN, scale=1.3,
         node_name="Stack", dynamic=True)
sign("Signs", "DJ  ????", (83.0, Y_MAIN + 2.65, -1.4), -90, GREEN, size=0.5)
# The LED wall frame (the screen itself is built by ClubBeat).
for z in (-11.2, 11.2):
    box("Interiors", "LedFrame", (87.6, Y_MAIN + 1.2, z), (0.3, 12.4, 0.3), STEEL, collide=False)
box("Interiors", "LedFrameTop", (87.6, Y_MAIN + 13.4, 0), (0.3, 0.3, 22.7), STEEL, collide=False)

# --- The main bar (north, under the north balcony) -----------------------------------------
for i in range(7):
    prop("Interiors", "bar_counter", (57.0 + i * 3.1, Y_MAIN, -16.3), rot=(0, FACE_S, 0), color=PINK)
for i in range(10):  # the back bar: a real bottle shelf every third bay, cheap lit shelving between
    if i in (2, 7):
        prop("Interiors", "bottle_shelf", (55.0 + i * 2.05, Y_MAIN, -19.55), rot=(0, FACE_S, 0), color=PURPLE,
             glow=[GREEN, PINK][i % 2])
    else:
        backbar((55.0 + i * 2.05, Y_MAIN, -19.55), "z+", [GREEN, PINK][i % 2])
BAR_STOOLS = [(56.0 + i * 1.5, -14.9) for i in range(15)]
for x, z in BAR_STOOLS:
    prop("Interiors", "bar_stool", (x, Y_MAIN, z), rot=(0, R.uniform(0, 90), 0), color=GREEN)
box("Interiors", "BarSoffit", (66.0, Y_BR - 1.6, -17.3), (23.0, 0.3, 5.2), WALL_CLUB, panel=0.3, collide=False)
for k in range(8):
    box("Interiors", "BarHalo", (57.0 + k * 2.9, Y_BR - 1.62, -16.2), (2.2, 0.04, 0.06), PINK, glow=True,
        collide=False)
sign("Signs", "PRISM BAR", (66.0, Y_BR - 2.4, -19.7), 0, PINK, size=1.6)
omni("Lights", (60.0, Y_MAIN + 3.2, -16.8), WARM, 1.1, 7)
omni("Lights", (72.0, Y_MAIN + 3.2, -16.8), WARM, 1.1, 7)

# --- The light bar (south, under the south balcony) -----------------------------------------
for i in range(5):
    prop("Interiors", "bar_counter", (60.0 + i * 3.1, Y_MAIN, 16.6), rot=(0, FACE_N, 0), color=GREEN)
for i in range(7):
    if i == 3:
        prop("Interiors", "bottle_shelf", (58.0 + i * 2.05, Y_MAIN, 19.55), rot=(0, FACE_N, 0), color=PURPLE,
             glow=GREEN)
    else:
        backbar((58.0 + i * 2.05, Y_MAIN, 19.55), "z-", GREEN)
for k in range(9):  # a back wall of light tubes behind the shelves
    tube("Interiors", (57.2 + k * 1.8, Y_MAIN + 2.4, 19.7), (0.08, 3.2, 0.06), [PURPLE, PINK, GREEN][k % 3])
sign("Signs", "SPECTRUM", (66.0, Y_BR - 2.3, 19.7), 180, GREEN, size=1.3)
omni("Lights", (66.0, Y_MAIN + 3.2, 16.8), GREEN, 1.0, 7)
for x in (56.0, 76.0):
    prop("Interiors", "cocktail_table", (x, Y_MAIN, 12.5), color=PINK, glow=GREEN)
    prop("Interiors", "cocktail_table", (x, Y_MAIN, -12.0), color=PINK, glow=GREEN)

# --- The west lounge (under the west balcony): booths, the main entrance ----------------------
for z in (-15.0, -8.5, 8.5, 15.0):
    prop("Interiors", "vip_booth", (44.2, Y_MAIN, z), rot=(0, FACE_E, 0), color=PURPLE, glow=PINK)
for z in (-11.8, 11.8):
    prop("Interiors", "planter", (43.0, Y_MAIN, z), color=PURPLE, glow=GREEN)
box("Interiors", "EntranceGlow", (42.25, Y_MAIN + 3.05, 0), (0.06, 0.06, 6.2), PINK, glow=True, collide=False)
sign("Signs", "EXIT", (42.3, Y_MAIN + 3.4, 0), 90, GREEN, size=0.6)
box("Interiors", "EntranceDark", (41.6, Y_MAIN, 0), (0.3, 3.0, 6.0), (0.03, 0.02, 0.05), collide=False)
collider("EntranceStop", "Interiors", (41.6, Y_MAIN + 1.5, 0), (0.4, 3.0, 6.0))
for z in (-10.0, 10.0):
    omni("Lights", (45.5, Y_MAIN + 3.0, z), PINK, 0.9, 8)

# --- Hall show lights: pools over the dance floor (pulsed by ClubBeat), balcony downlights ----
POOL_LIGHTS = []
for k, (x, z) in enumerate(((60.0, -4.0), (60.0, 4.0), (72.0, -4.0), (72.0, 4.0))):
    POOL_LIGHTS.append((x, z, [PURPLE, PINK, GREEN, PINK][k]))
for x in (57.0, 77.0):
    for z in (-17.0, 17.0):
        omni("Lights", (x, Y_BR + 3.0, z), PURPLE if x < 70 else PINK, 0.8, 8)
for z in (-9.0, 9.0):
    omni("Lights", (46.0, Y_BR + 3.0, z), PINK, 0.8, 8)
omni("Lights", (84.0, Y_MAIN + 4.0, 0.0), GREEN, 1.2, 9)  # the stage

# --- Grand stair: the south balcony's east end down into the hall --------------------------
stair_flight("Interiors", 72.0, 86.0, 10.5, 13.5, Y_MAIN, Y_BR, DEEP, along="x", rail=PINK)

# --- Upper level dressing: rail tables, the upper bar, lounge sofas ------------------------
for x in range(52, 88, 5):
    for z in (-15.2, 15.2):
        if x in (62, 67) or (z > 0 and x > 82):
            continue
        prop("Interiors", "cocktail_table", (x + 1.2, Y_BR, z), color=PURPLE, glow=PINK)
for z in (-12.0, -5.0, 5.0, 12.0):
    prop("Interiors", "cocktail_table", (48.6, Y_BR, z), color=PURPLE, glow=PINK)
for i in range(3):  # the upper bar in the north-west corner
    prop("Interiors", "bar_counter", (44.0, Y_BR, -14.0 + i * 3.1), rot=(0, FACE_E, 0), color=GREEN)
for i in range(4):
    if i == 1:
        prop("Interiors", "bottle_shelf", (42.45, Y_BR, -18.0 + i * 2.05 + 1.0), rot=(0, FACE_E, 0), color=PURPLE,
             glow=PINK)
    else:
        backbar((42.45, Y_BR, -18.0 + i * 2.05 + 1.0), "x+", PINK)
sign("Signs", "UPSTAIRS", (42.3, Y_BR + 3.0, -11.0), 90, PINK, size=0.9)
for z in (17.6, -18.6):
    prop("Interiors", "sofa", (46.0, Y_BR, z), rot=(0, 180 if z > 0 else 0, 0), color=PINK)
    prop("Interiors", "coffee_table", (46.0, Y_BR, z - 1.3 if z > 0 else z + 1.3), color=GREEN)

# --- VIP lounges (south, y 120): glass fronts on the balcony, the city behind ---------------
VX0, VX1, VZ0, VZ1 = 50.0, 88.0, 20.0, 30.0
VIPS = [(50.0, 62.0, "AMETHYST", PURPLE), (62.0, 76.0, "SILVA", ELITE), (76.0, 88.0, "EMERALD", GREEN)]
slab("Interiors", "VipFloor", VX0, VX1, VZ0, VZ1, Y_BR, DEEP)
box("Interiors", "VipCeiling", ((VX0 + VX1) / 2, Y_BR + 4.6, (VZ0 + VZ1) / 2), (VX1 - VX0, 0.3, VZ1 - VZ0), WALL_CLUB,
    panel=0.4)
box("Interiors", "VipAbove", ((VX0 + VX1) / 2, Y_BR + 4.9, VZ0 - 0.25), (VX1 - VX0, Y_ROOF - Y_BR - 4.9, 0.5),
    WALL_CLUB, panel=0.4)
for x0, x1, name, col in VIPS:
    interior_floor(f"Vip{name.capitalize()}Floor", x0 + 0.1, x1 - 0.1, VZ0 + 0.1, VZ1 - 0.3, col, PINK, kind="lobby",
                   y=Y_BR + 0.006, energy=0.3, cell=2.0)
    # Glass front with a glass door, glass partitions, the city windows at the back.
    dmid = (x0 + x1) / 2
    for a, b in ((x0, dmid - 1.0), (dmid + 1.0, x1)):
        glass("Interiors", "VipFront", ((a + b) / 2, Y_BR + 2.3, VZ0), (b - a, 4.6, 0.05))
        box("Interiors", "VipMullion", (a + 0.05, Y_BR, VZ0), (0.1, 4.6, 0.12), col, collide=False)
    box("Interiors", "VipDoorHead", (dmid, Y_BR + 2.8, VZ0), (2.2, 0.1, 0.14), col, glow=True, collide=False)
    glass("Interiors", "VipTransom", (dmid, Y_BR + 3.7, VZ0), (2.0, 1.8, 0.05))
    box("Interiors", "VipSill", ((x0 + x1) / 2, Y_BR, VZ0), (x1 - x0, 0.1, 0.16), col, glow=True, collide=False)
    if x0 > VX0:
        glass("Interiors", "VipPartition", (x0, Y_BR + 2.3, (VZ0 + VZ1) / 2), (0.05, 4.6, VZ1 - VZ0))
        box("Interiors", "VipPost", (x0, Y_BR, (VZ0 + VZ1) / 2), (0.12, 4.6, 0.12), col, collide=False)
    glass("Interiors", "VipWindow", ((x0 + x1) / 2, Y_BR + 2.3, VZ1 - 0.2), (x1 - x0, 4.6, 0.05))
    for k in range(int((x1 - x0) / 3) + 1):
        box("Interiors", "WinMullion", (x0 + k * (x1 - x0) / int((x1 - x0) / 3), Y_BR, VZ1 - 0.2), (0.08, 4.6, 0.1),
            STEEL, collide=False)
    sign("Signs", name, (dmid, Y_BR + 3.25, VZ0 - 0.06), 180, col, size=0.65)
    box("Interiors", "VipCove", ((x0 + x1) / 2, Y_BR + 4.42, VZ1 - 1.0), (x1 - x0 - 1.0, 0.05, 0.08), col, glow=True,
        collide=False)
    omni("Lights", ((x0 + x1) / 2, Y_BR + 3.4, (VZ0 + VZ1) / 2), col, 1.0, 9)
    # Booths facing the glass front, a low table, ice buckets.
    prop("Interiors", "vip_booth", ((x0 + x1) / 2, Y_BR, VZ1 - 2.6), rot=(0, 0, 0), color=col, glow=PINK)
    prop("Interiors", "sofa", (x0 + 1.2, Y_BR, (VZ0 + VZ1) / 2 + 0.6), rot=(0, FACE_E, 0), color=col)
    prop("Interiors", "coffee_table", (x0 + 2.6, Y_BR, (VZ0 + VZ1) / 2 + 0.6), rot=(0, 90, 0), color=PINK)
    prop("Interiors", "ice_bucket", (x1 - 1.0, Y_BR, VZ1 - 1.4), color=PALE, glow=CYAN)
    prop("Interiors", "potted_plant", (x1 - 0.8, Y_BR, VZ0 + 1.0), color=GREEN)
wall("Interiors", VX0, VZ0, VX0, VZ1, Y_BR, 4.6, WALL_CLUB, thick=0.3)
wall("Interiors", VX1, VZ0, VX1, VZ1, Y_BR, 4.6, WALL_CLUB, thick=0.3)
prop("Interiors", "monitor_wall", (69.0, Y_BR + 0.9, VZ1 - 0.35), rot=(0, 180, 0), color=ELITE, glow=ELITE)
sign("Signs", "RESERVED - G.S.", (69.0, Y_BR + 3.9, VZ0 + 0.2), 180, ELITE, size=0.45)

# =======================================================================================
# BH: BACK OF HOUSE (y 112, z -30..-20) and SW: THE SERVICE STAIRWELL (x 88.5..96)
# =======================================================================================
CZ0, CZ1 = -24.0, -20.0  # the corridor
CEIL = Y_MAIN + 3.4
slab("Interiors", "BackCeiling", HX0, 88.5, TB[2], HZ0, CEIL + 0.3, WALL_CLUB, thick=0.3, panel=0.4)
slab("Interiors", "BackUpper", HX0, 88.5, TB[2], HZ0, Y_BR, DEEP, thick=0.5)  # the floor above (unused)
interior_floor("CorridorFloor", HX0 + 0.2, 88.5, CZ0 + 0.2, CZ1 - 0.2, TEAL, PURPLE, kind="service", y=Y_MAIN + 0.006,
               energy=0.35, surface="tile")
wall("Interiors", 42.0, CZ0, 88.5, CZ0, Y_MAIN, 3.4, hexc("4a3a6a"), openings=[(49.0, 52.0), (61.0, 64.5), (71.2, 72.8),
                                                                          (81.2, 82.8)],
     lintel=2.6, style="interior", faces=PZ | NZ, accent=TEAL, lit=0.1)
wall("Interiors", 42.0, TB[2], 42.0, CZ1, Y_MAIN, 3.4, hexc("4a3a6a"))
for x in (60.0, 70.0, 80.0):
    wall("Interiors", x, TB[2], x, CZ0, Y_MAIN, 3.4, hexc("4a3a6a"), thick=0.3)
# Kitchen (x 42..60): steel counters, a range with a hood and fire, steam, hanging pans.
interior_floor("KitchenFloor", 42.2, 60.0, TB[2] + 0.2, CZ0, WHITE, TEAL, kind="tile", y=Y_MAIN + 0.006, energy=0.25)
for x in (46.0, 54.0):
    box("Interiors", "KitchenCounter", (x, Y_MAIN, -27.0), (5.0, 0.95, 1.2), WHITE, panel=0.3, surface="metal")
    box("Interiors", "CounterTop", (x, Y_MAIN + 0.95, -27.0), (5.1, 0.05, 1.3), TEAL, collide=False)
box("Interiors", "Range", (50.0, Y_MAIN, -29.3), (6.0, 0.95, 1.1), STEEL, panel=0.4, surface="metal")
box("Interiors", "Hood", (50.0, Y_MAIN + 2.3, -29.2), (6.2, 0.7, 1.3), STEEL, panel=0.4, collide=False)
fire("Lights", (48.4, Y_MAIN + 1.0, -29.3), 1.0, 5.0, 0.12)
fire("Lights", (51.8, Y_MAIN + 1.0, -29.3), 0.9, 5.0, 0.1)
for k in range(6):
    box("Interiors", "Pan", (45.0 + k * 0.9, Y_MAIN + 2.4, -27.0), (0.35, 0.05, 0.35), PALE, collide=False)
for x in (45.0, 55.0):
    box("Interiors", "KitchenStrip", (x, CEIL - 0.06, -27.0), (4.0, 0.05, 0.2), WHITE, glow=True, collide=False)
omni("Lights", (50.0, CEIL - 0.6, -27.0), WHITE, 1.0, 9)
# Stock room (x 60..70): keg racks, roll cages, crates.
interior_floor("StockFloor", 60.2, 70.0, TB[2] + 0.2, CZ0, AMBER, TEAL, kind="service", y=Y_MAIN + 0.006, energy=0.25)
for x in (62.0, 66.5):
    prop("Interiors", "keg_rack", (x, Y_MAIN, -29.2), color=AMBER)
prop("Interiors", "roll_cage", (68.8, Y_MAIN, -27.0), rot=(0, 20, 0), color=AMBER)
prop("Interiors", "crate_stack", (63.5, Y_MAIN, -26.2), rot=(0, 90, 0), color=hexc("8a6a4a"))
box("Interiors", "StockStrip", (65.0, CEIL - 0.06, -27.0), (0.2, 0.05, 4.0), AMBER, glow=True, collide=False)
omni("Lights", (65.0, CEIL - 0.6, -27.0), AMBER, 0.9, 7)
# Security office (x 70..80): the monitor wall shows the roof.
interior_floor("SecurityFloor", 70.2, 80.0, TB[2] + 0.2, CZ0, BLUE, TEAL, kind="office", y=Y_MAIN + 0.006, energy=0.25)
prop("Interiors", "monitor_wall", (75.0, Y_MAIN + 0.8, -29.6), color=BLUE, glow=CYAN)
prop("Interiors", "office_desk", (75.0, Y_MAIN, -27.8), rot=(0, 180, 0), color=BLUE)
prop("Interiors", "office_chair", (75.0, Y_MAIN, -26.6), color=BLUE)
prop("Interiors", "server_rack_lite", (71.0, Y_MAIN, -29.0), color=BLUE, glow=CYAN)
omni("Lights", (75.0, CEIL - 0.6, -27.5), CYAN, 0.9, 7)
# Lockers (x 80..88).
interior_floor("LockerFloor", 80.2, 88.5, TB[2] + 0.2, CZ0, PURPLE, TEAL, kind="tile", y=Y_MAIN + 0.006, energy=0.25)
for k in range(9):
    box("Interiors", "Locker", (80.8 + k * 0.75, Y_MAIN, -29.5), (0.7, 2.0, 0.6), PURPLE, panel=0.5)
box("Interiors", "LockerBench", (84.0, Y_MAIN, -27.4), (5.0, 0.45, 0.4), STEEL, surface="wood")
omni("Lights", (84.0, CEIL - 0.6, -27.0), PURPLE, 0.8, 7)
# The corridor itself: strip lights (some dying), pipes, signage, clutter.
for k, x in enumerate((47.0, 57.0, 67.0, 77.0, 86.0)):
    f = flicker("Lights", f"CorridorTube{k}", "dying" if k == 2 else "buzz")
    box(f"Lights/{f}", "CeilTube", (x, CEIL - 0.06, -22.0), (2.2, 0.05, 0.12), TEAL, glow=True, collide=False,
        dynamic=True)
    omni(f"Lights/{f}", (x, CEIL - 0.5, -22.0), TEAL, 0.9, 7)
box("Interiors", "CorridorPipe", (65.0, CEIL - 0.35, -20.55), (46.0, 0.14, 0.14), STEEL, collide=False)
box("Interiors", "CorridorPipe", (65.0, CEIL - 0.6, -20.6), (46.0, 0.09, 0.09), TEAL, collide=False)
prop("Interiors", "roll_cage", (57.5, Y_MAIN, -20.9), rot=(0, 5, 0), color=AMBER)
prop("Interiors", "cardboard_boxes", (68.0, Y_MAIN, -20.95), rot=(0, 0, 0), color=hexc("8a6a4a"))
prop("Interiors", "trash_bags", (44.0, Y_MAIN, -23.2), color=hexc("6a4a8a"))
sign("Signs", "STAFF ONLY", (46.0, Y_MAIN + 2.6, -20.25), 180, ALARM, size=0.5)
sign("Signs", "ROOF  ->", (86.5, Y_MAIN + 2.6, -23.75), 0, GREEN, size=0.5)
sign("Signs", "KITCHEN", (50.5, Y_MAIN + 2.85, -23.75), 0, WHITE, size=0.4)
sign("Signs", "SECURITY", (72.0, Y_MAIN + 2.85, -23.75), 0, CYAN, size=0.4)
# The service stairwell: two flights to the roof, a landing at the upper level.
SWX0, SWX1, SWZ0, SWZ1 = 88.5, 96.0, -24.0, -6.0
SWM = (SWX0 + SWX1) / 2
for x0, z0, x1, z1 in ((SWX0, SWZ0, SWX1, SWZ0), (SWX0, SWZ1, SWX1, SWZ1), (SWX1, SWZ0, SWX1, SWZ1)):
    wall("Interiors", x0, z0, x1, z1, Y_MAIN, Y_ROOF - Y_MAIN + 3.4, hexc("4a3a6a"), thick=0.3, panel=0.4)
wall("Interiors", SWX0, CZ1, SWX0, SWZ1, Y_MAIN, Y_ROOF - Y_MAIN + 3.4, hexc("4a3a6a"), thick=0.3, panel=0.4)
wall("Interiors", SWX0, SWZ0, SWX0, CZ1, Y_ROOF, 3.4, hexc("4a3a6a"), thick=0.3, panel=0.4, openings=[(-23.4, -21.0)],
     lintel=2.6)
interior_floor("StairFloor", SWX0, SWX1, SWZ0 + 0.15, CZ1, TEAL, GREEN, kind="service", y=Y_MAIN + 0.006, energy=0.3,
               surface="metal")
stair_flight("Interiors", SWX0 + 0.1, SWM, CZ1, SWZ1 - 2.5, Y_MAIN, Y_BR, STEEL, along="z", rail=GREEN)
slab("Interiors", "MidLanding", SWX0, SWX1, SWZ1 - 2.5, SWZ1, Y_BR, STEEL, thick=0.3, surface="metal")
stair_flight("Interiors", SWM, SWX1 - 0.1, SWZ1 - 2.5, CZ1, Y_BR, Y_ROOF, STEEL, along="z", rail=GREEN)
slab("Interiors", "TopLanding", SWX0, SWX1, SWZ0, CZ1, Y_ROOF, STEEL, thick=0.3, surface="metal")
collider("FlightSplit", "Interiors", (SWM, Y_BR, (CZ1 + SWZ1 - 2.5) / 2), (0.1, 16.0, abs(CZ1 - SWZ1 + 2.5)))
box("Interiors", "BulkheadRoof", (SWM, Y_ROOF + 3.4, (SWZ0 + SWZ1) / 2), (SWX1 - SWX0, 0.3, SWZ1 - SWZ0), STEEL,
    panel=0.4)
for k, (y, z) in enumerate(((Y_MAIN + 3.0, -21.0), (Y_BR + 3.0, -7.5), (Y_ROOF + 2.6, -22.0))):
    f = flicker("Lights", f"StairTube{k}", "buzz")
    box(f"Lights/{f}", "StairTubeBox", (SWM, y, z), (2.0, 0.05, 0.12), GREEN, glow=True, collide=False, dynamic=True)
    omni(f"Lights/{f}", (SWM, y - 0.4, z), GREEN, 0.9, 8)
sign("Signs", "R", (SWX1 - 0.2, Y_BR + 2.0, -7.2), -90, GREEN, size=1.2)
sign("Signs", "ROOF", (SWX0 + 0.2, Y_ROOF + 2.8, -22.2), 90, GREEN, size=0.6)
sliding_door("RoofDoor", SWX0, Y_ROOF, -22.2, width=2.4, axis_z=True, color=GREEN)
sliding_door("BackDoor", 46.0, Y_MAIN, HZ0, width=3.0, axis_z=False, color=GREEN)

# =======================================================================================
# RF: THE ROOF (y 128): pool lounge west, helipad and the launch ramp east
# =======================================================================================
for x0, x1, z0, z1 in ((TB[0], SWX0, TB[2], TB[3]), (SWX0, TB[1], SWZ1, TB[3]), (SWX0, TB[1], TB[2], SWZ0)):
    slab("Interiors", "RoofSlab", x0, x1, z0, z1, Y_ROOF, DEEP, thick=0.4, surface="concrete")
floor_plane("RoofDeck", TB[0], TB[1], TB[2], TB[3], PURPLE, PINK, y=Y_ROOF + 0.004, paving=1,
            params={"puddle_amount": 0.25}, surface="concrete")
interior_floor("PoolDeck", 40.0, 70.0, 0.0, 28.0, PINK, PURPLE, kind="plank", y=Y_ROOF + 0.01, energy=0.3,
               surface="wood")
# Parapet: a glass balustrade all round, open at the launch lip (x 96, z -2..2).
for x0, z0, x1, z1 in ((TB[0], TB[2], TB[1], TB[2]), (TB[0], TB[3], TB[1], TB[3]), (TB[0], TB[2], TB[0], TB[3]),
                       (TB[1], TB[2], TB[1], -2.2), (TB[1], 2.2, TB[1], TB[3])):
    balustrade("Interiors", x0, z0, x1, z1, Y_ROOF, PURPLE, h=1.15, posts=3.0, glow=PINK)
    along_x = abs(x1 - x0) > 1
    box("Interiors", "Coping", ((x0 + x1) / 2, Y_ROOF, (z0 + z1) / 2),
        (abs(x1 - x0), 0.25, 0.4) if along_x else (0.4, 0.25, abs(z1 - z0)), WALL_CLUB, collide=False)
# The pool: a raised infinity pool facing the Plaza, loungers, parasols, fire tables.
PX0_, PX1_, PZ0_, PZ1_ = 44.0, 64.0, 10.0, 26.0
for x0, z0, x1, z1 in ((PX0_, PZ0_, PX1_, PZ0_), (PX0_, PZ1_, PX1_, PZ1_), (PX0_, PZ0_, PX0_, PZ1_),
                       (PX1_, PZ0_, PX1_, PZ1_)):
    along_x = abs(x1 - x0) > 1
    box("Dressing", "PoolWall", ((x0 + x1) / 2, Y_ROOF, (z0 + z1) / 2),
        (abs(x1 - x0) + 0.5, 0.6, 0.5) if along_x else (0.5, 0.6, abs(z1 - z0) + 0.5), PALE, panel=0.2,
        surface="concrete")
water_mat = S.sub_res("StandardMaterial3D", {"albedo_color": "Color(0.02, 0.08, 0.14, 1)", "roughness": 0.02,
                                             "metallic_specular": 1.0, "emission_enabled": "true",
                                             "emission": "Color(0.05, 0.4, 0.6, 1)", "emission_energy_multiplier": 0.6})
water_mesh = S.sub_res("PlaneMesh", {"material": f'SubResource("{water_mat}")',
                                     "size": f"Vector2({PX1_ - PX0_ - 0.5:g}, {PZ1_ - PZ0_ - 0.5:g})"})
S.node("PoolWater", "MeshInstance3D", parent="Dressing", props={
    "transform": xf(((PX0_ + PX1_) / 2, Y_ROOF + 0.45, (PZ0_ + PZ1_) / 2)), "mesh": f'SubResource("{water_mesh}")',
    "cast_shadow": 0})
for x0, z0, x1, z1 in ((PX0_, PZ0_, PX1_, PZ0_), (PX0_, PZ1_, PX1_, PZ1_)):
    tube("Dressing", ((x0 + x1) / 2, Y_ROOF + 0.4, z0 + (0.27 if z0 < 20 else -0.27)), (PX1_ - PX0_, 0.04, 0.04), POOL)
for x in (48.0, 54.0, 60.0):
    omni("Lights", (x, Y_ROOF + 0.9, (PZ0_ + PZ1_) / 2), POOL, 0.9, 8)
for k in range(6):
    x = 45.5 + k * 3.2
    prop("Dressing", "pool_lounger", (x, Y_ROOF, 7.6), rot=(0, 180, 0), color=PALE)
for x in (47.0, 53.4, 59.8):
    prop("Dressing", "parasol", (x + 1.6, Y_ROOF, 5.6), color=PINK)
for x, z in ((40.5, 14.0), (40.5, 22.0)):
    prop("Dressing", "fire_table", (x, Y_ROOF, z), rot=(0, 90, 0), color=PALE, glow=AMBER)
    fire("Lights", (x, Y_ROOF + 0.5, z), 1.4, 6.0, 0.3)
for z in (12.0, 18.0, 24.0):
    prop("Dressing", "sofa", (38.3, Y_ROOF, z), rot=(0, FACE_E, 0), color=PURPLE)
# The cabana bar (north-west of the pool) with festoon lights to the pool.
box("Dressing", "CabanaRoof", (46.0, Y_ROOF + 3.0, -4.0), (9.0, 0.25, 6.0), PURPLE, panel=0.3, collide=False)
for x in (41.8, 50.2):
    for z in (-6.8, -1.2):
        box("Dressing", "CabanaPost", (x, Y_ROOF, z), (0.2, 3.0, 0.2), PURPLE)
for i in range(2):
    prop("Dressing", "bar_counter", (44.4 + i * 3.1, Y_ROOF, -2.4), rot=(0, FACE_S, 0), color=PINK)
backbar((46.0, Y_ROOF, -6.6), "z+", GREEN)
sign("Signs", "SKY BAR", (46.0, Y_ROOF + 3.3, -0.98), 0, PINK, size=1.0)
omni("Lights", (46.0, Y_ROOF + 2.4, -3.0), WARM, 1.1, 8)
for (a, b) in (((41.8, Y_ROOF + 3.0, -1.2), (44.0, Y_ROOF + 3.2, 9.0)), ((50.2, Y_ROOF + 3.0, -1.2), (64.0, Y_ROOF + 3.0, 9.0)),
               ((38.0, Y_ROOF + 3.0, 6.0), (66.0, Y_ROOF + 3.0, 6.5)), ((38.0, Y_ROOF + 3.2, 28.0), (66.0, Y_ROOF + 3.0, 28.0))):
    bulb_line("Dressing", a, b, sag=0.6, color=WARM)
for x, z in ((38.0, 6.0), (66.0, 6.5), (38.0, 28.0), (66.0, 28.0), (44.0, 9.0), (64.0, 9.0)):
    box("Dressing", "LightPole", (x, Y_ROOF, z), (0.1, 3.2, 0.1), STEEL, collide=False)
omni("Lights", (52.0, Y_ROOF + 2.8, 6.0), WARM, 0.9, 10)
omni("Lights", (52.0, Y_ROOF + 2.6, 27.0), WARM, 0.8, 9)
# Roof plant: fans, AC, a water tank, satellite dish, beacon masts at the corners.
for x, z in ((40.0, -26.0), (56.0, -26.5), (70.0, -26.0)):
    prop("Dressing", "rooftop_fan", (x, Y_ROOF, z), color=STEEL, glow=ALARM)
for x, z in ((62.0, -22.0), (62.0, -18.5)):
    prop("Dressing", "ac_unit", (x, Y_ROOF + 0.5, z), rot=(0, 0, 0), color=STEEL)
prop("Dressing", "water_tank", (48.0, Y_ROOF, -22.0), color=STEEL)
prop("Dressing", "satellite_dish", (78.0, Y_ROOF, -26.0), rot=(0, 160, 0), color=STEEL)
BLK = S.node("Beacons", "Node3D", parent="Dressing", props={"script": f'ExtResource("{BLINK}")'}, groups=["dynamic"])
for x, z in ((37.0, -29.0), (95.0, -29.0), (37.0, 29.0), (95.0, 29.0)):
    prop("Dressing", "beacon_mast", (x, Y_ROOF, z), color=STEEL, glow=hexc("401014"))
    box(f"Dressing/{BLK}", "MastBeacon", (x, Y_ROOF + 3.27, z), (0.22, 0.2, 0.22), ALARM, glow=True, collide=False,
        dynamic=True)
for x in (-6.0, 6.0, 18.0):  # beacons on the bridge ridge too
    box(f"Dressing/{BLK}", "RidgeBeacon", (x, Y_BR + RIB_TOP + 0.05, 0), (0.18, 0.12, 0.18), ALARM, glow=True,
        collide=False, dynamic=True)
# The helipad: a raised octagonal deck, the H, a ring of edge lights, the windsock.
HPX, HPZ, HPR, HP_H = 76.0, 2.0, 8.0, 0.4
collider("HelipadCol", "Interiors", (HPX, Y_ROOF + HP_H / 2, HPZ), (2 * HPR, HP_H, 2 * HPR), surface="metal")
box("Dressing", "HelipadDeck", (HPX, Y_ROOF, HPZ), (2 * HPR, HP_H, 2 * HPR), STEEL, panel=0.0, collide=False)
for k in range(16):
    a = math.radians(k * 22.5)
    box("Dressing", "PadLight", (HPX + (HPR - 0.6) * math.cos(a), Y_ROOF + HP_H, HPZ + (HPR - 0.6) * math.sin(a)),
        (0.25, 0.08, 0.25), GREEN if k % 2 else WHITE, glow=True, collide=False)
for k in range(24):
    a = math.radians(k * 15)
    box("Dressing", "PadRing", (HPX + 5.0 * math.cos(a), Y_ROOF + HP_H + 0.005, HPZ + 5.0 * math.sin(a)),
        (1.25, 0.02, 0.2), ELITE, rot=(0, -k * 15 + 90, 0), glow=True, collide=False)
for dz in (-1.4, 1.4):
    box("Dressing", "PadH", (HPX, Y_ROOF + HP_H + 0.005, HPZ + dz), (3.6, 0.02, 0.35), WHITE, glow=True, collide=False)
box("Dressing", "PadH", (HPX, Y_ROOF + HP_H + 0.005, HPZ), (0.35, 0.02, 2.8), WHITE, glow=True, collide=False)
floor_plane("HelipadFloor", HPX - HPR, HPX + HPR, HPZ - HPR, HPZ + HPR, STEEL, ELITE, y=Y_ROOF + HP_H + 0.003,
            energy=0.25, variant="panels", cell=2.0, surface="metal")
prop("Dressing", "windsock", (90.0, Y_ROOF, 12.0), color=STEEL, glow=ALARM)
# Roof lamps: a key light for each part of the roof (rendering rules: a source for every light).
for x, z in ((40.0, -16.0), (55.0, -12.0), (70.0, -18.0), (84.0, -28.0), (66.0, 14.0), (86.0, 16.0), (88.0, -3.0),
             (38.5, 2.0)):
    prop("Dressing", "lamp_post", (x, Y_ROOF, z), color=STEEL, glow=CREAM)
    omni("Lights", (x, Y_ROOF + 4.0, z), CREAM, 1.1, 12)
# The stair bulkhead: lamps over the door, a sign, pipes up its side.
prop("Dressing", "wall_lamp", (SWX0 - 0.02, Y_ROOF + 2.7, -18.5), rot=(0, FACE_W, 0), color=STEEL, glow=GREEN)
prop("Dressing", "wall_lamp", (SWX0 - 0.02, Y_ROOF + 2.7, -10.0), rot=(0, FACE_W, 0), color=STEEL, glow=GREEN)
omni("Lights", (SWX0 - 0.8, Y_ROOF + 2.4, -14.0), GREEN, 0.8, 8)
sign_board("Signs", "HELIPAD  ->", (SWX0 - 0.08, Y_ROOF + 2.2, -14.0), -90, ELITE, 3.0, 0.6, size=0.7, light=False)
prop("Dressing", "pipe_cluster", (SWX0 - 0.02, Y_ROOF, -8.0), rot=(0, FACE_W, 0), color=STEEL)
prop("Dressing", "ac_unit", (SWX0 - 0.02, Y_ROOF + 1.0, -16.5), rot=(0, FACE_W, 0), color=STEEL)
omni("Lights", (HPX, Y_ROOF + 4.0, HPZ), WHITE, 1.0, 13)
omni("Lights", (88.0, Y_ROOF + 2.0, -10.0), GREEN, 0.7, 8)
# The launch ramp: from the helipad's east edge up to the lip at the tower edge (x 96, z -2..2).
RAMP_X0, LIP_X, LIP_H = HPX + HPR, TB[1], 1.0
ramp_len = LIP_X - RAMP_X0
ramp_ang = math.degrees(math.atan2(LIP_H - HP_H, ramp_len))
collider("LaunchRamp", "Interiors", ((RAMP_X0 + LIP_X) / 2, Y_ROOF + (HP_H + LIP_H) / 2 - 0.1, HPZ),
         (math.hypot(ramp_len, LIP_H - HP_H), 0.2, 4.0), rot=(0, 0, ramp_ang), surface="metal")
box("Dressing", "RampDeck", ((RAMP_X0 + LIP_X) / 2, Y_ROOF + (HP_H + LIP_H) / 2 - 0.2, HPZ),
    (math.hypot(ramp_len, LIP_H - HP_H), 0.2, 4.0), STEEL, rot=(0, 0, ramp_ang), collide=False, surface="metal")
box("Dressing", "RampBase", ((RAMP_X0 + LIP_X) / 2, Y_ROOF, HPZ), (ramp_len, (HP_H + LIP_H) / 2 - 0.2, 4.0), DEEP,
    collide=False)
for k in range(6):  # chevrons pointing out (east), brighter toward the lip
    x = RAMP_X0 + 1.4 + k * 1.75
    y = Y_ROOF + HP_H + (LIP_H - HP_H) * (x - RAMP_X0) / ramp_len + 0.02
    for s in (-1, 1):
        box("Dressing", "Chevron", (x, y, HPZ + s * 0.75), (0.12, 0.03, 1.7), lerp_c(ELITE, ALARM, k / 5), glow=True,
            collide=False, rot=(0, s * 35, ramp_ang))
for s in (-1, 1):
    box("Dressing", "RampEdge", ((RAMP_X0 + LIP_X) / 2, Y_ROOF + (HP_H + LIP_H) / 2 - 0.05, HPZ + s * 2.0),
        (math.hypot(ramp_len, LIP_H - HP_H), 0.05, 0.06), ELITE, rot=(0, 0, ramp_ang), glow=True, collide=False)
    box("Dressing", "LipPost", (LIP_X, Y_ROOF, HPZ + s * 2.2), (0.25, LIP_H + 1.4, 0.25), ALARM, panel=0.5)
    box("Dressing", "LipLamp", (LIP_X, Y_ROOF + LIP_H + 1.4, HPZ + s * 2.2), (0.3, 0.2, 0.3), ALARM, glow=True,
        collide=False)
box("Dressing", "LipEdge", (LIP_X - 0.05, Y_ROOF + LIP_H - 0.05, HPZ), (0.1, 0.06, 4.0), ALARM, glow=True, collide=False)
omni("Lights", (LIP_X - 1.5, Y_ROOF + 2.6, HPZ), ALARM, 0.9, 8)
JA = S.node("JumpAssist", "Node3D", parent="Story", props={
    "transform": xf((LIP_X, Y_ROOF + LIP_H, HPZ), (0, FACE_E, 0)), "script": f'ExtResource("{JUMP}")'})
# Garett's helicopter (ClubHelicopter builds the VehicleProp, the open door, the people inside).
S.node("Helicopter", "Node3D", parent="Story", props={
    "transform": xf((HPX, Y_ROOF + HP_H, HPZ)), "script": f'ExtResource("{HELI}")',
    "hover_offset": f"Vector3({fmt((LIP_X + 8.0 - HPX, -0.5, 0.0))})"}, groups=["dynamic"])
sign("Signs", "PRISM", (66.0, Y_ROOF + 0.05, -10.0), 0, PINK, size=9.0, pitch=-90)

# =======================================================================================
# THE CITY BELOW (backdrop; nothing collides): the Plaza, streets, rooftops, the skyline
# =======================================================================================
VIEW = (30.0, 0.0)
floor_plane("CityGround", -560, 620, -560, 600, hexc("ff6fb5"), hexc("1accff"), y=-0.05, energy=0.4, paving=1)
# The Plaza (spec 23): a formal square south of the towers, a fountain ring, the sign tower.
PLZ = (-60.0, 70.0, 40.0, 150.0)
floor_plane("PlazaGround", PLZ[0], PLZ[1], PLZ[2], PLZ[3], GOLD, CREAM, y=0.02, energy=0.5, paving=1)
FX, FZ = 5.0, 98.0
for k in range(16):
    a = math.radians(k * 22.5)
    box("City", "FountainRim", (FX + math.cos(a) * 12.0, 0, FZ + math.sin(a) * 12.0), (4.8, 0.6, 0.5), GOLD,
        rot=(0, -k * 22.5 + 90, 0), glow=True, collide=False)
for k in range(8):
    a = math.radians(k * 45 + 22.5)
    box("City", "FountainJet", (FX + math.cos(a) * 6.0, 0, FZ + math.sin(a) * 6.0), (0.5, 3.0, 0.5), CYAN, glow=True,
        collide=False)
box("City", "FountainCore", (FX, 0, FZ), (1.2, 7.0, 1.2), CYAN, glow=True, collide=False)
box("City", "FountainWater", (FX, 0.05, FZ), (22.0, 0.05, 22.0), (0.05, 0.3, 0.4), glow=True, collide=False)
box("City", "SignTower", (FX, 0, 62.0), (5.0, 46.0, 5.0), CREAM, panel=0.6, collide=False)
box("City", "SignTowerFace", (FX, 22.0, 64.6), (4.0, 22.0, 0.1), CYAN, glow=True, collide=False)
box("City", "SignTowerCrown", (FX, 46.0, 62.0), (5.4, 0.4, 5.4), GOLD, glow=True, collide=False)
for x in range(-50, 70, 12):  # lamp posts as glow points along the plaza edges and walks
    for z in (46.0, 144.0):
        box("City", "PlazaLamp", (x, 5.0, z), (0.4, 0.4, 0.4), WARM, glow=True, collide=False)
for z in range(52, 144, 12):
    for x in (-54.0, 64.0):
        box("City", "PlazaLamp", (x, 5.0, z), (0.4, 0.4, 0.4), WARM, glow=True, collide=False)
for k in range(10):  # gold path lines radiating from the fountain
    a = math.radians(k * 36)
    ln = 34.0
    box("City", "PlazaPath", (FX + math.cos(a) * (12 + ln / 2), 0.03, FZ + math.sin(a) * (12 + ln / 2)), (ln, 0.02, 0.5),
        GOLD, rot=(0, -k * 36, 0), glow=True, collide=False)
# The Zenith's entrance canopy and the hotel steps (north side of the plaza, under Tower A).
box("City", "Canopy", (-55.0, 6.0, 22.0), (26.0, 0.5, 10.0), GOLD, panel=0.4, collide=False)
box("City", "CanopyEdge", (-55.0, 6.0, 27.0), (26.0, 0.12, 0.12), GOLD, glow=True, collide=False)
for k in range(5):
    box("City", "Steps", (-55.0, k * 0.25, 27.5 + k * 0.6), (30.0, 0.25, 0.6), CREAM, collide=False)
# The street grid around the Zenith block and the plaza.
X_ROADS = [-250, -186, -122, -84, 110, 166, 230, 294]
Z_ROADS = [-250, -186, -122, -60, 166, 230, 294]
ROAD_W, WALK = 16.0, 4.0
CX_ = (-300, 340)
CZ_ = (-300, 340)
EXCLUDE = (-84, 110, -60, 166)  # the Zenith block + the plaza


def city_box(pos, size, color, panel=0.25, glow=False, name="Bldg"):
    return box("City", name, pos, size, color, panel=panel, glow=glow, collide=False)


def face_bands(x, z, sx, sz, h, count, color):
    faces = ["e" if VIEW[0] > x else "w", "s" if VIEW[1] > z else "n"]
    for f in faces:
        for _ in range(count):
            by = R.uniform(0.08, 0.95) * h
            if f in "ns":
                bw = sx * R.uniform(0.3, 0.9)
                pos = (x + R.uniform(-(sx - bw) / 2, (sx - bw) / 2), by, z + (sz / 2 + 0.1) * (1 if f == "s" else -1))
                size = (bw, R.uniform(0.5, 1.4), 0.12)
            else:
                bw = sz * R.uniform(0.3, 0.9)
                pos = (x + (sx / 2 + 0.1) * (1 if f == "e" else -1), by, z + R.uniform(-(sz - bw) / 2, (sz - bw) / 2))
                size = (0.12, R.uniform(0.5, 1.4), bw)
            box("City", "Band", pos, size, color if R.random() < 0.75 else R.choice(NEON), glow=True, collide=False)


def roof_dressing(x, z, sx, sz, h):
    c = R.choice(NEON)
    for dx, dz, ex, ez in ((0, sz / 2, sx, 0.15), (0, -sz / 2, sx, 0.15), (sx / 2, 0, 0.15, sz), (-sx / 2, 0, 0.15, sz)):
        box("City", "RoofEdge", (x + dx, h, z + dz), (ex, 0.15, ez), c, glow=True, collide=False)
    if R.random() < 0.6:
        w, d = R.uniform(3, 7), R.uniform(3, 7)
        city_box((x + R.uniform(-sx / 4, sx / 4), h, z + R.uniform(-sz / 4, sz / 4)), (w, R.uniform(1.5, 4.0), d),
                 DEEP, panel=0.5, name="RoofBox")
    if R.random() < 0.3:
        w = max(sx, sz) * R.uniform(0.35, 0.7)
        sgn = (w, R.uniform(2.5, 5.0), 0.25) if sx > sz else (0.25, R.uniform(2.5, 5.0), w)
        box("City", "RoofSign", (x, h + 1.5, z), sgn, R.choice(NEON), glow=True, collide=False)


def height_for(x, z):
    d = math.hypot(x - VIEW[0], z - VIEW[1])
    if d < 150:
        return R.uniform(18, 70) if R.random() > 0.12 else R.uniform(130, 175)
    if d < 260:
        return R.uniform(30, 95) if R.random() > 0.18 else R.uniform(120, 190)
    return R.uniform(60, 140) if R.random() > 0.3 else R.uniform(140, 230)


def building(x, z, sx, sz, h, color):
    city_box((x, 0, z), (sx, h, sz), color, panel=0.22 if math.hypot(x - VIEW[0], z - VIEW[1]) < 300 else 0.1)
    face_bands(x, z, sx, sz, h, R.randint(2, 6) if h > 40 else R.randint(1, 3), R.choice(NEON))
    roof_dressing(x, z, sx, sz, h)
    if h > 120:
        box("City", "Mast", (x, h, z), (0.4, R.uniform(6, 14), 0.4), STEEL, collide=False)
        box("City", "Beacon", (x, h + 14.5, z), (0.9, 0.9, 0.9), ALARM, glow=True, collide=False)
        box("City", "Crown", (x, h - 1.4, z), (sx + 0.2, 0.3, sz + 0.2), R.choice(NEON), glow=True, collide=False)


def fill_block(x0, x1, z0, z1):
    w, d = x1 - x0, z1 - z0
    nx = 2 if w > 30 and R.random() < 0.7 else 1
    nz = 2 if d > 30 and R.random() < 0.7 else 1
    gap = 3.0
    xs = [x0 + (w + gap) * i / nx for i in range(nx + 1)]
    zs = [z0 + (d + gap) * i / nz for i in range(nz + 1)]
    for i in range(nx):
        for j in range(nz):
            a0, a1 = xs[i], xs[i + 1] - gap
            b0, b1 = zs[j], zs[j + 1] - gap
            cx, cz = (a0 + a1) / 2, (b0 + b1) / 2
            t = (cx - CX_[0]) / (CX_[1] - CX_[0])
            col = gradient([hexc("3a5cff"), hexc("7a3aff"), hexc("ff3ad0")], t)
            building(cx, cz, a1 - a0, b1 - b0, height_for(cx, cz), col)


for xa, xb in zip(X_ROADS, X_ROADS[1:]):
    for za, zb in zip(Z_ROADS, Z_ROADS[1:]):
        if xa >= EXCLUDE[0] and xb <= EXCLUDE[1] and za >= EXCLUDE[2] and zb <= EXCLUDE[3]:
            continue
        bx0, bx1 = xa + ROAD_W / 2, xb - ROAD_W / 2
        bz0, bz1 = za + ROAD_W / 2, zb - ROAD_W / 2
        box("City", "Block", ((bx0 + bx1) / 2, 0, (bz0 + bz1) / 2), (bx1 - bx0, 0.15, bz1 - bz0), hexc("1f6f8a"),
            collide=False)
        fill_block(bx0 + WALK, bx1 - WALK, bz0 + WALK, bz1 - WALK)
# The rest of the Zenith block around the towers (low podium buildings).
for x0, x1, z0, z1, h in ((-76, -38, -52, -20, 34), (-30, 28, -52, -34, 22), (-76, -38, 20, 34, 12),
                          (100, 102, -52, 34, 0)):
    if h:
        city_box(((x0 + x1) / 2, 0, (z0 + z1) / 2), (x1 - x0, h, z1 - z0), hexc("6a4ab0"), panel=0.3, name="Podium")
        roof_dressing((x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0, h)
city_box((66.0, 0, -45.0), (60.0, 26.0, 26.0), hexc("6a1fb0"), panel=0.3, name="Podium")
roof_dressing(66.0, -45.0, 60.0, 26.0, 26.0)
# The far ring: tall silhouettes on the horizon with window bands and beacons.
for k in range(56):
    a = 2 * math.pi * k / 56 + R.uniform(-0.02, 0.02)
    r = R.uniform(470, 580)
    x, z = VIEW[0] + r * math.cos(a), VIEW[1] + r * math.sin(a)
    w, d, h = R.uniform(26, 55), R.uniform(26, 55), R.uniform(110, 300)
    col = gradient([hexc("1accff"), hexc("9933ff"), hexc("ff26d9")], (math.cos(a) + 1) / 2)
    city_box((x, 0, z), (w, h, d), col, panel=0.12, name="Far")
    face_bands(x, z, w, d, h, R.randint(3, 7), R.choice(NEON))
    box("City", "Beacon", (x, h, z), (1.4, 1.4, 1.4), ALARM, glow=True, collide=False)
# Hologram billboards on towers facing the Zenith.
for (x, y, z, w, hh, yaw, c) in ((-190, 95, -140, 26, 14, 50, SKY), (200, 90, -150, 28, 14, -50, MAG),
                                 (-200, 80, 120, 24, 12, 120, GOLD), (220, 100, 140, 26, 13, -125, VIO)):
    box("City", "Billboard", (x, y, z), (w, hh, 0.3), c, rot=(0, yaw, 0), glow=True, collide=False)
    box("City", "BillboardFrame", (x, y - 0.4, z), (w + 1.0, hh + 0.8, 0.5), DEEP, rot=(0, yaw, 0), collide=False)
roads = []
for x in X_ROADS:
    roads.append((x, CZ_[0], x, CZ_[1]))
for z in Z_ROADS:
    roads.append((CX_[0], z, CX_[1], z))
roads.append((CX_[0], 34.0, CX_[1], 34.0))      # the avenue between the towers and the plaza
roads.append((-84.0, 158.0, 110.0, 158.0))      # south of the plaza
S.node("CityTraffic", "Node3D", parent="City", props={
    "script": f'ExtResource("{CITY_TRAFFIC}")',
    "roads": "PackedVector4Array(" + ", ".join(fmt(r) for r in roads) + ")"})

# =======================================================================================
# THE SHOW (ClubBeat: beat global, strobes, lasers, moving heads, LED wall, pulses)
# =======================================================================================
CB = "Show/" + S.node("ClubBeat", "Node3D", parent="Show", props={"script": f'ExtResource("{BEAT}")'},
                      groups=["dynamic"])
S.node("Strobe", "OmniLight3D", parent=CB, props={"transform": xf((66.0, Y_ROOF - 3.5, 0.0)), "light_energy": 0.0,
                                                   "omni_range": 26.0, "light_color": "Color(0.9, 0.9, 1, 1)",
                                                   "shadow_enabled": "false", "light_volumetric_fog_energy": 0.0})
S.node("StrobeTubes", "Node3D", parent=CB)
for x in (56.0, 66.0, 76.0):
    for z in (-8.0, 8.0):
        box(f"{CB}/StrobeTubes", "StrobeTube", (x, Y_ROOF - 2.55, z), (1.4, 0.08, 0.2), WHITE, glow=True,
            collide=False, dynamic=True)
S.node("Lasers", "Node3D", parent=CB)
for fx, fz, yaw, col in ((65.5, -8.0, 180.0, GREEN), (65.5, 8.0, 0.0, PINK), (84.5, -10.0, 90.0, GREEN),
                         (84.5, 10.0, 90.0, PURPLE)):
    S.node("Fan", "Marker3D", parent=f"{CB}/Lasers", props={
        "transform": xf((fx, Y_ROOF - 2.6, fz), (0, yaw, 0)), "metadata/color": f"Color({fmt(col)}, 1)"})
    prop("Show", "laser_projector", (fx, Y_ROOF - 2.0, fz), rot=(180, yaw, 0), color=STEEL, glow=col, collide=False)
S.node("Heads", "Node3D", parent=CB)
for k, (x, z) in enumerate(((58.0, -8.0), (74.0, -8.0), (58.0, 8.0), (74.0, 8.0))):
    S.node("Head", "Marker3D", parent=f"{CB}/Heads", props={
        "transform": xf((x, Y_ROOF - 2.75, z)), "metadata/color": f"Color({fmt([PINK, GREEN, PURPLE, PINK][k])}, 1)"})
    prop("Show", "moving_head", (x, Y_ROOF - 2.0, z), rot=(180, 0, 0), color=STEEL, glow=[PINK, GREEN, PURPLE, PINK][k],
         collide=False)
S.node("Pools", "Node3D", parent=CB)
for x, z, col in POOL_LIGHTS:
    omni(f"{CB}/Pools", (x, Y_BR + 1.0, z), col, 1.3, 8.5)
S.node("House", "Node3D", parent=CB)
for x, z in ((56.0, -8.0), (76.0, -8.0), (56.0, 8.0), (76.0, 8.0), (46.0, 0.0), (66.0, -17.0), (66.0, 17.0)):
    omni(f"{CB}/House", (x, Y_BR - 1.0 if abs(z) > 12 or x < 50 else Y_ROOF - 3.0, z), hexc("c8d0ff"), 0.0, 14)
S.node("LedWall", "Marker3D", parent=CB, props={"transform": xf((87.55, Y_MAIN + 7.3, 0.0), (0, FACE_W, 0))})
S.node("MirrorBall", "Marker3D", parent=CB, props={"transform": xf((DCX, Y_ROOF - 4.6, DCZ))})
S.node("Pulse", "Node3D", parent=CB)  # speaker cones on the stage stacks
for z in (-7.4, 7.4):
    for wz in (-0.42, 0.42):
        s = 0.34 * 1.4
        box(f"{CB}/Pulse", "Cone", (81.6 - 0.41 * 1.4 - 0.02, Y_MAIN + 1.2 + 0.51 * 1.4 - s * 0.3536, z + wz + s * 0.3536),
            (0.04, s, s), GREEN, rot=(45, 0, 0), collide=False, thickness=0.012, dynamic=True)

# Sound and atmosphere (music mix, wind, fog per area; see the scripts).
S.node("ClubSound", "Node", parent="Show", props={"script": f'ExtResource("{SOUND}")'})
S.node("ClubAtmosphere", "Node", parent="Show", props={"script": f'ExtResource("{ATMOS}")'})

# =======================================================================================
# PEOPLE: crowds (CrowdPerson under a Crowd with a lane graph; y = the floor)
# =======================================================================================
def crowd(name, pts, links, exits, hear=0.0):
    props = {"script": f'ExtResource("{CROWD}")',
             "points": "PackedVector3Array(" + ", ".join(fmt(p) for p in pts) + ")",
             "links": "PackedInt32Array(" + ", ".join(str(i) for ab in links for i in ab) + ")",
             "exits": "PackedInt32Array(" + ", ".join(str(e) for e in exits) + ")"}
    if hear:
        props["hear_radius"] = hear
    return "People/" + S.node(name, "Node3D", parent="People", props=props, groups=["dynamic"])


def person(cr, pos, yaw, role, **kw):
    props = {"transform": xf(pos, (0, yaw, 0)), "script": f'ExtResource("{PERSON}")', "role": f'"{role}"',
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


def walkers(cr, links, pts, n, speed=(1.0, 1.35)):
    for _ in range(n):
        a, b = links[PR.randrange(len(links))]
        if PR.random() < 0.5:
            a, b = b, a
        t = PR.uniform(0.05, 0.95)
        pa, pb = pts[a], pts[b]
        p = tuple(pa[i] + (pb[i] - pa[i]) * t for i in range(3))
        person(cr, p, face_to((pa[0], pa[2]), (pb[0], pb[2])), "walk", start_edge=(a, b), start_t=round(t, 3),
               lane_offset=round(PR.uniform(-0.5, 0.5), 2), walk_speed=round(PR.uniform(*speed), 2))


def group_talk(cr, cx, y, cz, n, r=0.7):
    a0 = PR.uniform(0, 360)
    for i in range(n):
        a = math.radians(a0 + i * 360 / n + PR.uniform(-15, 15))
        p = (cx + math.cos(a) * r, y, cz + math.sin(a) * r)
        person(cr, p, face_to((p[0], p[2]), (cx, cz)), "talk" if PR.random() < 0.7 else "idle")


DANCES = ["dance_a", "dance_a", "dance_b", "dance_c"]
# --- Upper level: balconies + VIP lounges ---------------------------------------------------
U = Y_BR
UP_PTS = [(46.0, U, 0.0), (46.0, U, -11.0), (46.0, U, 11.0), (55.0, U, -17.0), (65.5, U, -17.0), (78.0, U, -17.0),
          (86.0, U, -17.0), (55.0, U, 17.0), (65.5, U, 17.0), (78.0, U, 17.0), (65.5, U, 0.0),
          (39.0, U, 0.0),                                    # 11: the sky door vestibule (exit)
          (56.0, U, 22.5), (69.0, U, 22.5), (82.0, U, 22.5),  # 12-14: in the VIP lounges
          (87.0, U, -19.5)]                                  # 15: staff door, north-east (exit)
UP_LINKS = [(0, 1), (0, 2), (1, 3), (3, 4), (4, 5), (5, 6), (2, 7), (7, 8), (8, 9), (4, 10), (8, 10), (0, 11),
            (7, 12), (8, 13), (9, 14), (6, 15)]
UC = crowd("UpperCrowd", UP_PTS, UP_LINKS, [11, 15])
walkers(UC, UP_LINKS[:11], UP_PTS, 5)
for x in (54.0, 60.0, 70.0, 76.0, 82.0):  # leaning on the rail, watching the floor
    for zz, yaw in ((-14.5, 180.0), (14.5, 0.0)):
        if PR.random() < 0.45:
            person(UC, (x + PR.uniform(-1, 1), U, zz), yaw + PR.uniform(-25, 25), PR.choice(["idle", "talk", "phone"]))
for z in (-9.0, -3.0, 6.0):
    person(UC, (49.6, U, z + PR.uniform(-1, 1)), FACE_E + PR.uniform(-20, 20), PR.choice(["idle", "talk"]))
for x, z in ((53.2, -15.2), (68.2, 15.2), (48.6, 5.0)):
    group_talk(UC, x, U, z, 3, r=0.8)
for k in range(3):  # at the upper bar
    person(UC, (45.3, U, -13.0 + k * 1.4), FACE_W, "idle")
for x0, x1, name, col in (VIPS[0], VIPS[2]):  # VIP guests on the booths and sofas
    cx = (x0 + x1) / 2
    for dx in (-0.7, 0.7):
        person(UC, (cx + dx, U, VZ1 - 2.4), 180, "sit", seat_height=0.5)
    person(UC, (x0 + 1.25, U, (VZ0 + VZ1) / 2 + 0.6), FACE_E, "sit", seat_height=0.45)

# --- The hall: dancers, the bar, the lounge, the light bar ----------------------------------
M = Y_MAIN
FL_PTS = [(47.0, M, 0.0), (52.0, M, -12.0), (52.0, M, 12.0), (66.0, M, -12.5), (80.0, M, -12.0), (66.0, M, 12.5),
          (80.0, M, 12.0), (66.0, M, 0.0), (58.0, M, 0.0), (74.0, M, 0.0),
          (40.5, M, 0.0),                        # 10: main entrance (exit)
          (47.0, M, 21.0),                       # 11: restrooms (exit)
          (55.95, M, -21.5), (78.0, M, -21.5)]   # 12-13: staff doors (exits)
FL_LINKS = [(0, 1), (0, 2), (1, 3), (3, 4), (2, 5), (5, 6), (3, 7), (5, 7), (7, 8), (7, 9), (8, 0), (0, 10), (2, 11),
            (3, 12), (4, 13), (4, 9), (6, 9)]
FC = crowd("FloorCrowd", FL_PTS, FL_LINKS, [10, 11, 12, 13])
for i in range(24):
    x = PR.uniform(DFX0 + 0.8, DFX1 - 0.8)
    z = PR.uniform(DFZ0 + 0.8, DFZ1 - 0.8)
    if 64.0 < x < 67.0 and PR.random() < 0.5:
        x += 3.0
    person(FC, (x, M + 0.1, z), face_to((x, z), (84.0, 0.0)) + PR.uniform(-50, 50), "dance", dance_clip=PR.choice(DANCES))
for x, z in BAR_STOOLS[::2]:
    if PR.random() < 0.75:
        person(FC, (x, M, z - 0.05), 0.0 + PR.uniform(-15, 15), "sit", seat_height=0.79)
for x, z in ((54.0, -13.0), (61.5, -13.2), (73.0, -13.0)):
    group_talk(FC, x, M, z, 3, r=0.75)
for z in (-15.0, -8.5, 8.5, 15.0):  # in the booths
    for dz in (-0.6, 0.6):
        if PR.random() < 0.7:
            person(FC, (44.0, M, z + dz), FACE_E, "sit", seat_height=0.45)
for x in (62.0, 66.0, 70.0):
    if PR.random() < 0.8:
        person(FC, (x, M, 15.0), 180, PR.choice(["idle", "talk"]))
group_talk(FC, 56.0, M, 13.5, 3)
group_talk(FC, 76.0, M, 13.5, 2)
walkers(FC, FL_LINKS[:10], FL_PTS, 5)

# --- Staff: bartenders, the DJ (they don't run: ClubStory keeps the DJ playing) -------------
STAFF = "People/" + S.node("Staff", "Node3D", parent="People", props={"script": f'ExtResource("{CROWD}")'},
                           groups=["dynamic"])
for x in (59.0, 66.0, 73.0):
    person(STAFF, (x, M, -18.2), 180, "idle", color=PALE, stays=True, outfit=["Collar"])
person(STAFF, (64.0, M, 18.3), 0, "idle", color=PALE, stays=True, outfit=["Collar"])
person(STAFF, (44.0, U, -12.0), FACE_E, "idle", color=PALE, stays=True, outfit=["Collar"])
person(STAFF, (46.0, Y_ROOF, -4.6), 180, "idle", color=PALE, stays=True, outfit=["Collar"])
person(STAFF, (84.8, M + 1.2, 0.0), FACE_W, "dance", color=GREEN, stays=True, dance_clip="dance_b",
       outfit=["Visor", "Collar"])

# =======================================================================================
# ARMED PEOPLE AND ENCOUNTERS (one group per area, DECISIONS #31)
# =======================================================================================
# 1. The bridge: Silva men holding the PRISM end (hard). Unaware until Rhett is a third of the way over.
BS = squad("BridgeSquad", ["SILVA|That's him! On the bridge!", "SILVA|Hold the door! Nobody gets to the boss!"],
           trigger=((-12.0, Y_BR + 1.5, 0.0), (2.0, 3.0, 6.0)))
grunt(BS, "BridgeLead", (32.0, Y_BR, 0.4), FACE_W, variant="armored", neutral=True, accessories=["Shades"],
      drops="rifle")
grunt(BS, "BridgeA", (26.6, Y_BR, -0.5), FACE_W, neutral=True, pose="guard")
grunt(BS, "BridgeB", (28.8, Y_BR, 2.2), FACE_W, neutral=True, pose="phone", accessories=["Cap"])
grunt(BS, "BridgeC", (30.6, Y_BR, -2.3), FACE_W, variant="armored", neutral=True)
grunt(BS, "BridgeD", (34.4, Y_BR, 2.0), FACE_W, variant="heavy", neutral=True)
grunt(BS, "BridgeE", (22.6, Y_BR, 1.8), FACE_W, neutral=True, pose="guard", accessories=["Beanie"])

# 2. The balconies: Silva men among the crowd (neutral until it kicks off), more out of the staff doors.
BYU = S.node("UpperBystanders", "Node3D", parent="Encounters")
grunt(f"Encounters/{BYU}", "BouncerA", (40.8, U, 1.9), FACE_W, color=BYSTANDER, bystander=True, neutral=True,
      accessories=["Shades"])
grunt(f"Encounters/{BYU}", "BouncerB", (40.8, U, -1.6), FACE_W, color=BYSTANDER, bystander=True, neutral=True,
      accessories=["Cap"])
BSU = squad("BalconySilva", ["SILVA|Rhett's in the club!", "SILVA|Upstairs! He's upstairs!"])
grunt(BSU, "Lookout", (55.0, U, -15.6), 160, neutral=True, pose="phone", accessories=["Shades"])
grunt(BSU, "RailMan", (60.5, U, 15.6), 20, neutral=True, pose="guard")
grunt(BSU, "CatwalkMan", (65.5, U, -3.0), 90, neutral=True, pose="guard", accessories=["Cap"],
      patrol=[(65.5, U, -10.0), (65.5, U, 10.0)])
BE = door_encounter("Balcony", 3, YELLOW, [("StaffN1", (61.95, U, HZ0 + 0.2), FACE_S, 2.0),
                                          ("StaffN2", (73.95, U, HZ0 + 0.2), FACE_S, 2.0),
                                          ("StaffE", (HX1 - 0.2, U, -17.0), FACE_W, 2.0)],
                    (1.0, 0.0, 0.0), tiers={"grunt": 3, "armored": 1}, heavy_from=9,
                    extra={"on_start_lines": lines("RADIO|All units, PRISM upper level!",
                                                   "RADIO|Keep him off the VIP floor!"),
                           "melee_chance": 0.2})
S.node("UpperCommotion", "Node3D", parent="Encounters", props={
    "script": f'ExtResource("{COMMOTION}")', "bounds": f"AABB(36, {U - 1.0}, -21, 53, 9, 52)",
    "crowds": "Array[NodePath]([NodePath(\"../../People/UpperCrowd\")])",
    "squads": "Array[NodePath]([NodePath(\"../BalconySilva\")])",
    "bystanders": f"Array[NodePath]([NodePath(\"../{BYU}\")])",
    "encounters": "Array[NodePath]([NodePath(\"../BalconyEncounter\")])"})

# 3. VIP: Garett's lieutenant and his men in the middle lounge (gold elites), calm until Rhett walks in.
VS = squad("VipSquad", ["SILVA|The boss said you'd come.", "SILVA|Take him apart!"],
           trigger=((69.0, U + 1.5, 21.6), (40.0, 3.0, 3.0)))
grunt(VS, "Lieutenant", (69.0, U, VZ1 - 2.2), 0, color=ELITE, variant="heavy", neutral=True, pose="guard",
      accessories=["Shades", "Collar"])
grunt(VS, "VipA", (66.0, U, 24.0), 30, color=ELITE, variant="armored", neutral=True, pose="phone")
grunt(VS, "VipB", (72.4, U, 23.0), -40, color=ELITE, neutral=True, pose="guard", accessories=["Shades"])
grunt(VS, "VipC", (63.5, U, 27.0), 90, color=ELITE, neutral=True, pose="phone", accessories=["Cap"])

# 4. The hall: Silva men on the floor (neutral), the bouncers, the door group from the bar's back.
BYF = S.node("FloorBystanders", "Node3D", parent="Encounters")
grunt(f"Encounters/{BYF}", "FloorBouncerA", (43.4, M, -2.8), FACE_E, color=BYSTANDER, bystander=True, neutral=True,
      accessories=["Shades"])
grunt(f"Encounters/{BYF}", "FloorBouncerB", (43.4, M, 2.8), FACE_E, color=BYSTANDER, bystander=True, neutral=True)
grunt(f"Encounters/{BYF}", "StageBouncer", (79.6, M, -8.6), FACE_W, color=BYSTANDER, bystander=True, neutral=True,
      accessories=["Shades"])
FS = squad("FloorSilva", ["SILVA|Down here! He's on the floor!", "SILVA|Through the crowd, get him!"])
grunt(FS, "DancerSilva", (70.0, M + 0.1, -4.0), 90, neutral=True, pose="guard", accessories=["Shades"])
grunt(FS, "BarSilva", (75.6, M, -13.4), 200, neutral=True, pose="phone", drops="shotgun")
grunt(FS, "BoothSilva", (47.0, M, 9.0), FACE_E, neutral=True, pose="guard", kind="knife")
FE = door_encounter("Floor", 5, YELLOW, [("BarDoorW", (55.95, M, HZ0 + 0.2), FACE_S, 2.6),
                                        ("BarDoorE", (77.95, M, HZ0 + 0.2), FACE_S, 2.6),
                                        ("StageDoorN", (HX1 - 0.2, M + 1.2, -11.0), FACE_W, 1.8)],
                    (-0.5, 0.0, -1.0), tiers={"grunt": 3, "armored": 1.5}, heavy_from=0, max_heavy=1,
                    extra={"on_start_lines": lines("RADIO|He's on the dance floor! Everyone in!",
                                                   "RADIO|Lock the back. He doesn't reach the roof."),
                           "melee_chance": 0.25})
S.node("FloorCommotion", "Node3D", parent="Encounters", props={
    "script": f'ExtResource("{COMMOTION}")', "bounds": f"AABB(42, {M - 1.0}, -20, 46, 8.2, 40)",
    "crowds": "Array[NodePath]([NodePath(\"../../People/FloorCrowd\")])",
    "squads": "Array[NodePath]([NodePath(\"../FloorSilva\")])",
    "bystanders": f"Array[NodePath]([NodePath(\"../{BYF}\")])",
    "encounters": "Array[NodePath]([NodePath(\"../FloorEncounter\")])"})

# 5. Back of house: a group out of the kitchen, the stock room and the security office.
BKE = door_encounter("Back", 4, YELLOW, [("KitchenDoor", (56.0, M, CZ0 + 0.2), FACE_S, 1.8),
                                        ("SecurityDoor", (72.0, M, CZ0 + 0.2), FACE_S, 1.8),
                                        ("LockerDoor", (82.0, M, CZ0 + 0.2), FACE_S, 1.8),
                                        ("StairDoor", (87.4, M, CZ1 - 0.2), 0, 1.6)],
                     (1.0, 0.0, 0.0), trigger=((48.0, M + 1.5, -22.0), (3.0, 3.0, 4.0)),
                     tiers={"grunt": 2, "armored": 1.5}, heavy_from=9,
                     extra={"on_start_lines": lines("RADIO|He's in the back! Stairwell team, move!"),
                            "melee_chance": 0.35})

# 6. The roof (optional): Garett's bodyguards around the pad while the helicopter lifts.
RS = squad("RoofSquad", ["SILVA|Cover the boss!", "SILVA|Keep him off the pad!"],
           trigger=((86.0, Y_ROOF + 1.5, -22.0), (4.0, 3.0, 4.0)))
grunt(RS, "PadGuardA", (80.0, Y_ROOF + HP_H, -7.0), 150, color=ELITE, variant="armored", neutral=True,
      accessories=["Shades"])
grunt(RS, "PadGuardB", (70.0, Y_ROOF, -6.0), -150, color=ELITE, neutral=True, pose="guard")
grunt(RS, "PadGuardC", (68.0, Y_ROOF + HP_H, 9.0), -90, color=ELITE, neutral=True, pose="guard", accessories=["Cap"])
S.node("CredDrops", "Node", parent="Encounters", props={"script": f'ExtResource("{DROPS}")'})

# =======================================================================================
# ZONES (banners + ambience: wind outside, the club's music is the sound inside)
# =======================================================================================
zone("Zenith Skywalk", PALE, BX0, BX1, -BW, BW, ambience="amb_city", banner=True, y0=Y_BR - 1.0, height=6.0)
zone("PRISM", PINK, 36.0, 88.0, -20.0, 30.0, ambience="none", banner=True, y0=Y_BR - 0.5, height=7.0)
zone("VIP", ELITE, VX0, VX1, VZ0, VZ1, ambience="none", banner=False, y0=Y_BR - 0.5, height=5.0)
zone("The Floor", GREEN, HX0, HX1, HZ0, HZ1, ambience="none", banner=True, y0=Y_MAIN - 0.5, height=7.6)
zone("Back of House", TEAL, HX0, SWX1, TB[2], HZ0, ambience="amb_servers", banner=True, y0=Y_MAIN - 0.5, height=4.0)
zone("Stairwell", GREEN, SWX0, SWX1, SWZ0, SWZ1, ambience="amb_servers", banner=False, y0=Y_MAIN - 0.5,
     height=Y_ROOF - Y_MAIN + 3.0)
zone("The Roof", ELITE, TB[0], TB[1] + 20.0, TB[2], TB[3], ambience="amb_city", banner=True, y0=Y_ROOF - 0.3,
     height=12.0)

# =======================================================================================
# MISSION
# =======================================================================================
wp = {
    "skydoor": marker("Waypoints", "WpSkyDoor", (37.5, Y_BR + 1.6, 0.0)),
    "balcony": marker("Waypoints", "WpBalcony", (48.0, U + 1.6, 0.0)),
    "east": marker("Waypoints", "WpBalconyEast", (82.0, U + 1.6, 17.0)),
    "vip": marker("Waypoints", "WpVip", (69.0, U + 1.6, 23.5)),
    "floor": marker("Waypoints", "WpFloor", (70.0, M + 1.6, 6.0)),
    "back": marker("Waypoints", "WpBack", (46.0, M + 1.6, -21.5)),
    "stairs": marker("Waypoints", "WpStairs", (90.4, M + 1.6, -21.5)),
    "roof": marker("Waypoints", "WpRoof", (86.0, Y_ROOF + 1.6, -22.0)),
    "heli": marker("Waypoints", "WpHeli", (LIP_X - 0.5, Y_ROOF + LIP_H + 1.6, HPZ)),
}
cp = [
    marker("Checkpoints", "CpBridge", (-35.0, Y_BR, 0.0), FACE_E),
    marker("Checkpoints", "CpSkyDoor", (33.0, Y_BR, 0.0), FACE_E),
    marker("Checkpoints", "CpBalcony", (45.0, U, 0.0), FACE_E),
    marker("Checkpoints", "CpVip", (60.0, U, 17.0), FACE_E),
    marker("Checkpoints", "CpStair", (86.8, U, 12.2), FACE_W),
    marker("Checkpoints", "CpBack", (44.0, M, -16.0), 180),
    marker("Checkpoints", "CpStairwell", (87.0, M, -22.2), FACE_E),
    marker("Checkpoints", "CpRoof", (82.0, Y_ROOF, -5.0), -105),
]
S.node("KickedOff", "Node", parent="Mission", props={"script": f'ExtResource("{FLAG}")', "flag": '"club_kicked_off"'})
S.node("BalconyFight", "Node", parent="Mission", props={
    "script": f'ExtResource("{ALLDONE}")',
    "parts": "Array[NodePath]([NodePath(\"../../Encounters/BalconySilva\"), NodePath(\"../../Encounters/BalconyEncounter\")])"})
S.node("FloorFight", "Node", parent="Mission", props={
    "script": f'ExtResource("{ALLDONE}")',
    "parts": "Array[NodePath]([NodePath(\"../../Encounters/FloorSilva\"), NodePath(\"../../Encounters/FloorEncounter\")])"})
S.node("Director", "Node", parent="Mission", props={
    "script": f'ExtResource("{DIRECTOR}")', "mission_title": '"PRISM"', "end_card_delay": 3.5,
    "complete_subtitle": '"Rhett is aboard Garett\'s helicopter"'})
steps = [  # (text, waypoint, condition / encounter, opens, checkpoint)
    ("Cross the sky bridge to PRISM", "skydoor", ("enc", "Encounters/BridgeSquad"), "Doors/SkyDoor", 0),
    ("Find Rena. Search PRISM", "balcony", ("cond", "Mission/KickedOff"), None, 1),
    ("Fight along the balconies", "east", ("cond", "Mission/BalconyFight"), None, 2),
    ("Search the VIP lounges", "vip", ("enc", "Encounters/VipSquad"), None, 3),
    ("Down to the dance floor", "floor", ("cond", "Mission/FloorFight"), "Doors/BackDoor", 4),
    ("Through the back of house", "stairs", ("enc", "Encounters/BackEncounter"), "Doors/RoofDoor", 5),
    ("Get to the roof", "roof", None, None, 6),
    ("Garett's getting away. Jump for the helicopter!", "heli", ("cond", "Story/JumpAssist"), None, 7),
]
for i, (text, w, cond, opens, c) in enumerate(steps):
    props = {"script": f'ExtResource("{STEP}")', "text": f'"{text}"',
             "waypoint": f'NodePath("../../../Waypoints/{wp[w]}")',
             "checkpoint_spawn": f'NodePath("../../../Checkpoints/{cp[c]}")'}
    if cond:
        props["encounter" if cond[0] == "enc" else "condition"] = f'NodePath("../../../{cond[1]}")'
    if opens:
        props["opens"] = f'NodePath("../../../{opens}")'
    if w == "roof":
        props["reach_radius"] = 3.5
    S.node(f"Step{i + 1}", "Node", parent="Mission/Director", props=props)

# =======================================================================================
# Post-pass: the City backdrop gets its own batcher (group dynamic keeps it out of the main one)
# =======================================================================================
for i, n in enumerate(S.nodes):
    head, _, rest = n.partition("\n")
    if 'parent="City"' not in head and not (head.startswith('[node name="CityGround"')):
        continue
    if head.startswith('[node name="CityGround"'):
        head = head.replace('parent="Floors"', 'parent="City"')
    elif "groups=" not in head and (f'instance=ExtResource("{BOX}")' in head):
        head = head[:-1] + ' groups=["dynamic"]]'
    S.nodes[i] = head + ("\n" + rest if rest else "")
S.node("Batcher", parent="City", instance=BATCH, props={"exclude_group": '&"no_such_group"', "cell_size": 100.0,
                                                         "kit_range": 160.0,
                                                         "prop_range": 400.0})
S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH, props={
    "small_prop_range": 40.0, "prop_range": 90.0, "kit_range": 90.0, "kit_range_margin": 10.0})

Path("scenes/levels").mkdir(parents=True, exist_ok=True)
S.write("scenes/levels/club_level.tscn")
n_people = sum(1 for n in S.nodes if 'name="Civ' in n)
n_grunts = sum(1 for n in S.nodes if f'instance=ExtResource("{GRUNT}")' in n)
print(f"wrote scenes/levels/club_level.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings), "
      f"{neon_props.COUNT['props']} props, {n_people} civilians, {n_grunts} placed armed men")
