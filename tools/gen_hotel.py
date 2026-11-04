"""Generates scenes/levels/hotel_level.tscn: the Zenith Hotel and Garett's penthouse (spec 23, scene 2;
build notes in docs/specs/23b-hotel.md).

Run from the project root:  PYTHONDONTWRITEBYTECODE=1 python3 tools/gen_hotel.py
Re-running overwrites the scene, so edit this file, not the .tscn.

Tower A (the hotel) stands on the north side of the Plaza: x -28..28, z -52..0 (the entrance on z 0,
the Plaza to the south, +Z). Tower B (PRISM) is east of it (x 60..104); the sky bridge leaves the
penthouse's east wall at y 120. The route climbs through five stacked floors (forward is mostly -Z
on the ground, then up):

  L0  Lobby                y 0     x -22..22, z -30..0     start inside the doors; the lobby is held
  L0  Back of house        y 0     x 12..22,  z -44..-30   the service lift (0 -> 36)
  12  Guest floor          y 36    corridors A (west) and B (south), rooms; the glass lift lobby
      Glass lift           x -20, outside the south facade (36 -> 84): the city and the Plaza fall away
  28  The Aurora           y 84    x -26..26, z -36..0     gala restaurant / ballroom, glass S/W/E
      Service stairs       y 84..96 x 16..26, z -52..-36   three flights
  31  Security             y 96    x -26..16, z -52..-6    Garett's detail; the private lift (96 -> 120)
  PH  The penthouse        y 120   x -28..28, z -52..0     empty; Rena's bow on the couch; the bridge door (E)

Everything outside (the Plaza, the city, PRISM, the bridge) is a backdrop without collision, hidden
when it can't be seen (BackdropCull), and every floor is its own culled subtree with its own
StaticBatcher, so only the floor you are on (and what shows through its glass) is drawn.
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

DOOR_SCRIPT = S.ext_res("Script", "res://scripts/world/door.gd")
DIRECTOR = S.ext_res("Script", "res://scripts/missions/mission_director.gd")
STEP = S.ext_res("Script", "res://scripts/missions/mission_step.gd")
ELEVATOR = S.ext_res("Script", "res://scripts/world/elevator.gd")
ALT_FOG = S.ext_res("Script", "res://scripts/world/altitude_fog.gd")
SPAWN_DOOR = S.ext_res("Script", "res://scripts/world/spawn_door.gd")
FLICKER = S.ext_res("Script", "res://scripts/world/flicker.gd")
CITY_TRAFFIC = S.ext_res("Script", "res://scripts/world/city_traffic.gd")
CULL = S.ext_res("Script", "res://scripts/world/backdrop_cull.gd")
FIRE = S.ext_res("Script", "res://scripts/world/fire_fx.gd")
SQUAD = S.ext_res("Script", "res://scripts/world/squad.gd")
GRUNT = S.ext_res("PackedScene", "res://scenes/enemies/grunt.tscn")
CROWD = S.ext_res("Script", "res://scripts/world/crowd.gd")
PERSON = S.ext_res("Script", "res://scripts/world/crowd_person.gd")
COMMOTION = S.ext_res("Script", "res://scripts/market/commotion.gd")
FLAG = S.ext_res("Script", "res://scripts/market/flag_condition.gd")
ALLDONE = S.ext_res("Script", "res://scripts/market/all_done.gd")
DROPS = S.ext_res("Script", "res://scripts/market/cred_drops.gd")
VEHICLE = S.ext_res("Script", "res://scripts/props/vehicle_prop.gd")
PICKUP = S.ext_res("Script", "res://scripts/combat/weapon_pickup.gd")
BEACON = S.ext_res("Script", "res://scripts/hotel/beacon_blink.gd")

# --- Palettes (spec 23) ------------------------------------------------------------------
VIOLET, BLUE, PALE = hexc("8c4dff"), hexc("3d7bff"), hexc("e8e4ff")   # the Zenith Hotel
LILAC = hexc("b49cff")
DEEP = hexc("2a2a6a")
ICE = hexc("9ec8ff")
CHAMPAGNE = hexc("fff4d6")           # warm-white lamp light in the public floors (not the penthouse)
AMBER = hexc("ffb020")               # hotel security (enemies)
ELITE = hexc("ffcc40")               # Silva elites (Garett's detail)
ALARM = hexc("ff2633")
GOLD, WARM_WHITE, CYAN = hexc("ffd36b"), hexc("fff4d6"), hexc("2ee6ff")  # the Plaza
PLAZA_RED = hexc("ff2e3d")
PURPLE, PINK, GREEN = hexc("b026ff"), hexc("ff2e9a"), hexc("4dff6a")   # PRISM
MAG, CYN, VIO = hexc("ff26d9"), hexc("1accff"), hexc("9933ff")
NEON = [MAG, CYN, VIO, PINK, hexc("39ffb0"), BLUE]
SODIUM = hexc("ffb347")
RENA = hexc("ffe680")                # her soft yellow (only in the story's bow)
GARETT = hexc("f2e6d8")              # ivory (his truck); the red is ALARM

FACE_N, FACE_S, FACE_W, FACE_E = 0, 180, 90, -90  # prop/door yaw: front faces -Z / +Z / -X / +X
R = neon_gen.rng
PR = random.Random(2324)  # people

# Floor heights.
Y_GUEST, Y_AURORA, Y_SEC, Y_PH = 36.0, 84.0, 96.0, 120.0
# Lifts: (x, z) cab centres.
SL = (17.0, -47.5)       # service lift, doors south (+Z)
GL = (-20.0, 3.0)        # glass lift outside the south facade, doors north (-Z)
PL = (-22.7, -14.0)      # private lift, doors east (+X)

S.node("Hotel", "Node3D", parent=None, groups=["navigation_source"])
for g in ("Floors", "Ground", "Doors", "Lights", "Waypoints", "Checkpoints", "Encounters", "People", "Zones",
          "Mission", "Story", "Lifts"):
    group(g)
# Backdrops (each its own batcher, hidden when unseen) and the floors (same).
S.node("Outside", "Node3D", parent=".", groups=["dynamic"])
S.node("Levels", "Node3D", parent=".", groups=["dynamic"])
LEVELS = {}


def level(name):
    """A culled floor subtree with its own StaticBatcher (kept out of the main one)."""
    path = "Levels/" + S.node(name, "Node3D", parent="Levels", groups=["dynamic"])
    LEVELS[name] = path
    return path


# =======================================================================================
# HELPERS
# =======================================================================================
def marker(parent, name, pos, yaw=0.0):
    return S.node(name, "Marker3D", parent=parent, props={"transform": xf(pos, (0, yaw, 0))})


def omni(parent, pos, color, energy=1.0, rng_=8.0, atten=1.2):
    return S.node("Light", "OmniLight3D", parent=parent, props={
        "transform": xf(pos), "light_color": f"Color({fmt(color)}, 1)", "light_energy": energy,
        "omni_range": rng_, "omni_attenuation": atten, "shadow_enabled": "false", "light_volumetric_fog_energy": 0.0})


def spot(parent, pos, rot, color, energy=2.0, rng_=12.0, angle=35.0):
    return S.node("Spot", "SpotLight3D", parent=parent, props={
        "transform": xf(pos, rot), "light_color": f"Color({fmt(color)}, 1)", "light_energy": energy,
        "spot_range": rng_, "spot_angle": angle, "shadow_enabled": "false"})


def flicker(parent, name, pattern="buzz"):
    return S.node(name, "Node3D", parent=parent, props={"script": f'ExtResource("{FLICKER}")',
                                                        "pattern": f'"{pattern}"'})


def tube(parent, pos, size, color, rot=(0, 0, 0)):
    box(parent, "Tube", pos, size, color, rot=rot, glow=True, collide=False, dynamic=True)


def flicker_tube(parent, name, pos, size, color, light_off=(0, -0.4, 0), energy=0.9, rng_=7.0, pattern="dying"):
    f = flicker(parent, name, pattern)
    tube(f"{parent}/{f}", pos, size, color)
    omni(f"{parent}/{f}", (pos[0] + light_off[0], pos[1] + light_off[1], pos[2] + light_off[2]), color, energy, rng_)


def label(parent, text, pos, yaw=0.0, size=96, px=0.006, color=PALE, glow=1.8, name="Sign", outline=False, rot=None):
    """Glowing lettering (Label3D, unshaded, HDR colour so it blooms); faces +Z rotated by yaw."""
    c = tuple(v * glow for v in color)
    props = {"transform": xf(pos, rot if rot is not None else (0, yaw, 0)), "text": f'"{text}"', "font_size": size, "pixel_size": px,
             "modulate": f"Color({fmt(c)}, 1)", "outline_size": 14 if outline else 0, "double_sided": "false",
             "shaded": "false", "texture_filter": 4}
    if outline:
        props["outline_modulate"] = f"Color({fmt(tuple(v * 0.3 for v in color))}, 1)"
    return S.node(name, "Label3D", parent=parent, props=props)


def fire(parent, pos, energy=2.2, rng_=9.0, radius=0.3):
    S.node("Fire", "Node3D", parent=parent, props={"transform": xf(pos), "script": f'ExtResource("{FIRE}")',
                                                   "kind": '"fire"', "light_energy": energy, "light_range": rng_,
                                                   "radius": radius})


def smoke(parent, pos, radius=0.4):
    S.node("Steam", "Node3D", parent=parent, props={"transform": xf(pos), "script": f'ExtResource("{FIRE}")',
                                                    "kind": '"steam"', "radius": radius})


def vehicle(parent, model, pos, rot, color):
    S.node(model.capitalize().replace("_", ""), "Node3D", parent=parent, props={
        "transform": xf(pos, rot), "script": f'ExtResource("{VEHICLE}")',
        "model": f'"{model}"', "line_color": f"Color({fmt(color)}, 1)"})


def reparent_last(new_parent):
    """Moves the node written last (e.g. a floor_plane, always under Floors) to another parent."""
    head, _, rest = S.nodes[-1].partition("\n")
    old = head.split('parent="', 1)[1].split('"', 1)[0]
    S.nodes[-1] = head.replace(f'parent="{old}"', f'parent="{new_parent}"') + ("\n" + rest if rest else "")


def ifloor(parent, name, x0, x1, z0, z1, col_a, col_b=None, kind="lobby", y=0.0, energy=0.5, surface="tile", **kw):
    """An interior floor (docs/rendering.md) at storey height y, placed in a culled level subtree."""
    interior_floor(name, x0, x1, z0, z1, col_a, col_b, kind=kind, y=y + 0.006, energy=energy, surface=surface, **kw)
    reparent_last(parent)


def slab(parent, name, x0, x1, z0, z1, y, color=DEEP, surface="tile"):
    """A storey's structural floor slab (collision + its edge lines), top at y."""
    box(parent, name, ((x0 + x1) / 2, y - 0.3, (z0 + z1) / 2), (x1 - x0, 0.3, z1 - z0), color, panel=0.0,
        surface=surface)


def door(name, x, z, width=4.0, axis_z=False, y=0.0, color=ALARM, locked_color=None):
    """Locked sliding door at a doorway (between two wall slabs)."""
    props = {"transform": xf((x, y, z)), "script": f'ExtResource("{DOOR_SCRIPT}")',
             "width": width, "axis_z": "true" if axis_z else "false"}
    if locked_color is not None:
        props["locked_color"] = f"Color({fmt(locked_color)}, 1)"
    n = S.node(name, "Node3D", parent="Doors", props=props)
    size = (0.3, 3.2, width / 2) if axis_z else (width / 2, 3.2, 0.3)
    for leaf, sg in (("LeafL", -1), ("LeafR", 1)):  # closed positions, as Door._apply(0) puts them
        off = (0, 0, sg * width / 4) if axis_z else (sg * width / 4, 0, 0)
        box(f"Doors/{n}", leaf, off, size, color, panel=0.4, dynamic=True)
    strip = (0.12, 0.12, width + 0.4) if axis_z else (width + 0.4, 0.12, 0.12)
    box("Doors", f"{name}Strip", (x, y + 3.25, z), strip, color, glow=True, collide=False)
    return n


def glass_wall(parent, side, fixed, a, b, y0, height, color, spacing=4.5, sill=0.35):
    """Floor-to-ceiling glass: slim mullions every `spacing` m, a sill and a head, a thin collider."""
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
         lit=0.25, spacing=4.5, ceiling=True, gaps=None):
    """shell() for the solid walls, glass_wall() for the sides in `glass`. gaps = {side: [(a, b)]}
    openings in a glazed side (e.g. a lift door in a glass wall)."""
    doors = [] if door is None else ([door] if isinstance(door, tuple) else list(door))
    thick = 0.5
    if not glass:
        shell(parent, x0, x1, z0, z1, height, color, door=doors, y0=y0, accent=accent, lit=lit, ceiling=ceiling)
        return
    _shell_no_glass(parent, x0, x1, z0, z1, height, color, doors, glass, y0, accent, lit, ceiling)
    gc = glass_color or color
    gaps = gaps or {}
    for s in glass:
        if s in "ns":
            fixed, a, b = (z0 + thick / 2 if s == "n" else z1 - thick / 2), x0, x1
        else:
            fixed, a, b = (x0 + thick / 2 if s == "w" else x1 - thick / 2), z0 + thick, z1 - thick
        cuts = sorted(gaps.get(s, []))
        cur = a
        for ga, gb in cuts:
            if ga - cur > 0.3:
                glass_wall(parent, s, fixed, cur, ga, y0, height, gc, spacing)
            cur = gb
        if b - cur > 0.3:
            glass_wall(parent, s, fixed, cur, b, y0, height, gc, spacing)


def _shell_no_glass(parent, x0, x1, z0, z1, height, color, doors, skip, y0, accent, lit, ceiling):
    """shell() but the sides in `skip` are left open (glazed by the caller)."""
    mark = len(S.nodes)
    shell(parent, x0, x1, z0, z1, height, color, door=doors, glass_side=skip, y0=y0, accent=accent, lit=lit,
          ceiling=ceiling)
    keep = []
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


def spawn_door(enc, name, pos, yaw, width=1.6, walk_out=2.2, frame=VIOLET, leaf=hexc("3a3170")):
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
    return path


def lines(*ls):
    return "Array[String]([" + ", ".join(f'"{l}"' for l in ls) + "])"


def paths(*ps):
    return "Array[NodePath]([" + ", ".join(f'NodePath("{p}")' for p in ps) + "])"


def door_encounter(area, count, color, trigger_pos, trigger_size, doors, forward=(0, 0, -1), stagger=0.7,
                   min_ahead=5.0, frame=VIOLET, **kw):
    """ONE group of `count` enemies filing out of `doors` [(name, pos, yaw, walk_out)] ahead of
    the player (DECISIONS #31): WaveSpawner with a single wave, stagger and route_forward."""
    extra = kw.pop("extra", {})
    extra.update({"stagger": stagger, "route_forward": f"Vector3({fmt(forward)})", "min_ahead": min_ahead,
                  "first_delay": 0.5})
    encounter(area, [count], color, trigger_pos, trigger_size, [], extra=extra, **kw)
    enc = f"Encounters/{area}Encounter"
    for name, pos, yaw, walk in doors:
        spawn_door(enc, name, pos, yaw, walk_out=walk, frame=frame)
    return enc


def fear(lines_, flee=0.0, speaker="RADIO"):
    out = {"on_start_lines": lines(*lines_)}
    if speaker != "RADIO":
        out["chatter_speaker"] = f'"{speaker}"'
    if flee:
        out["flee_chance"] = flee
    return out


def grunt(parent, name, pos, yaw, color=AMBER, variant="grunt", pose="guard", unaware=True, accessories=None,
          drops="", health=0.0, kind="gun"):
    props = {"transform": xf(pos, (0, yaw, 0)), "faction_color": f"Color({fmt(color)}, 1)",
             "variant": f'"{variant}"', "idle_pose": f'"{pose}"', "weapon_kind": f'"{kind}"'}
    if unaware:
        props["unaware"] = "true"
    if accessories is not None:
        props["accessories"] = "Array[String]([" + ", ".join(f'"{a}"' for a in accessories) + "])"
    if drops:
        props["drops"] = f'"{drops}"'
    if health:
        props["max_health"] = health
    return S.node(name, parent=parent, instance=GRUNT, props=props)


def squad(name, alert_lines, speaker="SECURITY", parent="Encounters"):
    props = {"script": f'ExtResource("{SQUAD}")', "on_alert_lines": lines(*alert_lines),
             "chatter_speaker": f'"{speaker}"'}
    return f"{parent}/" + S.node(name, "Node3D", parent=parent, props=props)


def crowd(name, pts, links, exits, y=0.0, hear=0.0):
    props = {"script": f'ExtResource("{CROWD}")',
             "points": "PackedVector3Array(" + ", ".join(fmt((x, y, z)) for x, z in pts) + ")",
             "links": "PackedInt32Array(" + ", ".join(str(i) for ab in links for i in ab) + ")",
             "exits": "PackedInt32Array(" + ", ".join(str(e) for e in exits) + ")"}
    if hear:
        props["hear_radius"] = hear
    return "People/" + S.node(name, "Node3D", parent="People", props=props, groups=["dynamic"])


def hsv(h, s, v):
    import colorsys
    return colorsys.hsv_to_rgb(h, s, v)


def guest_color():
    """Gala and lobby guests: evening wear in pale, cool colours (the palette stays the hotel's)."""
    return hsv(PR.uniform(0.6, 0.85), PR.uniform(0.15, 0.45), 1.0)


def person(cr, pos, yaw, role, y=0.0, **kw):
    props = {"transform": xf((pos[0], y, pos[1]), (0, yaw, 0)),
             "script": f'ExtResource("{PERSON}")', "role": f'"{role}"',
             "color": f"Color({fmt(kw.pop('color', guest_color()))}, 1)"}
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
    S.node("Guest", "Node3D", parent=cr, props=props)


def face_to(p, q):
    return math.degrees(math.atan2(-(q[0] - p[0]), -(q[1] - p[1])))


def stairs(parent, x0, x1, z_low, z_high, y_low, h, color, steps=None):
    """A visual flight of steps rising from z_low (y_low) to z_high (y_low + h), with a walkable ramp."""
    run = abs(z_high - z_low)
    n = steps or max(4, int(h / 0.25))
    dz = (z_high - z_low) / n
    for i in range(n):
        z = z_low + dz * (i + 0.5)
        box(parent, "Step", ((x0 + x1) / 2, y_low + h * i / n, z), (x1 - x0, h / n, abs(dz)), color, collide=False,
            panel=0.0)
    ang = math.degrees(math.atan2(h, run))
    sgn = -1 if z_high > z_low else 1
    collider("StairRamp", parent, ((x0 + x1) / 2, y_low + h / 2 - 0.1, (z_low + z_high) / 2),
             (x1 - x0, 0.2, math.hypot(run, h)), rot=(sgn * ang, 0, 0), surface="metal")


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


def frame_art(parent, pos, yaw, w, h, color, inner=None):
    """A framed artwork / mirror on a wall facing +Z rotated by yaw: a dark canvas, a glowing
    abstract stroke or two, a thin frame."""
    rad = math.radians(yaw)
    fx, fz = math.sin(rad), math.cos(rad)
    box(parent, "Frame", pos, (w, h, 0.06), color, rot=(0, yaw, 0), collide=False, panel=0.0)
    c = inner or color
    p2 = (pos[0] + fx * 0.04, pos[1] + h * 0.25, pos[2] + fz * 0.04)
    box(parent, "Stroke", p2, (w * 0.6, 0.04, 0.02), c, rot=(0, yaw, 18), glow=True, collide=False)
    p3 = (pos[0] + fx * 0.04, pos[1] + h * 0.55, pos[2] + fz * 0.04)
    box(parent, "Stroke", p3, (w * 0.35, 0.04, 0.02), c, rot=(0, yaw, -32), glow=True, collide=False)


def sconce(parent, pos, yaw, color=CHAMPAGNE, light=True, energy=0.6, rng_=5.0):
    """A wall sconce: a glowing upright shade on a small plate, facing +Z rotated by yaw."""
    rad = math.radians(yaw)
    fx, fz = math.sin(rad), math.cos(rad)
    box(parent, "SconcePlate", pos, (0.18, 0.4, 0.04), PALE, rot=(0, yaw, 0), collide=False)
    box(parent, "Sconce", (pos[0] + fx * 0.1, pos[1] + 0.08, pos[2] + fz * 0.1), (0.14, 0.28, 0.1), color,
        rot=(0, yaw, 0), glow=True, collide=False)
    if light:
        omni(parent, (pos[0] + fx * 0.6, pos[1] + 0.3, pos[2] + fz * 0.6), color, energy, rng_)


# =======================================================================================
# LIFTS (scripts/world/elevator.gd): built in the Elevator's local frame (doors on local -Z)
# =======================================================================================
def _shape(parent, name, center, size):
    sh = S.sub_res("BoxShape3D", {"size": f"Vector3({fmt(size)})"})
    S.node(name, "CollisionShape3D", parent=parent, props={"transform": xf(center), "shape": f'SubResource("{sh}")'})


def lift(name, x, z, yaw, floors, frame, trim, glass=True, ride_lines=(), locked=True, speed=9.0, accel=4.0,
         open_color=None, arrive_color=None, locked_color=None):
    """An Elevator with a 5.4 m cab: glass (scenic) or panelled walls on three sides, sliding cab
    doors on local -Z, a landing door pair at each floor. Returns the node path."""
    props = {"transform": xf((x, 0, z), (0, yaw, 0)), "script": f'ExtResource("{ELEVATOR}")',
             "floors": "PackedFloat32Array(" + ", ".join(f"{f:g}" for f in floors) + ")", "door_width": 2.4,
             "speed": speed, "accel": accel,
             "ride_lines": "Array[String]([" + ", ".join(f'"{l}"' for l in ride_lines) + "])"}
    if not locked:
        props["locked"] = "false"
    if open_color is not None:
        props["open_color"] = f"Color({fmt(open_color)}, 1)"
    if arrive_color is not None:
        props["arrive_color"] = f"Color({fmt(arrive_color)}, 1)"
    if locked_color is not None:
        props["locked_color"] = f"Color({fmt(locked_color)}, 1)"
    el = "Lifts/" + S.node(name, "Node3D", parent="Lifts", props=props)
    S.node("Cab", "AnimatableBody3D", parent=el, groups=["dynamic"], props={"metadata/surface": '"metal"'})
    cab = f"{el}/Cab"

    def cbox(n, pos, size, color, **kw):
        box(cab, n, pos, size, color, collide=False, dynamic=True, **kw)

    h = 2.7
    _shape(cab, "FloorShape", (0, -0.15, 0), (5.4, 0.3, 5.4))
    _shape(cab, "RoofShape", (0, 3.1, 0), (5.4, 0.2, 5.4))
    _shape(cab, "WallS", (0, 1.5, h - 0.05), (5.4, 3.0, 0.1))
    _shape(cab, "WallE", (h - 0.05, 1.5, 0), (0.1, 3.0, 5.4))
    _shape(cab, "WallW", (-h + 0.05, 1.5, 0), (0.1, 3.0, 5.4))
    for sx in (-1, 1):
        _shape(cab, "PanelN", (sx * 1.95, 1.5, -h + 0.05), (1.5, 3.0, 0.1))
    _shape(cab, "HeaderN", (0, 2.8, -h + 0.05), (2.4, 0.4, 0.1))
    cbox("CabFloor", (0, -0.15, 0), (5.4, 0.15, 5.4), frame, panel=0.5)
    cbox("CabRoof", (0, 3.0, 0), (5.4, 0.15, 5.4), frame, panel=0.3)
    for sx in (-1, 1):
        for sz in (-1, 1):
            cbox("CabPost", (sx * (h - 0.06), 0, sz * (h - 0.06)), (0.12, 3.0, 0.12), frame)
    if glass:
        for y, col, gl, t in ((0.0, frame, False, 0.08), (1.0, trim, True, 0.035), (2.9, frame, False, 0.08)):
            cbox("CabRail", (0, y, h - 0.06), (5.3, t, t), col, glow=gl)
            for sx in (-1, 1):
                cbox("CabRail", (sx * (h - 0.06), y, 0), (t, t, 5.3), col, glow=gl)
    else:
        cbox("CabWall", (0, 0, h - 0.05), (5.4, 3.0, 0.1), frame, panel=0.35)
        for sx in (-1, 1):
            cbox("CabWall", (sx * (h - 0.05), 0, 0), (0.1, 3.0, 5.2), frame, panel=0.35)
            cbox("CabRail", (sx * (h - 0.16), 1.0, 0), (0.05, 0.05, 5.0), trim, glow=True)
        cbox("CabRail", (0, 1.0, h - 0.16), (5.0, 0.05, 0.05), trim, glow=True)
        cbox("CabPad", (0, 0.4, h - 0.12), (4.6, 1.8, 0.04), DEEP, panel=0.6)
    for sx in (-1, 1):
        cbox("CabPanel", (sx * 1.95, 0, -h + 0.05), (1.5, 3.0, 0.1), frame, panel=0.4)
    cbox("CabHeader", (0, 2.6, -h + 0.05), (2.4, 0.4, 0.1), frame)
    for sz in (-1, 1):
        cbox("CabLight", (0, 2.95, sz * 2.0), (4.4, 0.03, 0.08), trim, glow=True)
    for sx, side in ((-1, "L"), (1, "R")):
        cbox(f"Door{side}", (sx * 0.6, 0, -h + 0.15), (1.2, 2.6, 0.08), ALARM, panel=0.3)
        _shape(cab, f"Door{side}Shape", (sx * 0.6, 1.3, -h + 0.15), (1.2, 2.6, 0.08))
    for i in range(8):
        cbox(f"Pip{i}", (-0.84 + i * 0.24, 2.72, -h + 0.22), (0.16, 0.08, 0.03), frame, glow=True)
    zone_n = S.node("RideZone", "Area3D", parent=cab, props={"transform": xf((0, 1.2, 0))})
    _shape(f"{cab}/{zone_n}", "Shape", (0, 0, 0), (4.6, 2.2, 4.4))
    for i, y in enumerate(floors):
        ln = S.node(f"Landing{i}", "Node3D", parent=el, props={"transform": xf((0, y, -3.25))})
        for sx, side in ((-1, "L"), (1, "R")):
            box(f"{el}/{ln}", f"Leaf{side}", (sx * 0.6, 0, 0), (1.2, 2.6, 0.12), ALARM, panel=0.3, dynamic=True)
    return el


def to_world(origin, yaw, local):
    """Elevator-local (x, y, z) -> world, for landing frames."""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    lx, ly, lz = local
    return (origin[0] + lx * c + lz * s, ly, origin[1] - lx * s + lz * c)


def landing_frame(parent, origin, yaw, y, frame, glow_col, sign_text=None):
    """Posts, a header and a glow strip round a lift's landing doors at storey height y."""
    for sx in (-1, 1):
        p = to_world(origin, yaw, (sx * 2.1, y, -3.25))
        size = (1.8, 3.2, 0.3) if yaw % 180 == 0 else (0.3, 3.2, 1.8)
        box(parent, "LandingPost", p, size, frame, panel=0.4)
    p = to_world(origin, yaw, (0, y + 2.6, -3.25))
    box(parent, "LandingHeader", p, (2.4, 0.6, 0.3) if yaw % 180 == 0 else (0.3, 0.6, 2.4), frame)
    p = to_world(origin, yaw, (0, y + 3.0, -3.42))
    box(parent, "LandingGlow", p, (2.6, 0.06, 0.04) if yaw % 180 == 0 else (0.04, 0.06, 2.6), glow_col, glow=True,
        collide=False)
    if sign_text:
        p = to_world(origin, yaw, (0, y + 3.4, -3.45))
        label(parent, sign_text, p, yaw=(yaw + 180) % 360, size=40, color=glow_col, glow=2.0)


# =======================================================================================
# OUTSIDE: the city (Outside/Far), the Plaza and PRISM (Outside/Near). No collision.
# =======================================================================================
# Far: seen only from high up (the glass lift, the Aurora, the penthouse). Near: the Plaza, the
# entrance canopy and the buildings round the square, also seen through the lobby glass.
FAR = "Outside/" + S.node("Far", "Node3D", parent="Outside")
NEAR = "Outside/" + S.node("Near", "Node3D", parent="Outside")
VIEW = (0.0, -26.0)  # the penthouse
X_ROADS = [-332, -268, -204, -140, -76, 126, 190, 254, 318]
Z_ROADS = [-332, -268, -204, -140, -76, 126, 190, 254, 318]
ROAD_W, WALK = 16.0, 4.0
CITY = (-370, 360)
ZB = (-76, 126, -76, 126)  # the Zenith's own block: both towers and the Plaza


def city_box(parent, pos, size, color, panel=0.25, glow=False, name="Bldg"):
    return box(parent, name, pos, size, color, panel=panel, glow=glow, collide=False)


def city_kit(parent, pos, size, color, style, faces, accent, lit=0.35):
    kit(parent, "Bldg", pos, size, color, style, faces=faces, accent=accent, lit=lit)
    S.nodes[-1] += "\ncollide = false"


def roof_dressing(parent, x, z, sx, sz, h, near):
    c = R.choice(NEON)
    for dx, dz, ex, ez in ((0, sz / 2, sx, 0.15), (0, -sz / 2, sx, 0.15), (sx / 2, 0, 0.15, sz), (-sx / 2, 0, 0.15, sz)):
        box(parent, "RoofEdge", (x + dx, h, z + dz), (ex, 0.15, ez), c, glow=True, collide=False)
    if not near:
        return
    for _ in range(R.randint(1, 3)):
        w, d = R.uniform(2, 5), R.uniform(2, 5)
        px = x + R.uniform(-sx / 2 + w, sx / 2 - w) if sx > 2 * w + 1 else x
        pz = z + R.uniform(-sz / 2 + d, sz / 2 - d) if sz > 2 * d + 1 else z
        city_box(parent, (px, h, pz), (w, R.uniform(1.2, 3.5), d), DEEP, panel=0.5, name="RoofBox")
    roll = R.random()
    if roll < 0.2 and min(sx, sz) > 18:
        r = min(sx, sz) * 0.32
        for k in range(12):
            a = math.radians(k * 30)
            box(parent, "Helipad", (x + r * math.cos(a), h + 0.05, z + r * math.sin(a)), (r * 0.45, 0.06, 0.25),
                PALE, rot=(0, -k * 30 + 90, 0), glow=True, collide=False)
        box(parent, "HeliH", (x, h + 0.05, z), (r * 0.6, 0.06, 0.35), ICE, glow=True, collide=False)
    elif roll < 0.55:
        w = max(sx, sz) * R.uniform(0.35, 0.7)
        sign = (w, R.uniform(2.0, 4.5), 0.2) if sx > sz else (0.2, R.uniform(2.0, 4.5), w)
        box(parent, "RoofSign", (x, h + 1.2, z), sign, R.choice(NEON), glow=True, collide=False)
        box(parent, "RoofSignLeg", (x, h, z), (0.4, 1.2, 0.4), DEEP, collide=False)


def face_bands(parent, x, z, sx, sz, h, toward, count, color):
    dx, dz = toward[0] - x, toward[1] - z
    for f in ("e" if dx > 0 else "w", "s" if dz > 0 else "n"):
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
            box(parent, "Band", pos, size, color if R.random() < 0.75 else R.choice(NEON), glow=True, collide=False)


HERO = [(-110, -150, 168.0), (170, -150, 150.0), (-180, 40, 140.0), (230, 60, 158.0), (40, -230, 190.0)]


def height_for(x, z):
    d = math.hypot(x - VIEW[0], z - VIEW[1])
    for hx, hz, hh in HERO:
        if abs(x - hx) < 16 and abs(z - hz) < 16:
            return hh
    if d < 150:
        return R.uniform(18, 56)
    if d < 260:
        return R.uniform(26, 80)
    return R.uniform(100, 160) if R.random() < 0.12 else R.uniform(30, 90)


def building(x, z, sx, sz, h, color):
    d = math.hypot(x - VIEW[0], z - VIEW[1])
    near = d < 190
    city_box(FAR, (x, 0, z), (sx, h, sz), color, panel=0.22 if d < 260 else 0.1)
    face_bands(FAR, x, z, sx, sz, h, VIEW, (R.randint(2, 4) if h > 40 else R.randint(1, 2)) if d < 260 else 1,
               R.choice(NEON))
    if h < 100 or near:
        roof_dressing(FAR, x, z, sx, sz, h, d < 140 and h < 100)
    if h > 110:
        box(FAR, "Mast", (x, h, z), (0.3, R.uniform(4, 12), 0.3), BLUE, collide=False)
        box(FAR, "Beacon", (x, h + 12.5, z), (0.8, 0.8, 0.8), ALARM, glow=True, collide=False)
        box(FAR, "Crown", (x, h - 1.2, z), (sx + 0.2, 0.3, sz + 0.2), R.choice(NEON), glow=True, collide=False)
    if d < 280 and R.random() < 0.3:
        fx = x + (sx / 2 + 0.6) * (1 if VIEW[0] > x else -1)
        fz = z + (sz / 2 - 1.5) * (1 if VIEW[1] > z else -1)
        hh = min(h * 0.45, 24)
        y = R.uniform(h * 0.25, max(h * 0.25, h - hh - 2))
        box(FAR, "Blade", (fx, y, fz), (0.3, hh, 2.4), R.choice(NEON), glow=True, collide=False)


def fill_block(x0, x1, z0, z1):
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
            t = (cx - CITY[0]) / (CITY[1] - CITY[0])
            col = gradient([hexc("3a5cff"), hexc("7a3aff"), hexc("c03aff")], t)
            building(cx, cz, a1 - a0, b1 - b0, height_for(cx, cz), col)


floor_plane("CityGround", CITY[0] - 60, CITY[1] + 60, CITY[0] - 60, CITY[1] + 60, hexc("ff6fb5"), hexc("1accff"),
            y=-0.05, energy=0.4, paving=1)
reparent_last(FAR)
for xa, xb in zip(X_ROADS, X_ROADS[1:]):
    for za, zb in zip(Z_ROADS, Z_ROADS[1:]):
        if (xa, xb) == (ZB[0], ZB[1]) and (za, zb) == (ZB[2], ZB[3]):
            continue
        bx0, bx1 = xa + ROAD_W / 2, xb - ROAD_W / 2
        bz0, bz1 = za + ROAD_W / 2, zb - ROAD_W / 2
        box(FAR, "Block", ((bx0 + bx1) / 2, 0, (bz0 + bz1) / 2), (bx1 - bx0, 0.15, bz1 - bz0), hexc("2a3a8a"),
            collide=False)
        fill_block(bx0 + WALK, bx1 - WALK, bz0 + WALK, bz1 - WALK)
# Far ring of silhouettes with beacons.
for k in range(60):
    a = 2 * math.pi * k / 60 + R.uniform(-0.02, 0.02)
    r = R.uniform(470, 580)
    x, z = r * math.cos(a), -26 + r * math.sin(a)
    w, d, h = R.uniform(24, 50), R.uniform(24, 50), R.uniform(90, 280)
    col = gradient([hexc("1accff"), hexc("8c4dff"), hexc("ff26d9")], (math.cos(a) + 1) / 2)
    city_box(FAR, (x, 0, z), (w, h, d), col, panel=0.12, name="Far")
    face_bands(FAR, x, z, w, d, h, VIEW, R.randint(1, 3), R.choice(NEON))
    box(FAR, "Beacon", (x, h, z), (1.2, 1.2, 1.2), ALARM, glow=True, collide=False)
# Hologram billboards facing the penthouse.
for (x, y, z, w, hh, yaw, c) in ((-150, 80, -170, 24, 12, 45, CYN), (160, 70, -160, 26, 13, -45, MAG),
                                 (-200, 60, 60, 20, 11, 100, VIO), (200, 90, 90, 24, 12, -110, PINK)):
    box(FAR, "Billboard", (x, y, z), (w, hh, 0.3), c, rot=(0, yaw, 0), glow=True, collide=False)
    box(FAR, "BillboardFrame", (x, y - 0.4, z), (w + 1.0, hh + 0.8, 0.5), DEEP, rot=(0, yaw, 0), collide=False)
roads = []
for x in X_ROADS:
    if x in (ZB[0], ZB[1]):
        roads.append((x, CITY[0], x, ZB[2] - 8))
        roads.append((x, ZB[3] + 8, x, CITY[1]))
        roads.append((x, ZB[2] - 8, x, ZB[3] + 8))
    else:
        roads.append((x, CITY[0], x, CITY[1]))
for z in Z_ROADS:
    roads.append((CITY[0], z, CITY[1], z))
S.node("CityTraffic", "Node3D", parent=FAR, props={
    "script": f'ExtResource("{CITY_TRAFFIC}")',
    "roads": "PackedVector4Array(" + ", ".join(fmt(r) for r in roads) + ")"})

# --- The Zenith block: the Plaza (gold / warm white / cyan, spec 23) -------------------------
PZ0, PZ1 = 6.0, 116.0  # the square's z range (south of the towers)
PX0, PX1 = -64.0, 114.0
floor_plane("PlazaGround", ZB[0], ZB[1], ZB[2], ZB[3], GOLD, WARM_WHITE, y=0.0, paving=1)
reparent_last(NEAR)
sidewalk("CanopyWalk", -30, 30, 0, 6, GOLD, WARM_WHITE, energy=0.45, parent=NEAR)
reparent_last(NEAR)
sidewalk("PrismWalk", 56, 108, 0, 6, PURPLE, PINK, energy=0.45, parent=NEAR)
reparent_last(NEAR)
# Formal paving bands across the square (gold inlays) and the fountain ring.
for x in range(-56, 110, 12):
    box(NEAR, "Inlay", (x, 0.01, (PZ0 + PZ1) / 2), (0.12, 0.012, PZ1 - PZ0), GOLD, glow=True, collide=False,
        thickness=0.006)
FX_, FZ_ = 40.0, 60.0  # fountain ring centre
for k in range(24):
    a0, a1 = math.radians(k * 15), math.radians(k * 15 + 15)
    for r, h, c in ((16.0, 0.7, WARM_WHITE), (13.5, 0.5, GOLD)):
        p = (FX_ + r * math.cos((a0 + a1) / 2), 0, FZ_ + r * math.sin((a0 + a1) / 2))
        box(NEAR, "FountainRim", p, (2 * r * math.sin(math.radians(7.5)) + 0.05, h, 0.6), c,
            rot=(0, -math.degrees((a0 + a1) / 2) + 90, 0), collide=False)
        box(NEAR, "FountainRimGlow", (p[0], h + 0.01, p[2]), (2 * r * math.sin(math.radians(7.5)) + 0.05, 0.05, 0.12),
            c, rot=(0, -math.degrees((a0 + a1) / 2) + 90, 0), glow=True, collide=False)
box(NEAR, "FountainWater", (FX_, 0.35, FZ_), (26.5, 0.02, 26.5), CYAN, rot=(0, 0, 0), collide=False, panel=0.0)
for k in range(16):
    a = math.radians(k * 22.5)
    box(NEAR, "Jet", (FX_ + 11 * math.cos(a), 0.4, FZ_ + 11 * math.sin(a)), (0.08, 3.5, 0.08), CYAN, glow=True,
        collide=False)
for k in range(8):
    a = math.radians(k * 45)
    box(NEAR, "JetTall", (FX_ + 4 * math.cos(a), 0.4, FZ_ + 4 * math.sin(a)), (0.1, 7.0, 0.1), WARM_WHITE, glow=True,
        collide=False)
prop(NEAR, "lobby_sculpture", (FX_, 0.3, FZ_), color=GOLD, glow=WARM_WHITE, scale=1.8)
omni(NEAR, (FX_, 6, FZ_), WARM_WHITE, 2.0, 22)
# The sign tower: a tall pylon of stacked signs at the square's south-west.
STX, STZ = 2.0, 96.0
box(NEAR, "SignTower", (STX, 0, STZ), (3.0, 34, 3.0), GOLD, panel=0.4, collide=False)
for y, txt, c in ((30, "ZENITH", WARM_WHITE), (24, "PRISM", PINK), (18, "SILVA HOLDINGS", GOLD), (12, "THE PLAZA", CYAN)):
    for yaw, off in ((0, (0, 0, 1.6)), (180, (0, 0, -1.6))):
        box(NEAR, "TowerPanel", (STX + off[0], y - 0.4, STZ + off[2]), (6.5, 2.6, 0.2), DEEP, collide=False)
        label(NEAR, txt, (STX + off[0], y + 0.9, STZ + off[2] * 1.07), yaw=yaw, size=180, px=0.012, color=c, glow=2.4)
box(NEAR, "SignTowerCrown", (STX, 34, STZ), (3.4, 0.4, 3.4), WARM_WHITE, glow=True, collide=False)
# Lamp posts (gold) round the square and down the promenade; key lights every other one.
lamp_i = 0
for x in range(-54, 112, 18):
    for z in (12.0, 108.0):
        prop(NEAR, "lamp_post", (x, 0, z), rot=(0, FACE_S if z < 50 else FACE_N, 0), color=hexc("8a7a5a"),
             glow=GOLD, collide=False, scale=1.2)
        if lamp_i % 2 == 0:
            omni(NEAR, (x, 5.5, z + (1.2 if z < 50 else -1.2)), GOLD, 1.5, 14)
        lamp_i += 1
for z in (30.0, 48.0, 72.0, 90.0):
    for x in (-50.0, 104.0):
        prop(NEAR, "lamp_post", (x, 0, z), rot=(0, FACE_E if x < 0 else FACE_W, 0), color=hexc("8a7a5a"), glow=GOLD,
             collide=False, scale=1.2)
# Planters and benches in rows; the entrance canopy steps and bollards.
for x in range(-46, 104, 10):
    if abs(x - FX_) < 18:
        continue
    for z in (26.0, 94.0):
        prop(NEAR, "planter", (x, 0, z), color=GOLD, collide=False)
        prop(NEAR, "bench", (x + 3.5, 0, z), rot=(0, FACE_S if z < 50 else FACE_N, 0), color=WARM_WHITE, collide=False)
for x in range(-24, 25, 3):
    if abs(x) > 4:
        prop(NEAR, "bollard", (x, 0, 7.5), color=GOLD, collide=False)
# The entrance canopy over the doors (seen from the lobby and from above).
box(NEAR, "Canopy", (0, 5.2, 4.0), (16, 0.5, 8.0), WARM_WHITE, panel=0.4, collide=False)
box(NEAR, "CanopyEdge", (0, 5.15, 8.0), (16.1, 0.08, 0.08), GOLD, glow=True, collide=False)
for sx in (-1, 1):
    box(NEAR, "CanopyPost", (sx * 7.5, 0, 7.6), (0.3, 5.2, 0.3), GOLD, collide=False)
label(NEAR, "THE  ZENITH", (0, 5.85, 8.06), size=150, px=0.01, color=WARM_WHITE, glow=2.6)
for k in range(5):
    box(NEAR, "CanopyLight", (-6 + k * 3, 5.0, 4.0), (0.6, 0.05, 0.6), WARM_WHITE, glow=True, collide=False)
omni(NEAR, (0, 4.4, 4.5), WARM_WHITE, 1.4, 10)
# The plaza fight spilled in: a burning car, a security van slewed across the steps, debris,
# blinking security lights. (Behind Rhett at the start; seen from the lobby glass.)
vehicle(NEAR, "family_car_wrecked", (-9.5, 0.0, 14.0), (0, 62, 0), GOLD)
fire(NEAR, (-9.5, 0.9, 14.0), energy=2.4, rng_=11, radius=0.6)
smoke(NEAR, (-9.0, 2.0, 14.5), 0.8)
prop(NEAR, "van", (11.0, 0, 15.5), rot=(0, -28, 0), color=PLAZA_RED, glow=ALARM, collide=False)
for i, (x, z) in enumerate(((13.0, 11.0), (-14.0, 20.0))):
    S.node(f"Beacon{i}", "Node3D", parent=NEAR, props={"transform": xf((x, 2.4, z)), "script": f'ExtResource("{BEACON}")'},
           groups=["dynamic"])
    box(f"{NEAR}/Beacon{i}", "Red", (-0.3, 0, 0), (0.45, 0.18, 0.3), ALARM, glow=True, collide=False, dynamic=True)
    box(f"{NEAR}/Beacon{i}", "Blue", (0.3, 0, 0), (0.45, 0.18, 0.3), BLUE, glow=True, collide=False, dynamic=True)
for _ in range(26):
    x, z = R.uniform(-20, 22), R.uniform(8, 30)
    box(NEAR, "Debris", (x, 0, z), (R.uniform(0.2, 0.9), R.uniform(0.05, 0.25), R.uniform(0.2, 0.7)),
        R.choice([GOLD, WARM_WHITE, PALE]), rot=(0, R.uniform(0, 180), 0), collide=False)
fire(NEAR, (22.0, 0.2, 24.0), energy=1.8, rng_=9, radius=0.35)
prop(NEAR, "jersey_barrier", (-4.5, 0, 11.0), rot=(0, 12, 0), color=PLAZA_RED, collide=False)
prop(NEAR, "jersey_barrier", (4.0, 0, 11.5), rot=(0, -8, 0), color=PLAZA_RED, collide=False)
# Buildings round the square: west and east rows, the south side (where the market gate is).
for (x0, x1, z0, z1, faces) in ((-76, -64, -60, 116, PX), (114, 126, -60, 116, NX)):
    z = z0
    while z < z1:
        ln = min(R.uniform(16, 26), z1 - z)
        h = R.uniform(22, 48)
        cx, cz = (x0 + x1) / 2, z + ln / 2
        col = gradient([hexc("6a3dff"), hexc("ffb03a"), hexc("3d7bff")], R.random())
        if False:
            pass
        else:
            city_box(NEAR, (cx, 0, cz), (x1 - x0, h, ln - 0.6), col, panel=0.3)
            face_bands(NEAR, cx, cz, x1 - x0, ln - 0.6, h, (40.0, 60.0), R.randint(2, 4), GOLD)
        roof_dressing(NEAR, cx, cz, x1 - x0, ln - 0.6, h, True)
        z += ln
x = -76.0
while x < 126:
    ln = min(R.uniform(16, 28), 126 - x)
    if not (30 < x + ln / 2 < 50):  # the gate to the Night Market
        h = R.uniform(18, 40)
        city_box(NEAR, (x + ln / 2, 0, 121), (ln - 0.6, h, 10), gradient([hexc("ff4fa3"), hexc("ffb13b"),
                 hexc("8c4dff")], R.random()), panel=0.3)
        face_bands(NEAR, x + ln / 2, 121, ln - 0.6, 10, h, (40.0, 0.0), R.randint(2, 4), PINK)
        roof_dressing(NEAR, x + ln / 2, 121, ln - 0.6, 10, h, True)
    x += ln
box(NEAR, "MarketGate", (40, 0, 118), (12, 9, 1.0), GOLD, panel=0.3, collide=False)
label(NEAR, "NIGHT MARKET", (40, 7.6, 118.6), size=110, px=0.01, color=PINK, glow=2.4)
# Paving rings round the fountain and a promenade of light strips to the hotel doors.
for r in (22.0, 30.0):
    for k in range(32):
        a = math.radians(k * 11.25 + 5.6)
        box(NEAR, "PavingRing", (FX_ + r * math.cos(a), 0.012, FZ_ + r * math.sin(a)),
            (2 * r * math.sin(math.radians(5.6)), 0.01, 0.1), GOLD, rot=(0, -k * 11.25 - 5.6 + 90, 0), glow=True,
            collide=False, thickness=0.004)
for x in (-2.5, 2.5):
    box(NEAR, "Promenade", (x, 0.012, 22.0), (0.12, 0.01, 30.0), WARM_WHITE, glow=True, collide=False, thickness=0.004)
for (x, z, c) in ((-40, 40, GOLD), (90, 40, CYAN), (-40, 84, WARM_WHITE), (90, 84, GOLD), (10, 60, GOLD),
                  (70, 60, GOLD), (40, 90, WARM_WHITE), (40, 30, WARM_WHITE)):
    omni(NEAR, (x, 6, z), c, 1.3, 16)

# --- PRISM (Tower B, east) and the sky bridge ------------------------------------------------
PB = (60.0, 104.0, -52.0, 0.0)
PCX, PCZ = (PB[0] + PB[1]) / 2, (PB[2] + PB[3]) / 2
PH_TOP = 150.0
# PRISM's body: a dark glass slab with vertical light fins and lit floor bands (a kit facade this
# size cost ~1 ms from the penthouse); the club levels above carry the detail.
city_box(NEAR, (PCX, 0, PCZ), (PB[1] - PB[0], 118.0, PB[3] - PB[2]), hexc("5a2aa0"), panel=0.35, name="PrismBody")
for k in range(10):
    x = PB[0] + 2.2 + k * (PB[1] - PB[0] - 4.4) / 9
    box(NEAR, "PrismFin", (x, 6.0, PB[3] + 0.15), (0.12, 110.0, 0.12), [PURPLE, PINK][k % 2], glow=True, collide=False)
for k in range(9):
    z = PB[2] + 2.5 + k * (PB[3] - PB[2] - 5.0) / 8
    box(NEAR, "PrismFin", (PB[0] - 0.15, 6.0, z), (0.12, 110.0, 0.12), [PURPLE, PINK][k % 2], glow=True, collide=False)
face_bands(NEAR, PCX, PCZ, PB[1] - PB[0], PB[3] - PB[2], 112.0, (0.0, -26.0), 10, PURPLE)
# The club levels (118..150): dark glass, laser fins, PRISM lettering, the roof lounge and helipad.
box(NEAR, "ClubBody", (PCX, 118, PCZ), (PB[1] - PB[0] - 1, PH_TOP - 118, PB[3] - PB[2] - 1), PURPLE, panel=0.18,
    collide=False)
for y in (122, 126, 130, 134, 138, 142, 146):
    c = [PURPLE, PINK, GREEN][(y // 4) % 3]
    box(NEAR, "ClubBand", (PCX, y, PB[3] - 0.4), (PB[1] - PB[0], 0.25, 0.12), c, glow=True, collide=False)
    box(NEAR, "ClubBand", (PB[0] + 0.4, y, PCZ), (0.12, 0.25, PB[3] - PB[2]), c, glow=True, collide=False)
for k in range(9):
    x = PB[0] + 4 + k * 4.5
    box(NEAR, "LaserFin", (x, 118, PB[3] + 0.3), (0.12, 32, 0.12), [PINK, GREEN, PURPLE][k % 3], glow=True,
        collide=False)
label(NEAR, "PRISM", (PCX, 140, PB[3] + 0.5), size=220, px=0.06, color=PINK, glow=3.0)
label(NEAR, "PRISM", (PB[0] - 0.5, 140, PCZ), yaw=-90, size=220, px=0.06, color=GREEN, glow=3.0)
box(NEAR, "ClubRoof", (PCX, PH_TOP, PCZ), (PB[1] - PB[0] + 0.4, 0.5, PB[3] - PB[2] + 0.4), PURPLE, panel=0.3,
    collide=False)
for k in range(12):
    a = math.radians(k * 30)
    box(NEAR, "Helipad", (PCX + 8 + 7 * math.cos(a), PH_TOP + 0.55, PCZ - 8 + 7 * math.sin(a)), (3.2, 0.06, 0.25),
        GREEN, rot=(0, -k * 30 + 90, 0), glow=True, collide=False)
vehicle(NEAR, "helicopter", (PCX + 8, PH_TOP + 0.55, PCZ - 8), (0, 30, 0), GARETT)
for sx in (-1, 1):
    box(NEAR, "RoofBeam", (PCX + sx * 12, PH_TOP + 0.5, PCZ + 10), (0.3, 18, 0.3), PINK, glow=True, collide=False,
        rot=(0, 0, sx * 12))
omni(NEAR, (PB[0] - 3, 132, -18), PINK, 2.0, 18)
# The sky bridge at y 120 from the penthouse's east wall (x 28) to PRISM's west face (x 60).
BY, BZ0, BZ1 = Y_PH, -24.0, -16.0
BX0, BX1 = 28.0, PB[0]
for k in range(9):
    x = BX0 + 1.5 + k * (BX1 - BX0 - 3) / 8
    for z, ry in ((BZ0, 0), (BZ1, 0)):
        box(NEAR, "BridgeRib", (x, BY, z), (0.18, 4.2, 0.18), PALE, collide=False)
    box(NEAR, "BridgeArch", (x, BY + 4.2, (BZ0 + BZ1) / 2), (0.18, 0.18, BZ1 - BZ0 + 0.2), PALE, collide=False)
    box(NEAR, "BridgeRibGlow", (x, BY + 4.1, (BZ0 + BZ1) / 2), (0.06, 0.06, BZ1 - BZ0 - 0.4), ICE, glow=True,
        collide=False)
box(NEAR, "BridgeDeck", ((BX0 + BX1) / 2, BY - 0.4, (BZ0 + BZ1) / 2), (BX1 - BX0, 0.4, BZ1 - BZ0), DEEP, panel=0.0,
    collide=False)
box(NEAR, "BridgeUnder", ((BX0 + BX1) / 2, BY - 1.6, (BZ0 + BZ1) / 2), (BX1 - BX0, 1.2, 2.0), BLUE, panel=0.0,
    collide=False)
for z in (BZ0 + 0.3, BZ1 - 0.3):
    box(NEAR, "BridgeEdge", ((BX0 + BX1) / 2, BY + 0.02, z), (BX1 - BX0, 0.05, 0.05), ICE, glow=True, collide=False)
    box(NEAR, "BridgeRail", ((BX0 + BX1) / 2, BY + 1.1, z), (BX1 - BX0, 0.05, 0.05), PALE, collide=False)
box(NEAR, "BridgeRunner", ((BX0 + BX1) / 2, BY + 0.02, (BZ0 + BZ1) / 2), (BX1 - BX0, 0.02, 0.08), PINK, glow=True,
    collide=False)
box(NEAR, "BridgeFarDoor", (BX1 - 0.3, BY, (BZ0 + BZ1) / 2), (0.3, 3.4, 4.0), PINK, panel=0.4, collide=False)
omni(NEAR, ((BX0 + BX1) / 2, BY + 3.0, (BZ0 + BZ1) / 2), ICE, 0.9, 14)
omni(NEAR, (BX1 - 3, BY + 2.4, (BZ0 + BZ1) / 2), PINK, 1.2, 9)


# =======================================================================================
# TOWER A: the exterior seen from the glass lift (culled except near the south facade)
# =======================================================================================
TS = level("TowerShell")
kit(TS, "TowerLow", (0, 14, -26), (56, Y_AURORA - 14, 52), hexc("4a3a9a"), "tower", faces=PZ | PX | NX, accent=LILAC,
    lit=0.35, roof=False, clear=(-23.5, -16.5, 200))
S.nodes[-1] += "\ncollide = false"
kit(TS, "TowerHigh", (0, Y_AURORA + 7, -26), (56, Y_PH - Y_AURORA - 7, 52), hexc("4a3a9a"), "tower",
    faces=PZ | PX | NX, accent=LILAC, lit=0.35, roof=False, clear=(-23.5, -16.5, 200))
S.nodes[-1] += "\ncollide = false"
for y in (14.0, Y_AURORA, Y_AURORA + 7, Y_PH):
    box(TS, "FloorBand", (0, y, 0.05), (56.2, 0.12, 0.12), LILAC, glow=True, collide=False)
for x in (-28.05, 28.05):
    box(TS, "CornerFin", (x, 14, 0.05), (0.15, Y_PH - 14, 0.15), VIOLET, glow=True, collide=False)
# The glass lift's open shaft: four rails up the facade, cross ties, lights every 3 m.
GSH = Y_AURORA + 6.0
for x in (GL[0] - 3.25, GL[0] + 3.25):
    for z in (GL[1] - 3.0, GL[1] + 3.0):
        box(TS, "LiftRail", (x, 14, z), (0.3, GSH - 14, 0.3), PALE, panel=0.4, collide=False)
for y in range(18, int(GSH), 3):
    for x in (GL[0] - 3.25, GL[0] + 3.25):
        box(TS, "RailLight", (x, y, GL[1] + 3.0), (0.4, 0.06, 0.4), ICE if y % 12 else VIOLET, glow=True,
            collide=False)
for y in range(20, int(GSH), 12):
    box(TS, "RailTie", (GL[0], y, GL[1] + 3.0), (6.5, 0.16, 0.16), PALE, collide=False)
box(TS, "ShaftCap", (GL[0], GSH, GL[1]), (7.2, 0.4, 6.6), PALE, panel=0.4, collide=False)
box(TS, "ShaftCapGlow", (GL[0], GSH - 0.05, GL[1]), (7.3, 0.06, 6.7), VIOLET, glow=True, collide=False)
box(TS, "ShaftFoot", (GL[0], 13.6, GL[1]), (7.2, 0.4, 6.6), PALE, panel=0.4, collide=False)

# =======================================================================================
# LOBBY (y 0): start just inside the doors; the lobby is held
# =======================================================================================
L0 = level("Lobby")
ifloor(L0, "LobbyFloor", -22, 22, -30, 0, VIOLET, BLUE, kind="lobby", energy=0.45, cell=3.0)
room(L0, -22, 22, -30, 0, 14.0, VIOLET, door=[("n", 15, 18)], glass="s", glass_color=PALE, spacing=4.0, accent=LILAC)
# Entrance portal behind Rhett: glass doors (closed now), a bright head, the doormat.
for sx in (-1, 1):
    box(L0, "PortalPost", (sx * 3.4, 0, -0.6), (0.4, 4.0, 0.6), PALE, panel=0.4)
    for x in (sx * 0.06, sx * 3.1):
        box(L0, "EntryDoorEdge", (x, 0, -0.45), (0.06, 3.4, 0.06), ICE, collide=False)
    box(L0, "EntryDoorPull", (sx * 0.4, 0.9, -0.5), (0.04, 1.4, 0.04), PALE, glow=True, collide=False)
box(L0, "PortalHead", (0, 4.0, -0.6), (7.2, 0.5, 0.6), PALE, panel=0.4)
box(L0, "PortalGlow", (0, 3.95, -0.95), (6.6, 0.06, 0.06), VIOLET, glow=True, collide=False)
box(L0, "EntryMat", (0, 0, -2.4), (5.0, 0.02, 2.6), DEEP, collide=False)
for sx in (-1.6, 1.6):
    box(L0, "Runner", (sx, 0.005, -8.0), (0.05, 0.01, 9.0), tuple(c * 0.45 for c in LILAC), glow=True, collide=False)
# The fountain under the grand chandelier: the room's centre and its best cover.
prop(L0, "lobby_fountain", (0, 0, -15.0), color=PALE, glow=ICE)
omni(L0, (0, 2.0, -15.0), ICE, 0.8, 6)
prop(L0, "chandelier", (0, 14.0, -15.0), color=PALE, glow=CHAMPAGNE, scale=2.2)
omni(L0, (0, 8.8, -15.0), CHAMPAGNE, 1.6, 17)
for x, z in ((-12, -7), (12, -7), (-12, -21), (12, -21)):
    prop(L0, "chandelier", (x, 14.0, z), color=PALE, glow=CHAMPAGNE, scale=1.4)
for x, z in ((-12, -7), (12, -7)):
    omni(L0, (x, 10.0, z), CHAMPAGNE, 1.0, 13)
# Reception (east): a long counter, the onyx feature wall, key cabinet, the brand.
for z in (-11.0, -15.1):
    prop(L0, "reception_desk", (16.5, 0, z), rot=(0, 90, 0), color=PALE, glow=VIOLET)
box(L0, "FeatureWall", (21.3, 0, -13.0), (0.3, 7.5, 12.0), VIOLET, panel=0.3)
for k in range(7):
    box(L0, "OnyxVein", (21.1, 0.6 + k * 0.95, -13.0), (0.04, 0.05, 11.4), LILAC if k % 2 else PALE, glow=True,
        collide=False, rot=(R.uniform(-3, 3), 0, 0))
label(L0, "THE  ZENITH", (21.05, 6.0, -13.0), yaw=-90, size=150, px=0.01, color=PALE, glow=2.6)
label(L0, "RECEPTION  .  CONCIERGE", (21.05, 3.0, -13.0), yaw=-90, size=44, px=0.008, color=LILAC, glow=2.0)
for z in (-8.0, -18.0):
    prop(L0, "filing_cabinet", (20.6, 0, z), rot=(0, 90, 0), color=BLUE)
spot(L0, (12.5, 8.0, -13.0), (-55, -90, 0), CHAMPAGNE, 1.6, 12, 30)
prop(L0, "concierge_podium", (-6.0, 0, -5.0), rot=(0, 180, 0), color=PALE, glow=CHAMPAGNE)
# Lounge (west): sofas round low tables, floor lamps, the piano bar.
for cz in (-8.5, -19.0):
    prop(L0, "sofa", (-18.5, 0, cz), rot=(0, -90, 0), color=LILAC)
    prop(L0, "sofa", (-13.0, 0, cz), rot=(0, 90, 0), color=LILAC)
    prop(L0, "coffee_table", (-15.75, 0, cz), rot=(0, 90, 0), color=PALE)
    prop(L0, "armchair", (-15.75, 0, cz - 2.2), rot=(0, 0, 0), color=PALE)
    prop(L0, "floor_lamp", (-20.6, 0, cz + 1.8), rot=(0, -90, 0), color=PALE, glow=CHAMPAGNE)
    omni(L0, (-19.7, 1.9, cz + 1.8), CHAMPAGNE, 0.7, 6)
prop(L0, "grand_piano", (-16.5, 0, -25.0), rot=(0, -60, 0), color=PALE, glow=LILAC)
prop(L0, "bar_stool", (-15.4, 0, -23.6), color=PALE, collide=False)
omni(L0, (-16.5, 3.0, -25.0), LILAC, 0.8, 7)
for x in (-21.0, 21.0):
    for z in (-2.0, -28.5):
        prop(L0, "planter", (x * 0.97, 0, z), color=LILAC)
# The lift bank, shut down by security: four gold-framed doors, red pips, a lockdown board.
for i, x in enumerate((-9.0, -3.0, 3.0, 9.0)):
    for sx in (-1, 1):
        box(L0, "LiftJamb", (x + sx * 1.35, 0, -29.45), (0.25, 3.4, 0.2), PALE, collide=False)
        box(L0, "LiftLeaf", (x + sx * 0.6, 0, -29.4), (1.18, 3.1, 0.08), ALARM, panel=0.35, collide=False)
    box(L0, "LiftHead", (x, 3.4, -29.45), (2.95, 0.3, 0.2), PALE, collide=False)
    for k in range(6):
        box(L0, "LiftPip", (x - 0.6 + k * 0.24, 3.55, -29.3), (0.16, 0.08, 0.03), ALARM if k == 0 else DEEP,
            glow=k == 0, collide=False)
    box(L0, "CallPanel", (x + 1.75, 1.2, -29.4), (0.18, 0.3, 0.05), ALARM, glow=True, collide=False)
label(L0, "GUEST LIFTS SUSPENDED  -  SECURITY LOCKDOWN", (0, 4.3, -29.3), size=44, px=0.007, color=ALARM, glow=2.2)
omni(L0, (0, 3.0, -27.0), ALARM, 0.8, 8)
# Silva's checkpoint before the lifts: scanner, turnstiles, barriers of luggage carts and sofas.
prop(L0, "security_scanner", (0, 0, -24.0), color=PALE, glow=AMBER)
for x in (-2.4, 2.4):
    prop(L0, "turnstile", (x, 0, -24.0), color=PALE, glow=AMBER)
for x, yaw in ((-6.5, 20), (6.0, -15)):
    prop(L0, "luggage_cart", (x, 0, -22.5), rot=(0, yaw, 0), color=GOLD)
prop(L0, "sofa", (-9.0, 0, -11.0), rot=(84, 30, 0), color=LILAC)  # knocked onto its back for cover
prop(L0, "armchair", (7.5, 0, -9.0), rot=(0, 140, 0), color=PALE)
prop(L0, "luggage_cart", (5.5, 0, -4.5), rot=(0, 70, 0), color=GOLD)
for x in (-4.5, 4.5):
    prop(L0, "stanchion", (x - 0.8, 0, -7.0), color=GOLD)
# Mezzanine gallery along the north wall (y 5.5), glass balustrade, the west stair up to it.
MZ = 5.5
box(L0, "Mezzanine", (0, MZ - 0.3, -27.5), (43.0, 0.3, 5.0), VIOLET, panel=0.4, surface="tile")
box(L0, "MezzGlass", (2.5, MZ, -25.0), (38.0, 1.0, 0.05), ICE, thickness=0.006)
box(L0, "MezzRail", (2.5, MZ + 1.0, -25.0), (38.0, 0.06, 0.06), PALE, collide=False)
box(L0, "MezzUnderglow", (0, MZ - 0.32, -25.05), (43.0, 0.05, 0.05), VIOLET, glow=True, collide=False)
stairs(L0, -21.5, -19.0, -12.0, -25.0, 0.0, MZ, PALE)
box(L0, "StairRail", (-18.95, 0.9, -18.5), (0.05, 0.05, 13.5), LILAC, glow=True, collide=False,
    rot=(math.degrees(math.atan2(MZ, 13.0)), 0, 0))
for x in (-16, -8, 0, 8, 16):
    box(L0, "MezzColumn", (x, 0, -25.2), (0.6, MZ - 0.3, 0.6), PALE, panel=0.5)
for x in (-14.0, -6.0, 6.0, 14.0):
    frame_art(L0, (x, MZ + 1.0, -29.45), 0, 2.4, 1.6, LILAC, PALE)
    sconce(L0, (x + 1.8, MZ + 1.6, -29.48), 0, light=(x in (-6.0, 6.0)), energy=0.5)
# Columns with lit bands, banners, the event board.
for x in (-10.0, 10.0):
    for z in (-5.5,):
        box(L0, "Column", (x, 0, z), (1.1, 14, 1.1), PALE, panel=0.5)
        for y in (0.3, 13.4):
            box(L0, "ColumnBand", (x, y, z), (1.16, 0.08, 1.16), VIOLET, glow=True, collide=False)
for z, c in ((-6.0, VIOLET), (-14.0, BLUE), (-22.0, VIOLET)):
    box(L0, "Banner", (-21.45, 7.5, z), (0.05, 5.0, 1.8), c, glow=True, collide=False)
box(L0, "EventBoard", (8.0, 0, -2.0), (1.4, 2.0, 0.1), PALE, panel=0.0)
label(L0, "SILVA HOLDINGS\\nPRIVATE GALA\\nTHE AURORA  .  LEVEL 28", (8.0, 1.5, -1.94), size=36, px=0.006,
      color=GOLD, glow=1.6)
# Upper walls: tall light fins between the banners, a frieze under the ceiling.
for sx in (-1, 1):
    for z in (-3.0, -10.0, -18.0, -26.0):
        box(L0, "WallFin", (sx * 21.42, 6.2, z), (0.08, 6.8, 0.12), LILAC if z % 2 else PALE, glow=True, collide=False)
    box(L0, "Frieze", (sx * 21.43, 12.9, -15.0), (0.06, 0.08, 29.0), VIOLET, glow=True, collide=False)
for x in range(-20, 21, 5):
    box(L0, "NorthFin", (x, 7.2, -29.44), (0.08, 5.0, 0.08), LILAC, glow=True, collide=False)
box(L0, "NorthFrieze", (0, 12.9, -29.44), (43.0, 0.08, 0.06), VIOLET, glow=True, collide=False)
label(L0, "THE  ZENITH", (0, 10.2, -29.42), size=200, px=0.012, color=PALE, glow=2.2)
prop(L0, "linear_pendant", (-15.75, 14.0, -13.75), rot=(0, 0, 0), color=PALE, glow=CHAMPAGNE, scale=1.6)
omni(L0, (0, 6.0, -4.0), LILAC, 0.8, 12)

# --- Back of house (y 0): staff corridor to the service lift -----------------------------
BH = L0
ifloor(BH, "ServiceFloor", 12, 22, -44, -30, BLUE, DEEP, kind="service", energy=0.4, surface="concrete")
shell(BH, 12, 22, -44, -30, 4.5, BLUE, door=[("s", 15, 18), ("n", SL[0] - 1.2, SL[0] + 1.2)], accent=LILAC)
label(BH, "STAFF ONLY", (16.5, 3.5, -29.45), size=40, color=PALE, glow=1.6)  # lobby side
for z in (-33.5, -36.0, -38.5):
    prop(BH, "locker_bank", (12.55, 0, z), rot=(0, -90, 0), color=BLUE, glow=LILAC)
prop(BH, "housekeeping_cart", (19.8, 0, -34.0), rot=(0, 90, 0), color=PALE)
prop(BH, "housekeeping_cart", (14.9, 0, -41.8), rot=(0, 10, 0), color=PALE)
prop(BH, "bookshelf", (21.6, 0, -38.5), rot=(0, 90, 0), color=BLUE, glow=PALE)
prop(BH, "trash_bags", (20.6, 0, -42.6), color=LILAC, collide=False)
prop(BH, "cardboard_boxes", (13.3, 0, -42.8), color=BLUE)
box(BH, "NoticeBoard", (21.46, 1.3, -32.0), (0.05, 1.0, 1.6), PALE, collide=False)
for k in range(5):
    box(BH, "Notice", (21.42, 1.0 + (k % 2) * 0.4, -32.6 + k * 0.3), (0.02, 0.3, 0.22), [PALE, LILAC, AMBER][k % 3],
        glow=True, collide=False)
label(BH, "SERVICE LIFT", (SL[0], 3.6, -43.7), size=40, color=LILAC, glow=1.8)
flicker_tube(BH, "BuzzTube", (17.0, 4.3, -36.0), (2.0, 0.06, 0.08), PALE, (0, -0.7, 0), 0.9, 8, "buzz")
omni(BH, (17.0, 3.2, -41.0), LILAC, 0.6, 6)

# --- The service lift (0 -> 36): open from the start, behind the staff door ------------------
lift("ServiceLift", SL[0], SL[1], 180, [0.0, Y_GUEST], BLUE, LILAC, glass=True, locked=False,
     ride_lines=["RADIO|Service lift's moving! He's in the service lift!",
                 "SECURITY|Cut it! Cut the power at twelve!"])
SS = level("ServiceShaft")
for x, w in ((SL[0] - 3.0, 0.3), (SL[0] + 3.0, 0.3)):
    box(SS, "ShaftWall", (x, 0, SL[1]), (w, Y_GUEST + 4, 6.4), DEEP, panel=0.0, collide=False)
box(SS, "ShaftWall", (SL[0], 0, SL[1] - 3.0), (6.3, Y_GUEST + 4, 0.3), DEEP, panel=0.0, collide=False)
for y0, y1 in ((3.2, Y_GUEST), (Y_GUEST + 3.2, Y_GUEST + 4.0)):
    box(SS, "ShaftFront", (SL[0], y0, SL[1] + 2.95), (6.3, y1 - y0, 0.3), DEEP, panel=0.0, collide=False)
for y in range(3, int(Y_GUEST), 3):
    for x in (SL[0] - 2.8, SL[0] + 2.8):
        box(SS, "ShaftLight", (x, y, SL[1]), (0.06, 0.06, 4.0), BLUE if y % 12 else LILAC, glow=True, collide=False)
    if y % 9 == 0:
        label(SS, f"{y // 3}", (SL[0], y + 1.2, SL[1] - 2.8), yaw=0, size=90, color=LILAC, glow=1.4)
landing_frame(BH, SL, 180, 0.0, BLUE, LILAC)


# =======================================================================================
# FLOOR 12 (y 36): the guest floor. Corridor A runs west, corridor B south to the glass lift.
# =======================================================================================
GF = level("GuestFloor")
Y = Y_GUEST
CARPET_A, CARPET_B = hexc("6a3ad0"), hexc("3d5bd0")
slab(GF, "GuestSlab", -28, 22, -44.5, 0, Y)
slab(GF, "GuestSlabN", -28, 14, -52, -44.5, Y)
ifloor(GF, "LiftLobby12", 12, 22, -44, -38, BLUE, LILAC, kind="lobby", y=Y, cell=2.0, energy=0.45)
ifloor(GF, "CorridorA", -22, 22, -38, -34, CARPET_A, LILAC, kind="hex", y=Y, energy=0.4, surface="wood", cell=0.9)
ifloor(GF, "CorridorB", -22, -18, -34, -6, CARPET_A, LILAC, kind="hex", y=Y, energy=0.4, surface="wood", cell=0.9)
ifloor(GF, "GlassLobby12", -26, -14, -6, 0, BLUE, PALE, kind="lobby", y=Y, cell=2.0, energy=0.45)
CH = 3.4  # corridor height
shell(GF, 12, 22, -44, -38, 4.0, BLUE, door=[("n", SL[0] - 1.2, SL[0] + 1.2), ("s", 12.5, 21.5)], y0=Y, accent=LILAC)
shell(GF, -22, 22, -38, -34, CH, VIOLET,
      door=[("n", 12.5, 21.5), ("n", -9.0, -7.4), ("s", -21.5, -18.5), ("s", 6.6, 8.2)], y0=Y, accent=LILAC)
shell(GF, -22, -18, -34, -6, CH, VIOLET, door=[("n", -21.5, -18.5), ("s", -21.5, -18.5)], y0=Y, accent=LILAC)
room(GF, -26, -14, -6, 0, 4.0, BLUE, door=[("n", -21.5, -18.5)], glass="s", glass_color=PALE, y0=Y, accent=LILAC,
     spacing=3.0, gaps={"s": [(GL[0] - 1.25, GL[0] + 1.25)]})
landing_frame(GF, GL, 0, Y, PALE, VIOLET, "THE AURORA  28")
landing_frame(GF, SL, 180, Y, BLUE, LILAC)
label(GF, "12", (17.0, Y + 2.6, -38.3), yaw=180, size=120, color=PALE, glow=1.8)
label(GF, "1201 - 1212   <", (16.0, Y + 2.2, -34.6), yaw=180, size=40, color=LILAC, glow=1.6)
label(GF, "SCENIC LIFT   v", (-18.6, Y + 2.4, -30.0), yaw=90, size=40, color=LILAC, glow=1.6)
# Carpet runner borders down both corridors.
for z in (-37.2, -34.8):
    box(GF, "RunnerEdge", (0, Y + 0.012, z), (43.0, 0.01, 0.05), VIOLET, glow=True, collide=False, thickness=0.004)
for x in (-21.2, -18.8):
    box(GF, "RunnerEdge", (x, Y + 0.012, -20.0), (0.05, 0.01, 27.5), VIOLET, glow=True, collide=False,
        thickness=0.004)


def room_door(parent, pos, yaw, number, y=Y):
    """A closed guest-room door on a corridor wall: leaf, frame, number plate, keycard light."""
    rad = math.radians(yaw)
    fx, fz = -math.sin(rad), -math.cos(rad)  # the door's outward normal (local -Z)
    box(parent, "RoomDoor", (pos[0] - fx * 0.02, y, pos[2] - fz * 0.02), (1.1, 2.4, 0.06), DEEP, rot=(0, yaw, 0),
        panel=0.4, collide=False)
    for s_ in (-1, 1):
        ox, oz = math.cos(rad) * s_ * 0.62, -math.sin(rad) * s_ * 0.62
        box(parent, "RoomJamb", (pos[0] + ox, y, pos[2] + oz), (0.1, 2.5, 0.12), PALE, rot=(0, yaw, 0), collide=False)
    box(parent, "RoomHead", (pos[0], y + 2.45, pos[2]), (1.34, 0.1, 0.12), PALE, rot=(0, yaw, 0), collide=False)
    ox, oz = math.cos(rad) * 0.75, -math.sin(rad) * 0.75
    box(parent, "KeyLight", (pos[0] + ox + fx * 0.05, y + 1.1, pos[2] + oz + fz * 0.05), (0.06, 0.12, 0.03),
        ALARM if R.random() < 0.3 else hexc("39ffb0"), rot=(0, yaw, 0), glow=True, collide=False)
    label(parent, number, (pos[0] + ox + fx * 0.06, y + 1.6, pos[2] + oz + fz * 0.06), yaw=(yaw + 180) % 360,
          size=32, color=PALE, glow=1.4)


# Every room has a door; the encounter's SpawnDoors take some of these slots (below).
GUEST_SPAWNS = {("A", "n", -16), ("A", "n", 2), ("A", "s", -13), ("A", "s", -1), ("A", "s", 13),
                ("B", "w", -28), ("B", "w", -16), ("B", "e", -22)}
num = 1201
for x in range(-19, 13, 6):
    if ("A", "n", x) not in GUEST_SPAWNS and x != -7:
        room_door(GF, (x + 0.9, 0, -37.5), 180, str(num))
    num += 1
for x in range(-13, 22, 6):
    if ("A", "s", x) not in GUEST_SPAWNS and x != 7:
        room_door(GF, (x + 0.4, 0, -34.5), 0, str(num))
    num += 1
for z in (-28, -22, -16, -10):
    if ("B", "w", z) not in GUEST_SPAWNS:
        room_door(GF, (-21.5, 0, z + 0.6), -90, str(num))
    if ("B", "e", z) not in GUEST_SPAWNS:
        room_door(GF, (-18.5, 0, z + 1.4), 90, str(num + 10))
    num += 1
# Sconces and coves: pools almost touching along the corridors (docs/rendering.md).
for i, x in enumerate(range(-18, 22, 5)):
    side_n = i % 2 == 0
    sconce(GF, (x + 2.4, Y + 1.7, -37.5 if side_n else -34.5), 180 if side_n else 0, light=(i % 2 == 0),
           energy=0.65, rng_=6.5)
for i, z in enumerate((-31.0, -24.5, -18.0, -11.5)):
    sconce(GF, (-21.5 if i % 2 else -18.5, Y + 1.7, z), -90 if i % 2 else 90, light=True, energy=0.6, rng_=6.0)
for x in range(-20, 22, 4):
    box(GF, "Cove", (x, Y + CH - 0.15, -36.0), (2.6, 0.05, 0.2), LILAC, glow=True, collide=False)
for z in range(-32, -6, 4):
    box(GF, "Cove", (-20.0, Y + CH - 0.15, z), (0.2, 0.05, 2.6), LILAC, glow=True, collide=False)
# Dressing: the ice machine, a housekeeping cart, a room-service tray, art, a fire cabinet.
prop(GF, "ice_machine", (11.0, Y, -37.0), rot=(0, 180, 0), color=PALE, glow=ICE)
label(GF, "ICE", (11.0, Y + 2.2, -37.4), yaw=180, size=40, color=ICE, glow=2.0)
prop(GF, "housekeeping_cart", (-4.0, Y, -35.1), rot=(0, 90, 0), color=PALE)
prop(GF, "coffee_table", (-20.9, Y, -13.0), rot=(0, 90, 0), color=PALE, scale=0.6)
for x in (-12.0, 4.0, 15.0):
    frame_art(GF, (x, Y + 1.2, -34.46), 0, 1.6, 1.1, LILAC)
for z in (-25.5, -13.0):
    frame_art(GF, (-18.46, Y + 1.2, z), 90, 1.4, 1.0, BLUE)
box(GF, "FireCabinet", (-21.5, Y + 0.9, -32.6), (0.15, 0.9, 0.6), ALARM, collide=False, rot=(0, 0, 0))
flicker_tube(GF, "DyingCove", (-8.0, Y + CH - 0.16, -36.0), (2.4, 0.05, 0.2), LILAC, (0, -0.6, 0), 0.6, 5, "dying")
# The open room on the north side (1207): the door wrenched open, a bed, the city through the glass.
RM = (-10.0, -4.0, -52.0, -38.0)
ifloor(GF, "Room1207", RM[0], RM[1], RM[2], RM[3], CARPET_B, LILAC, kind="plank", y=Y, energy=0.35, surface="wood")
room(GF, RM[0], RM[1], RM[2], RM[3], CH, VIOLET, door=[("s", -9.0, -7.4)], glass="n", glass_color=PALE, y0=Y,
     accent=LILAC, spacing=3.0)
prop(GF, "hotel_bed", (-7.0, Y, -48.5), rot=(0, 90, 0), color=PALE, glow=LILAC)
prop(GF, "nightstand", (-9.4, Y, -46.6), rot=(0, -90, 0), color=PALE, glow=CHAMPAGNE)
prop(GF, "armchair", (-5.2, Y, -41.0), rot=(0, 220, 0), color=LILAC)
prop(GF, "luggage_cart", (-8.6, Y, -40.4), rot=(0, 75, 0), color=GOLD)
box(GF, "DoorLeafAjar", (-7.4, Y, -38.6), (0.06, 2.4, 1.1), DEEP, panel=0.4, collide=False, rot=(0, 0, 0))
omni(GF, (-8.8, Y + 1.4, -46.6), CHAMPAGNE, 0.6, 5)
# The open room on the south side (1214): ransacked; a Silva guard's shotgun on the bed.
RS = (4.0, 10.0, -34.0, -22.0)
ifloor(GF, "Room1214", RS[0], RS[1], RS[2], RS[3], CARPET_B, LILAC, kind="plank", y=Y, energy=0.35, surface="wood")
room(GF, RS[0], RS[1], RS[2], RS[3], CH, VIOLET, door=[("n", 6.6, 8.2)], y0=Y, accent=LILAC)
prop(GF, "hotel_bed", (7.0, Y, -25.5), rot=(0, 0, 0), color=PALE, glow=LILAC)
prop(GF, "nightstand", (4.8, Y, -23.2), color=PALE, glow=CHAMPAGNE)
prop(GF, "cardboard_boxes", (9.0, Y, -31.5), rot=(0, 30, 0), color=LILAC)
S.node("Shotgun", "Area3D", parent=GF, props={"transform": xf((7.0, Y + 1.0, -26.0)),
                                                "script": f'ExtResource("{PICKUP}")', "weapon": '"shotgun"',
                                                "color": f"Color({fmt(AMBER)}, 1)"}, groups=["dynamic"])
omni(GF, (7.0, Y + 2.6, -27.0), LILAC, 0.7, 6)
# The glass lift lobby: the first sight of the drop. Sofas facing the view.
prop(GF, "sofa", (-24.0, Y, -3.0), rot=(0, -90, 0), color=PALE)
prop(GF, "planter", (-15.0, Y, -5.0), color=LILAC)
omni(GF, (-20.0, Y + 3.2, -3.5), PALE, 0.7, 8)
omni(GF, (-20.0, Y + 2.8, -20.0), LILAC, 0.5, 7)
omni(GF, (17.0, Y + 3.0, -41.0), LILAC, 0.6, 7)
# The glass lift (36 -> 84): locked until floor 12 is clear. The city falls away.
lift("GlassLift", GL[0], GL[1], 0, [Y_GUEST, Y_AURORA], PALE, VIOLET, glass=True, speed=5.5, accel=2.5,
     ride_lines=["RADIO|Scenic lift's moving. He's coming up the outside.",
                 "SECURITY|Aurora, clear the guests! Get them OUT of there!",
                 "SECURITY|Mister Silva's guests, sir. We can't just-",
                 "RADIO|Then they'd better run."])

# =======================================================================================
# FLOOR 28 (y 84): THE AURORA, Garett's gala. Glass south and west; the bar on the east.
# =======================================================================================
AU = level("Aurora")
Y = Y_AURORA
AH = 7.0
slab(AU, "AuroraSlab", -28, 28, -52, 0, Y)
ifloor(AU, "AuroraFloor", -26, 26, -36, 0, VIOLET, BLUE, kind="lobby", y=Y, cell=2.4, energy=0.4)
room(AU, -26, 26, -36, 0, AH, VIOLET, door=[("n", 21.0, 24.0)], glass="sw", glass_color=PALE, y0=Y, accent=LILAC,
     spacing=4.0, gaps={"s": [(GL[0] - 1.25, GL[0] + 1.25)]})
landing_frame(AU, GL, 0, Y, PALE, VIOLET)
# The dance floor (an inlaid panel floor) and the stage.
floor_plane("DanceFloor", -6, 6, -27, -11, PINK, VIOLET, y=Y + 0.012, energy=0.65, cell=1.0, variant="panels",
            surface="wood")
reparent_last(AU)
for z in (-27.0, -11.0):
    box(AU, "DanceEdge", (0, Y + 0.01, z), (12.0, 0.03, 0.08), LILAC, glow=True, collide=False)
box(AU, "Stage", (0, Y, -33.5), (18.0, 0.6, 4.5), VIOLET, panel=0.3, surface="wood")
box(AU, "StageLip", (0, Y + 0.6, -31.27), (18.0, 0.05, 0.05), LILAC, glow=True, collide=False)
collider("StageStep", AU, (0, Y + 0.15, -30.9), (6.0, 0.3, 0.8))
prop(AU, "grand_piano", (-5.0, Y + 0.6, -33.5), rot=(0, 120, 0), color=PALE, glow=LILAC)
for x in (-8.4, 8.4):
    prop(AU, "speaker_stack", (x, Y + 0.6, -34.0), color=VIOLET, glow=PINK)
box(AU, "MicStand", (2.0, Y + 0.6, -32.0), (0.04, 1.6, 0.04), PALE, collide=False)
box(AU, "Backdrop", (0, Y + 0.6, -35.4), (9.0, 5.6, 0.1), DEEP, panel=0.0, collide=False)
for k in range(7):
    box(AU, "BackdropStar", (-3.9 + k * 1.3, Y + 3.0 + math.sin(k * 1.3) * 1.6, -35.33), (0.12, 0.12, 0.03),
        PALE, glow=True, collide=False, rot=(0, 0, 45))
label(AU, "SILVA HOLDINGS", (0, Y + 5.2, -35.33), size=120, px=0.01, color=GOLD, glow=2.2)
label(AU, "WINTER  GALA", (0, Y + 4.2, -35.33), size=64, px=0.009, color=PALE, glow=1.8)
spot(AU, (0, Y + 6.6, -27.0), (-50, 0, 0), PALE, 1.8, 12, 34)
spot(AU, (-6, Y + 6.6, -28.0), (-55, -15, 0), PINK, 1.2, 10, 25)
# Sixteen gala tables round the dance floor, chairs (some knocked over), centrepieces.
for tx in (-18.0, -11.0, 11.0, 18.0):
    for tz in (-7.0, -14.0, -21.0, -28.0):
        prop(AU, "round_table", (tx, Y, tz), rot=(0, R.uniform(0, 60), 0), color=PALE, glow=CHAMPAGNE)
        for k in range(4):
            a = math.radians(k * 90 + 45 + R.uniform(-10, 10))
            px, pz = tx + 1.35 * math.cos(a), tz + 1.35 * math.sin(a)
            fallen = R.random() < 0.18
            prop(AU, "dining_chair", (px, Y, pz), rot=((88 if fallen else 0), face_to((px, pz), (tx, tz)) + 180, 0),
                 color=LILAC, collide=False)
for x in (-14.5, 14.5):
    for z in (-10.5, -24.5):
        prop(AU, "chandelier", (x, Y + AH, z), color=PALE, glow=CHAMPAGNE, scale=1.5)
prop(AU, "chandelier", (0, Y + AH, -19.0), color=PALE, glow=CHAMPAGNE, scale=2.0)
omni(AU, (0, Y + 4.4, -19.0), CHAMPAGNE, 1.5, 14)
for x in (-14.5, 14.5):
    omni(AU, (x, Y + 4.6, -17.5), CHAMPAGNE, 1.1, 12)
# The bar (east wall), the maitre d' by the lift, a buffet along the west glass.
for z in (-26.0, -22.9, -19.8):
    prop(AU, "bar_counter", (22.0, Y, z), rot=(0, 90, 0), color=PALE, glow=VIOLET)
for z in (-26.0, -19.8):
    prop(AU, "bottle_shelf", (25.5, Y, z), rot=(0, 90, 0), color=VIOLET, glow=LILAC)
for z in (-25.0, -22.0, -19.0):
    prop(AU, "bar_stool", (20.6, Y, z), color=LILAC, collide=False)
omni(AU, (23.5, Y + 3.0, -23.0), LILAC, 1.0, 9)
label(AU, "THE AURORA", (25.44, Y + 4.6, -23.0), yaw=-90, size=110, px=0.01, color=PALE, glow=2.2)
prop(AU, "concierge_podium", (-15.5, Y, -3.5), rot=(0, 160, 0), color=PALE, glow=CHAMPAGNE)
for z in (-12.0, -18.0, -24.0):
    prop(AU, "conference_table", (-24.2, Y, z), rot=(0, 90, 0), color=PALE, glow=CHAMPAGNE, scale=0.55)
prop(AU, "lobby_sculpture", (-24.2, Y + 0.45, -18.0), color=ICE, glow=PALE, scale=0.35)
for x in (-24.5, 24.5):
    prop(AU, "planter", (x, Y, -1.5), color=LILAC)
omni(AU, (-20.0, Y + 3.0, -3.0), PALE, 0.8, 9)
omni(AU, (-23.5, Y + 3.0, -26.0), PALE, 0.6, 8)
label(AU, "SERVICE STAIRS  >", (22.5, Y + 3.6, -35.45), size=40, color=LILAC, glow=1.8)
for x in (-18.0, -12.0, -2.0, 12.0):
    box(AU, "KitchenGlow", (x, Y + 2.6, -35.45), (1.5, 0.05, 0.05), CHAMPAGNE, glow=True, collide=False)

# --- The service stairs (84 -> 96): three flights in a stairwell north-east of the Aurora ----
SW_ = level("Stairwell")
ifloor(SW_, "StairFoot", 16, 26, -38, -36, BLUE, DEEP, kind="service", y=Y, energy=0.35, surface="concrete")
shell(SW_, 16, 26, -52, -36, 12.0, BLUE, door=[("s", 21.0, 24.0)], y0=Y, accent=LILAC, ceiling=False, trim=None)
shell(SW_, 16, 26, -52, -36, 4.5, BLUE, door=[("w", -51.5, -48.0)], y0=Y_SEC, accent=LILAC, trim=None)
stairs(SW_, 21.5, 25.5, -38.0, -47.0, Y, 4.0, PALE)
stairs(SW_, 16.5, 20.5, -47.0, -38.0, Y + 4.0, 4.0, PALE)
stairs(SW_, 21.5, 25.5, -38.0, -47.0, Y + 8.0, 4.0, PALE)
for yy, z0, z1 in ((Y + 4.0, -51.5, -47.0), (Y + 8.0, -38.0, -36.5), (Y + 12.0, -51.5, -47.0)):
    box(SW_, "Landing", (21.0, yy - 0.3, (z0 + z1) / 2), (9.0, 0.3, z1 - z0), PALE, panel=0.0, surface="metal")
box(SW_, "Spine", (21.0, Y, -42.5), (1.0, 12.0, 9.0), BLUE, panel=0.5)
for yy in (Y + 1.0, Y + 5.0, Y + 9.0):
    box(SW_, "Handrail", (20.45, yy, -42.5), (0.05, 0.05, 9.0), LILAC, glow=True, collide=False,
        rot=(math.degrees(math.atan2(4.0, 9.0)) * (1 if yy != Y + 5.0 else -1), 0, 0))
for i, yy in enumerate((Y + 2.8, Y + 6.8, Y + 10.8)):
    flicker_tube(SW_, f"StairTube{i}", (21.0, yy, -51.2), (2.4, 0.06, 0.08), PALE if i != 1 else ICE, (0, -0.6, 0.8),
                 0.8, 8, "dying" if i == 1 else "buzz")
label(SW_, "29", (25.7, Y + 6.0, -49.0), yaw=-90, size=120, color=LILAC, glow=1.4)
label(SW_, "31  SECURITY", (16.6, Y_SEC + 3.6, -49.75), yaw=90, size=44, color=AMBER, glow=1.6)

# =======================================================================================
# FLOOR 31 (y 96): security. Garett's detail (gold); the private lift to the penthouse.
# =======================================================================================
SE = level("Security")
Y = Y_SEC
SH = 4.5
slab(SE, "SecSlabA", -19.9, 16, -52, -4, Y)
slab(SE, "SecSlabB", -28, -19.9, -52, -17, Y)
slab(SE, "SecSlabC", -28, -19.9, -11, -4, Y)
# Floor planes leave the private lift's shaft open (x < -19.9, z -17..-11), like the slabs,
# so the cab doesn't ride through / z-fight with them.
for nm, (fx0, fx1, fz0, fz1) in (("SecFloorA", (-19.9, 16, -52, -6)), ("SecFloorB", (-26, -19.9, -52, -17)),
                                  ("SecFloorC", (-26, -19.9, -11, -6))):
    ifloor(SE, nm, fx0, fx1, fz0, fz1, BLUE, VIOLET, kind="office", y=Y, energy=0.4, surface="tile")
shell(SE, -26, 16, -52, -6, SH, BLUE, door=[("e", -51.5, -48.0)], y0=Y, accent=AMBER, ceiling=False)
for (x0, x1, z0, z1) in ((-19.9, 16, -52, -6), (-26, -19.9, -52, -17.2), (-26, -19.9, -10.8, -6)):
    box(SE, "Ceiling", ((x0 + x1) / 2, Y + SH, (z0 + z1) / 2), (x1 - x0, 0.4, z1 - z0), BLUE, panel=0.5)
landing_frame(SE, PL, -90, Y, PALE, VIOLET, "PENTHOUSE")
label(SE, "SECURITY OPERATIONS  .  LEVEL 31", (-5.0, Y + 3.7, -51.45), size=48, color=AMBER, glow=1.8)
# The control room: a freestanding monitor wall facing two console arcs, the bridge map table.
box(SE, "MonitorSpine", (-4.0, Y, -40.5), (14.0, 3.2, 0.4), BLUE, panel=0.3)
for x in (-9.0, -4.0, 1.0):
    prop(SE, "monitor_wall", (x, Y + 0.5, -40.25), rot=(0, 180, 0), color=BLUE, glow=tuple(c * 0.55 for c in ICE))
for x in (-8.5, 0.5):
    prop(SE, "security_console", (x, Y, -35.5), rot=(0, 180, 0), color=PALE, glow=AMBER)
    prop(SE, "office_chair", (x, Y, -34.4), rot=(0, 180 + R.uniform(-30, 30), 0), color=BLUE, collide=False)
prop(SE, "conference_table", (-4.0, Y, -27.0), rot=(0, 0, 0), color=PALE, glow=AMBER, scale=0.8)
for k in range(6):
    box(SE, "MapLine", (-5.6 + k * 0.7, Y + 0.64, -27.0 + math.sin(k) * 0.3), (0.5, 0.01, 0.04), ICE, glow=True,
        collide=False, rot=(0, k * 25, 0))
label(SE, "SKY BRIDGE  ->  PRISM", (-4.0, Y + 0.66, -26.4), size=28, px=0.005, color=ICE, glow=2.0, rot=(-90, 0, 0))
omni(SE, (-4.0, Y + 3.6, -33.0), ICE, 1.1, 11)
# The armoury cage on the north wall: mesh panels, racks of rifles, ammo crates.
for x in range(-12, 6, 2):
    box(SE, "CageBar", (x, Y, -46.0), (0.06, 3.0, 0.06), AMBER, collide=False)
box(SE, "CageRail", (-3.0, Y + 3.0, -46.0), (18.0, 0.08, 0.08), AMBER, collide=False)
box(SE, "CageMesh", (-3.0, Y, -46.0), (18.0, 3.0, 0.03), DEEP, panel=0.12, thickness=0.004)
for x in (-10.0, -6.0, -2.0, 2.0):
    box(SE, "GunRack", (x, Y + 0.8, -51.3), (1.6, 1.6, 0.2), BLUE, panel=0.5, collide=False)
    for k in range(4):
        box(SE, "RackRifle", (x - 0.6 + k * 0.4, Y + 0.9, -51.15), (0.06, 1.2, 0.08), AMBER, glow=True, collide=False)
prop(SE, "crate_stack", (-12.5, Y, -49.5), color=BLUE)
omni(SE, (-3.0, Y + 3.4, -49.0), AMBER, 0.8, 8)
# Locker room (west), briefing room (south-east), partitions for cover lanes.
for z in (-46.0, -42.5, -39.0):
    prop(SE, "locker_bank", (-25.4, Y, z), rot=(0, -90, 0), color=BLUE, glow=AMBER)
for (x, z, sx, sz) in ((-17.0, -40.5, 0.3, 9.0), (-17.0, -30.0, 6.0, 0.3), (8.0, -30.0, 0.3, 8.0),
                       (8.0, -20.0, 10.0, 0.3), (-8.0, -16.0, 6.0, 0.3)):
    box(SE, "Partition", (x, Y, z), (sx, 2.4, sz), BLUE, panel=0.4)
    box(SE, "PartitionCap", (x, Y + 2.4, z), (sx + 0.06, 0.05, sz + 0.06), AMBER, glow=True, collide=False)
prop(SE, "wall_display", (12.0, Y + 1.2, -6.6), rot=(0, 180, 0), color=BLUE, glow=ICE)
for x in (9.5, 12.0, 14.5):
    for z in (-11.0, -13.5):
        prop(SE, "office_chair", (x, Y, z), rot=(0, 180, 0), color=BLUE, collide=False)
omni(SE, (12.0, Y + 3.4, -11.0), ICE, 0.8, 8)
prop(SE, "office_desk", (-12.0, Y, -24.0), rot=(0, 90, 0), color=PALE)
prop(SE, "filing_cabinet", (-15.4, Y, -21.0), rot=(0, 90, 0), color=BLUE)
prop(SE, "water_cooler", (14.8, Y, -44.0), rot=(0, -90, 0), color=ICE)
for x in range(-22, 16, 6):
    for z in (-48.0, -36.0, -24.0, -12.0):
        box(SE, "CeilPanel", (x, Y + SH - 0.21, z), (2.4, 0.04, 0.6), tuple(c * 0.55 for c in PALE), glow=True,
            collide=False)
omni(SE, (8.0, Y + 3.6, -49.0), PALE, 0.8, 9)
omni(SE, (-20.0, Y + 3.6, -42.0), AMBER, 0.7, 9)
omni(SE, (-16.0, Y + 3.6, -14.0), PALE, 0.8, 9)
omni(SE, (2.0, Y + 3.6, -20.0), PALE, 0.7, 9)
flicker_tube(SE, "AlarmTube", (15.7, Y + 3.0, -40.0), (0.06, 0.06, 3.0), ALARM, (-0.6, -0.3, 0), 0.9, 7, "buzz")

# --- The private lift (96 -> 120) and its shaft ---------------------------------------------
lift("PrivateLift", PL[0], PL[1], -90, [Y_SEC, Y_PH], PALE, LILAC, glass=False, speed=4.0, accel=2.0,
     open_color=ICE, arrive_color=PALE, locked_color=VIOLET,
     ride_lines=["RADIO|...He's in Mister Silva's lift.", "RADIO|Command? ...Command?"])
PS = level("PrivateShaft")
for (cx, cz, sx, sz) in ((PL[0] - 2.95, PL[1], 0.3, 6.2), (PL[0], PL[1] - 2.95, 6.2, 0.3), (PL[0], PL[1] + 2.95, 6.2, 0.3)):
    box(PS, "ShaftWall", (cx, Y_SEC + SH, cz), (sx, Y_PH - Y_SEC - SH, sz), DEEP, panel=0.0, collide=False)
box(PS, "ShaftFront", (PL[0] + 2.95, Y_SEC + SH, PL[1]), (0.3, Y_PH - Y_SEC - SH, 6.2), DEEP, panel=0.0, collide=False)
for y in range(int(Y_SEC + 6), int(Y_PH), 3):
    for z in (PL[1] - 2.75, PL[1] + 2.75):
        box(PS, "ShaftLight", (PL[0], y, z), (4.0, 0.06, 0.06), LILAC, glow=True, collide=False)

# =======================================================================================
# THE PENTHOUSE (y 120): Garett's floor. Quiet, cool, empty. Rena's bow on the couch.
# Nothing warm in here: pale / blue / violet lines and cool light, so her yellow (built by the
# story, scripts/hotel/hotel_story.gd) is the only warm colour in the room.
# =======================================================================================
PH = level("Penthouse")
Y = Y_PH
HH = 7.0
COOL = hexc("c8d4ff")  # cool moonlight white
slab(PH, "PhSlabA", -19.9, 28, -52, 0, Y, surface="wood")
slab(PH, "PhSlabB", -28, -19.9, -52, -17, Y, surface="wood")
slab(PH, "PhSlabC", -28, -19.9, -11, 0, Y, surface="wood")
for nm, (fx0, fx1, fz0, fz1) in (("PhFloorA", (-19.9, 28, -52, 0)), ("PhFloorB", (-28, -19.9, -52, -17)),
                                  ("PhFloorC", (-28, -19.9, -11, 0))):  # shaft left open (see SecFloor)
    ifloor(PH, nm, fx0, fx1, fz0, fz1, BLUE, VIOLET, kind="plank", y=Y, energy=0.16, surface="wood", cell=0.7)
room(PH, -28, 28, -52, 0, HH, PALE, door=[("e", -22.0, -18.0)], glass="swn", glass_color=PALE, y0=Y,
     accent=BLUE, spacing=4.0, ceiling=False,
     gaps={"s": [(-6.0, 6.0)]})
# The sky bay: a glass box cantilevered off the south face, glass floor and all, so you can stand
# over the drop and look straight down on the Plaza (the couch faces it).
BAY = (-6.0, 6.0, -0.25, 4.5)
collider("BayFloor", PH, (0.0, Y - 0.1, (BAY[2] + BAY[3]) / 2), (BAY[1] - BAY[0], 0.2, BAY[3] - BAY[2]),
         surface="metal")
for x in (BAY[0], BAY[1]):
    box(PH, "BayFloorFrame", (x, Y - 0.06, (BAY[2] + BAY[3]) / 2), (0.08, 0.06, BAY[3] - BAY[2]), PALE, collide=False)
for z in (BAY[3], 1.5):
    box(PH, "BayFloorFrame", (0.0, Y - 0.06, z), (BAY[1] - BAY[0], 0.06, 0.08), PALE, collide=False)
for x in (-3.0, 0.0, 3.0):
    box(PH, "BayFloorRib", (x, Y - 0.04, (BAY[2] + BAY[3]) / 2), (0.03, 0.03, BAY[3] - BAY[2]), ICE, glow=True,
        collide=False, thickness=0.003)
glass_wall(PH, "s", BAY[3], BAY[0], BAY[1], Y, HH - 0.5, PALE, spacing=3.0, sill=0.06)
glass_wall(PH, "w", BAY[0], BAY[2], BAY[3], Y, HH - 0.5, PALE, spacing=4.8, sill=0.06)
glass_wall(PH, "e", BAY[1], BAY[2], BAY[3], Y, HH - 0.5, PALE, spacing=4.8, sill=0.06)
box(PH, "BayRoof", (0.0, Y + HH - 0.5, (BAY[2] + BAY[3]) / 2), (BAY[1] - BAY[0] + 0.2, 0.3, BAY[3] - BAY[2] + 0.2),
    DEEP, panel=0.0, collide=False)
for x in (BAY[0], BAY[1]):
    box(PH, "BayPost", (x, Y, BAY[2]), (0.4, HH, 0.4), PALE, panel=0.4)
box(PH, "BayHead", (0.0, Y + HH - 0.6, BAY[2]), (BAY[1] - BAY[0], 0.6, 0.4), PALE, collide=False)
box(PH, "BayRoofGlow", (0.0, Y + HH - 0.52, BAY[3] - 0.1), (BAY[1] - BAY[0], 0.03, 0.03), COOL, glow=True,
    collide=False)
for (x0, x1, z0, z1) in ((-19.9, 28, -52, 0), (-28, -19.9, -52, -17.2), (-28, -19.9, -10.8, 0)):
    box(PH, "Ceiling", ((x0 + x1) / 2, Y + HH, (z0 + z1) / 2), (x1 - x0, 0.4, z1 - z0), DEEP, panel=0.0)
for (cx, cz, sx, sz) in ((PL[0], PL[1] - 2.95, 6.2, 0.3), (PL[0], PL[1] + 2.95, 6.2, 0.3)):
    box(PH, "LiftCore", (cx, Y, cz), (sx, HH, sz), PALE, panel=0.4)
box(PH, "LiftCoreTop", (PL[0] + 2.95, Y + 3.2, PL[1]), (0.3, HH - 3.2, 6.2), PALE, panel=0.4)
landing_frame(PH, PL, -90, Y, PALE, BLUE)
# Coffered ceiling: cool glow strips in a grid, brighter over the lounge.
DIM_BLUE = tuple(c * 0.35 for c in BLUE)
for x in range(-24, 28, 8):
    box(PH, "Coffer", (x, Y + HH - 0.05, -26.0), (0.03, 0.03, 50.0), DIM_BLUE, glow=True, collide=False)
for z in range(-48, 0, 8):
    box(PH, "Coffer", (2.0, Y + HH - 0.05, z), (52.0, 0.03, 0.03), DIM_BLUE, glow=True, collide=False)
for sx in (-1, 1):
    box(PH, "LoungeCove", (sx * 6.0, Y + HH - 0.1, -8.0), (0.08, 0.05, 10.0), COOL, glow=True, collide=False)
# The lounge, facing the south glass and the Plaza far below. The couch: her bow is placed by
# the story at BowSpot.
COUCH = (0.0, -9.0)
prop(PH, "sectional_sofa", (COUCH[0], Y, COUCH[1]), rot=(0, 180, 0), color=PALE)
marker(PH, "BowSpot", (COUCH[0] - 0.45, Y + 0.33, COUCH[1] + 0.28), yaw=25)
prop(PH, "coffee_table", (0.0, Y, -6.0), rot=(0, 0, 0), color=PALE, scale=1.3)
marker(PH, "RadioSpot", (0.45, Y + 0.58, -5.95), yaw=-30)
prop(PH, "armchair", (-3.4, Y, -4.8), rot=(0, -110, 0), color=PALE)
prop(PH, "armchair", (3.6, Y, -4.6), rot=(0, 110, 0), color=PALE)
prop(PH, "floor_lamp", (2.4, Y, -10.0), rot=(0, 160, 0), color=PALE, glow=COOL)
for dx, dz, sx, sz in ((0, -4.2, 9.0, 0.05), (0, 2.6, 9.0, 0.05), (-4.5, -0.8, 0.05, 6.8), (4.5, -0.8, 0.05, 6.8)):
    box(PH, "RugEdge", (dx, Y + 0.01, -7.0 + dz * 0.9), (sx, 0.01, sz * 0.5 if sz < 1 else sz),
        tuple(c * 0.4 for c in VIOLET), glow=True, collide=False, thickness=0.004)
spot(PH, (COUCH[0] - 0.4, Y + 6.6, COUCH[1] + 1.2), (-80, 0, 0), COOL, 1.4, 9, 22)
omni(PH, (0.0, Y + 3.5, -5.0), COOL, 0.7, 10)
# The fireplace wall behind the lounge: a floating slab, a long cold-blue flame slot, art niches.
box(PH, "HearthWall", (0.0, Y, -15.6), (14.0, 3.4, 0.6), PALE, panel=0.25)
box(PH, "HearthSlot", (0.0, Y + 0.55, -15.28), (6.0, 0.35, 0.05), DEEP, collide=False)
for k in range(5):
    box(PH, "ColdFlame", (-2.4 + k * 1.2, Y + 0.6, -15.24), (0.9, 0.06 + 0.04 * (k % 2), 0.03), ICE, glow=True,
        collide=False)
for x in (-5.0, 5.0):
    box(PH, "Niche", (x, Y + 1.6, -15.27), (1.4, 1.0, 0.04), DEEP, collide=False)
    box(PH, "NicheLight", (x, Y + 2.58, -15.25), (1.3, 0.03, 0.03), COOL, glow=True, collide=False)
    prop(PH, "lobby_sculpture", (x, Y + 1.62, -15.45), color=PALE, glow=BLUE, scale=0.16)
omni(PH, (0.0, Y + 1.0, -14.4), ICE, 0.5, 5)
# A second seating group (west) and planters round the glass.
prop(PH, "sofa", (-11.0, Y, -4.0), rot=(0, 180, 0), color=PALE)
prop(PH, "coffee_table", (-11.0, Y, -6.2), color=PALE)
prop(PH, "armchair", (-13.4, Y, -7.6), rot=(0, -60, 0), color=PALE)
for (x, z) in ((-26.5, -1.5), (26.5, -1.5), (26.5, -36.0), (-9.0, -50.5)):
    prop(PH, "planter", (x, Y, z), color=LILAC)
prop(PH, "chandelier", (0.0, Y + HH, -8.0), color=PALE, glow=COOL, scale=1.6)
box(PH, "Sideboard", (-17.0, Y, -33.2), (8.0, 0.8, 0.6), PALE, panel=0.4)
for k in range(4):
    box(PH, "SideboardObj", (-20.0 + k * 2.0, Y + 0.8, -33.2), (0.25, 0.3 + 0.15 * (k % 2), 0.25), BLUE,
        collide=False, rot=(0, 45 * k, 0))
# The white grand piano in the south-west corner; a sculpture on a plinth; art on the core.
prop(PH, "grand_piano", (-17.0, Y, -6.0), rot=(0, 140, 0), color=PALE, glow=BLUE)
omni(PH, (-17.0, Y + 3.0, -6.0), BLUE, 0.6, 7)
box(PH, "Plinth", (0.0, Y, -24.0), (1.4, 1.0, 1.4), PALE, panel=0.4)
prop(PH, "lobby_sculpture", (0.0, Y + 1.0, -24.0), color=PALE, glow=ICE, scale=0.5)
omni(PH, (0.0, Y + 4.0, -24.0), ICE, 0.6, 7)
# Dining (east), under a cool chandelier, beside the bridge door.
prop(PH, "conference_table", (15.0, Y, -27.0), rot=(0, 0, 0), color=PALE, glow=COOL, scale=0.7)
for k in range(4):
    for sz in (-1, 1):
        x = 13.2 + k * 1.2
        prop(PH, "dining_chair", (x, Y, -27.0 + sz * 0.95), rot=(0, 0 if sz > 0 else 180, 0), color=PALE,
             collide=False)
prop(PH, "chandelier", (15.0, Y + HH, -27.0), color=PALE, glow=COOL, scale=1.3)
omni(PH, (15.0, Y + 3.6, -27.0), COOL, 0.8, 9)
# The bar (north-east) and Garett's study (north): bookshelves, his desk facing the room.
for x in (12.0, 15.1, 18.2):
    prop(PH, "bar_counter", (x, Y, -44.0), rot=(0, 180, 0), color=PALE, glow=BLUE)
prop(PH, "bottle_shelf", (13.5, Y, -47.2), rot=(0, 180, 0), color=BLUE, glow=ICE)
prop(PH, "bottle_shelf", (17.5, Y, -47.2), rot=(0, 180, 0), color=BLUE, glow=ICE)
for x in (12.0, 15.0, 18.0):
    prop(PH, "bar_stool", (x, Y, -42.4), color=PALE, collide=False)
omni(PH, (15.0, Y + 3.0, -44.5), BLUE, 0.7, 8)
prop(PH, "exec_desk", (0.0, Y, -42.0), rot=(0, 180, 0), color=PALE, glow=ICE)
prop(PH, "exec_chair", (0.0, Y, -43.4), rot=(0, 180, 0), color=PALE)
marker(PH, "DeskScreen", (0.0, Y + 1.6, -46.4), yaw=0)
box(PH, "StudyWall", (0.0, Y, -46.8), (10.0, 4.0, 0.3), PALE, panel=0.3)
prop(PH, "wall_display", (0.0, Y + 1.5, -46.6), rot=(0, 0, 0), color=PALE, glow=DEEP)
for x in (-4.0, 4.0):
    prop(PH, "bookshelf", (x, Y, -46.45), color=PALE, glow=BLUE)
omni(PH, (0.0, Y + 3.2, -40.5), COOL, 0.6, 8)
# The bedroom (north-west) behind a glass partition.
box(PH, "BedroomGlass", (-17.0, Y, -34.0), (21.0, 3.2, 0.05), ICE, thickness=0.006)
box(PH, "BedroomHead", (-17.0, Y + 3.2, -34.0), (21.0, 0.08, 0.1), PALE, collide=False)
prop(PH, "hotel_bed", (-17.0, Y, -45.0), rot=(0, 0, 0), color=PALE, glow=BLUE)
for x in (-19.7, -14.3):
    prop(PH, "nightstand", (x, Y, -46.3), color=PALE, glow=COOL)
prop(PH, "armchair", (-23.5, Y, -38.0), rot=(0, 50, 0), color=PALE)
omni(PH, (-17.0, Y + 2.6, -42.0), BLUE, 0.6, 9)
for z in (-12.0, -30.0):
    frame_art(PH, (27.45, Y + 2.0, z), -90, 3.0, 2.0, BLUE, PALE)
# The bridge door (east wall): sealed, violet, until the radio.
for sz in (-1, 1):
    box(PH, "BridgeJamb", (27.6, Y, -20.0 + sz * 2.15), (0.6, 3.5, 0.3), PALE, panel=0.4)
box(PH, "BridgeHead", (27.6, Y + 3.3, -20.0), (0.6, 0.3, 4.6), PALE, collide=False)
box(PH, "BridgeHeadGlow", (27.25, Y + 3.32, -20.0), (0.05, 0.05, 4.2), ICE, glow=True, collide=False)
label(PH, "SKY BRIDGE  .  PRISM", (27.25, Y + 3.9, -20.0), yaw=-90, size=48, color=ICE, glow=1.8)
omni(PH, (25.5, Y + 3.0, -20.0), ICE, 0.6, 6)
# The bridge deck beyond (walkable to the end trigger), glass sides.
collider("BridgeFloor", PH, (44.0, Y - 0.2, -20.0), (32.0, 0.4, 8.0), surface="metal")
collider("BridgeSideN", PH, (44.0, Y + 2.0, -24.2), (32.0, 4.0, 0.2))
collider("BridgeSideS", PH, (44.0, Y + 2.0, -15.8), (32.0, 4.0, 0.2))
collider("BridgeEnd", PH, (59.0, Y + 2.0, -20.0), (0.4, 4.0, 8.0))

# =======================================================================================
# DOORS
# =======================================================================================
door("DoorService", 16.5, -30.0, width=3.0)
door("DoorStairs", 22.5, -36.0, width=3.0, y=Y_AURORA)
door("DoorBridge", 28.0, -20.0, width=4.0, axis_z=True, y=Y_PH, color=VIOLET, locked_color=VIOLET)

# =======================================================================================
# PEOPLE: lobby guests and staff (they run as it starts), the gala guests on 28
# =======================================================================================
LB_PTS = [(0, -4), (-8, -6), (8, -6), (-8, -15), (8, -15), (-8, -24), (8, -24), (0, -9), (0, -21),
          (-21, -15), (21, -24), (-13, -28.5), (-12, -2)]
LB_LINKS = [(0, 1), (0, 2), (0, 7), (1, 3), (2, 4), (3, 5), (4, 6), (7, 3), (7, 4), (8, 5), (8, 6), (3, 9), (6, 10),
            (5, 11), (1, 12)]
LC = crowd("LobbyGuests", LB_PTS, LB_LINKS, [9, 10, 11])
for (p, role, kw) in (((-15.6, -10.6), "phone", {}), ((-17.4, -17.0), "talk", {}), ((-14.2, -17.3), "talk", {}),
                      ((6.6, -3.2), "idle", {"outfit": ["Cap"]}), ((-5.4, -5.4), "idle", {}),
                      ((14.6, -12.0), "idle", {"outfit": ["Collar", "Tie"]}), ((-10.6, -21.2), "phone", {})):
    person(LC, p, face_to(p, (0, -1)) if role == "idle" else PR.uniform(0, 360), role, **kw)
GA_PTS = [(-21, -3), (-14.5, -4), (-14.5, -17.5), (-14.5, -31), (0, -9), (0, -29), (14.5, -4), (14.5, -17.5),
          (14.5, -31), (-23, -34), (24, -9), (-8, -34.5)]
GA_LINKS = [(0, 1), (1, 2), (2, 3), (1, 4), (4, 6), (6, 7), (7, 8), (3, 5), (5, 8), (2, 4), (7, 4), (3, 9), (6, 10),
            (5, 11)]
GC = crowd("GalaGuests", GA_PTS, GA_LINKS, [9, 10, 11], y=Y_AURORA)
for tx, tz in ((-18.0, -7.0), (-11.0, -14.0), (11.0, -7.0), (18.0, -21.0), (-18.0, -28.0), (11.0, -28.0)):
    for k in range(2):
        a = math.radians(k * 144 + 40)
        p = (tx + 1.35 * math.cos(a), tz + 1.35 * math.sin(a))
        person(GC, p, face_to(p, (tx, tz)), "sit", y=Y_AURORA, seat_height=0.5)
for cx, cz, n in ((-2.0, -16.0, 3), (3.0, -22.0, 3), (-7.0, -4.0, 2), (20.0, -15.0, 2)):
    a0 = PR.uniform(0, 360)
    for i in range(n):
        a = math.radians(a0 + i * 360 / n)
        p = (cx + 0.75 * math.cos(a), cz + 0.75 * math.sin(a))
        person(GC, p, face_to(p, (cx, cz)), "talk" if i % 2 == 0 else "idle", y=Y_AURORA)
for z in (-25.0, -22.0):
    person(GC, (20.6, z), FACE_E, "idle", y=Y_AURORA)

# =======================================================================================
# ENCOUNTERS: one group per area out of doors ahead (DECISIONS #31), all hard
# =======================================================================================
# The lobby is held: five security men already in place (unaware until it kicks off: the story
# starts them a moment after Rhett walks in), and seven more out of the doors ahead.
LH = squad("LobbyHolders", ["SECURITY|That's him! That's the guy from the Plaza!",
                            "SECURITY|Hold the lobby! Nobody goes up!"])
grunt(LH, "DeskGuard", (18.6, 0, -13.0), face_to((18.6, -13.0), (0, -2)), variant="armored", accessories=["Collar"])
grunt(LH, "LiftGuard", (-3.5, 0, -26.5), 180, accessories=["Shades"])
grunt(LH, "Sergeant", (0.6, 0, -26.0), 180, variant="heavy", drops="rifle")
grunt(LH, "FountainGuard", (4.0, 0, -19.8), face_to((4.0, -19.8), (0, -2)), accessories=["Cap"])
grunt(LH, "MezzGuardA", (-10.0, MZ, -27.0), 170, accessories=["Shades"])
grunt(LH, "MezzGuardB", (10.5, MZ, -27.5), 190)
LE = door_encounter("Lobby", 7, AMBER, (0, 1.5, -9.0), (40, 3, 2),
                    [("MezzDoorW", (-16.0, MZ, -29.5), FACE_S, 1.6), ("MezzDoorC", (-4.0, MZ, -29.5), FACE_S, 1.6),
                     ("MezzDoorE", (6.0, MZ, -29.5), FACE_S, 1.6), ("StaffDoorW", (-21.5, 0, -22.5), FACE_E, 1.8),
                     ("StaffDoorE", (21.5, 0, -24.5), FACE_W, 1.8), ("LiftStaff", (-14.5, 0, -29.5), FACE_S, 1.8)],
                    stagger=0.65, min_ahead=3.0, tiers={"grunt": 2, "armored": 1.5, "heavy": 0.6}, heavy_from=0,
                    max_heavy=1,
                    extra=fear(["RADIO|Lobby, you've got company! Everyone down there, NOW!",
                                "RADIO|It's Rhett. Garett said if he came, he comes through us."], flee=0.25))
S.node("LobbyCommotion", "Node3D", parent="Encounters", props={
    "script": f'ExtResource("{COMMOTION}")', "bounds": "AABB(-23, -2, -45, 46, 18, 46)",
    "crowds": paths("../../People/LobbyGuests"), "squads": paths("../LobbyHolders"),
    "encounters": paths("../LobbyEncounter")})


def guest_door(key):
    corridor, side, c = key
    if corridor == "A":
        return ((c + 0.9, Y_GUEST, -37.5), FACE_S) if side == "n" else ((c + 0.4, Y_GUEST, -34.5), FACE_N)
    return ((-21.5, Y_GUEST, c + 0.6), FACE_E) if side == "w" else ((-18.5, Y_GUEST, c + 1.4), FACE_W)


GE = door_encounter("Guest", 9, AMBER, (17.0, Y_GUEST + 1.5, -40.5), (8, 3, 3),
                    [(f"Room{k[0]}{k[1]}{abs(k[2])}",) + guest_door(k) + (1.4,) for k in sorted(GUEST_SPAWNS)],
                    forward=(-0.7, 0, 0.7), stagger=0.7, min_ahead=5.0,
                    tiers={"grunt": 2, "armored": 1.5, "heavy": 0.8}, heavy_from=0, max_heavy=1,
                    extra=fear(["RADIO|Floor twelve, he's out of the service lift. Out of the rooms, now!",
                                "SECURITY|Into the corridor! Box him in!"], flee=0.2))
AE = door_encounter("Aurora", 10, AMBER, (GL[0], Y_AURORA + 1.5, -3.5), (5, 3, 3),
                    [("KitchenW1", (-18.0, Y_AURORA, -35.5), FACE_S, 2.0), ("KitchenW2", (-13.0, Y_AURORA, -35.5), FACE_S, 2.0),
                     ("StageW", (-6.5, Y_AURORA + 0.6, -35.5), FACE_S, 1.6), ("StageE", (6.5, Y_AURORA + 0.6, -35.5), FACE_S, 1.6),
                     ("KitchenE1", (13.0, Y_AURORA, -35.5), FACE_S, 2.0), ("KitchenE2", (18.0, Y_AURORA, -35.5), FACE_S, 2.0)],
                    stagger=0.6, min_ahead=6.0, tiers={"grunt": 2, "armored": 2, "heavy": 1}, heavy_from=0, max_heavy=2,
                    extra=fear(["SECURITY|Ladies and gentlemen, please make your way to the exits-",
                                "RADIO|Forget the guests! Put him DOWN!"], flee=0.2))
S.node("AuroraCommotion", "Node3D", parent="Encounters", props={
    "script": f'ExtResource("{COMMOTION}")', "bounds": f"AABB(-27, {Y_AURORA - 2:g}, -37, 54, 12, 44)",
    "crowds": paths("../../People/GalaGuests"), "encounters": paths("../AuroraEncounter")})
SEC = door_encounter("Security", 9, ELITE, (14.0, Y_SEC + 1.5, -49.75), (3, 3, 4),
                     [("SouthDoorW", (-10.0, Y_SEC, -6.5), FACE_N, 2.0), ("SouthDoorE", (2.0, Y_SEC, -6.5), FACE_N, 2.0),
                      ("WestDoor1", (-25.5, Y_SEC, -30.0), FACE_E, 2.0), ("WestDoor2", (-25.5, Y_SEC, -22.0), FACE_E, 2.0),
                      ("NorthDoor", (10.0, Y_SEC, -51.5), FACE_S, 2.0)],
                     forward=(-1, 0, 0.6), health=90.0, stagger=0.65, min_ahead=5.0, frame=AMBER,
                     tiers={"grunt": 1, "armored": 2, "heavy": 1}, heavy_from=0, max_heavy=2,
                     extra=fear(["DETAIL|He's on thirty-one. Garett's detail, weapons free.",
                                 "DETAIL|Nobody touches the boss's lift. NOBODY."], speaker="DETAIL"))
S.node("CredDrops", "Node", parent="Encounters", props={"script": f'ExtResource("{DROPS}")'})

# =======================================================================================
# ZONES (ambience beds, area banners)
# =======================================================================================
zone("The Zenith", VIOLET, -22, 22, -30, 0, ambience="amb_hotel", banner=True, height=14.0)
zone("Back of House", BLUE, 12, 22, -44, -30, ambience="amb_complex", banner=False, height=4.5)
zone("Service Lift", BLUE, SL[0] - 3, SL[0] + 3, SL[1] - 3, SL[1] + 3, ambience="amb_complex", banner=False,
     height=Y_GUEST + 4)
zone("Floor 12", LILAC, -28, 22, -52, 0, ambience="amb_hotel", banner=True, y0=Y_GUEST, height=4.0)
zone("Scenic Lift", PALE, GL[0] - 3, GL[0] + 3, GL[1] - 2.7, GL[1] + 3, ambience="amb_city", banner=False,
     y0=Y_GUEST + 0.5, height=Y_AURORA - Y_GUEST + 2)
zone("The Aurora", PALE, -26, 26, -36, 0, ambience="amb_hotel", banner=True, y0=Y_AURORA, height=7.0)
zone("Service Stairs", BLUE, 16, 26, -52, -36, ambience="amb_complex", banner=False, y0=Y_AURORA, height=16.0)
zone("Security", AMBER, -26, 16, -52, -6, ambience="amb_servers", banner=True, y0=Y_SEC, height=4.5)
zone("Private Lift", PALE, PL[0] - 3, PL[0] + 3, PL[1] - 3, PL[1] + 3, ambience="amb_office", banner=False,
     y0=Y_SEC + 0.5, height=Y_PH - Y_SEC + 2)
zone("The Penthouse", PALE, -28, 28, -52, 0, ambience="none", banner=True, y0=Y_PH, height=7.0)
zone("Sky Bridge", ICE, 28, 60, -24, -16, ambience="amb_city", banner=False, y0=Y_PH, height=5.0)

# =======================================================================================
# MISSION
# =======================================================================================
wp = {
    "service": marker("Waypoints", "WpServiceDoor", (16.5, 1.6, -30.0)),
    "slift": marker("Waypoints", "WpServiceLift", (SL[0], 1.6, -45.0)),
    "glift": marker("Waypoints", "WpGlassLift", (GL[0], Y_GUEST + 1.6, -1.0)),
    "aurora": marker("Waypoints", "WpAurora", (GL[0], Y_AURORA + 1.6, -1.5)),
    "stairs": marker("Waypoints", "WpStairs", (22.5, Y_AURORA + 1.6, -36.0)),
    "sec": marker("Waypoints", "WpSecurity", (18.5, Y_SEC + 1.6, -49.75)),
    "plift": marker("Waypoints", "WpPrivateLift", (PL[0] + 3.2, Y_SEC + 1.6, PL[1])),
    "ph": marker("Waypoints", "WpPenthouse", (PL[0] + 3.4, Y_PH + 1.6, PL[1])),
    "couch": marker("Waypoints", "WpCouch", (COUCH[0], Y_PH + 1.0, COUCH[1])),
    "bridge": marker("Waypoints", "WpBridge", (32.5, Y_PH + 1.6, -20.0)),
}
cp = [
    marker("Checkpoints", "CpStart", (0, 0, -2.5), 0),
    marker("Checkpoints", "CpService", (16.5, 0, -33.0), 0),
    marker("Checkpoints", "CpGuest", (SL[0], Y_GUEST, -40.0), 180),
    marker("Checkpoints", "CpGlassLift", (GL[0], Y_GUEST, -3.0), 180),
    marker("Checkpoints", "CpAurora", (GL[0], Y_AURORA, -3.5), 0),
    marker("Checkpoints", "CpStairs", (22.5, Y_AURORA, -33.0), 0),
    marker("Checkpoints", "CpSecurity", (14.0, Y_SEC, -49.75), 90),
    marker("Checkpoints", "CpPrivateLift", (-17.0, Y_SEC, PL[1]), 90),
    marker("Checkpoints", "CpPenthouse", (PL[0] + 4.0, Y_PH, PL[1]), -90),
    marker("Checkpoints", "CpBridge", (22.0, Y_PH, -20.0), -90),
]
S.node("LobbyFight", "Node", parent="Mission", props={
    "script": f'ExtResource("{ALLDONE}")', "parts": paths("../../Encounters/LobbyHolders", "../../Encounters/LobbyEncounter")})
S.node("BowFound", "Node", parent="Mission", props={"script": f'ExtResource("{FLAG}")', "flag": '"hotel_bow_found"'})
S.node("Director", "Node", parent="Mission", props={
    "script": f'ExtResource("{DIRECTOR}")', "mission_title": '"THE ZENITH"',
    "complete_subtitle": '"PRISM is across the bridge"'})
steps = [  # (text, waypoint, condition, encounter, opens)
    ("Take back the lobby", "service", "Mission/LobbyFight", None, "Doors/DoorService"),
    ("The guest lifts are locked down. Take the service lift", "slift", "Lifts/ServiceLift", None, None),
    ("Clear floor twelve", "glift", None, "GuestEncounter", "Lifts/GlassLift"),
    ("Ride the scenic lift up to the Aurora", "aurora", "Lifts/GlassLift", None, None),
    ("Break up Garett's gala", "stairs", None, "AuroraEncounter", "Doors/DoorStairs"),
    ("Take the service stairs up to security", "sec", None, None, None),
    ("Clear the security floor", "plift", None, "SecurityEncounter", "Lifts/PrivateLift"),
    ("Take Garett's lift to the penthouse", "ph", "Lifts/PrivateLift", None, None),
    ("Find Rena", "couch", "Mission/BowFound", None, "Doors/DoorBridge"),
    ("Cross the sky bridge to PRISM", "bridge", None, None, None),
]
for i, (text, w, cond, enc, opens) in enumerate(steps):
    props = {"script": f'ExtResource("{STEP}")', "text": f'"{text}"',
             "waypoint": f'NodePath("../../../Waypoints/{wp[w]}")',
             "checkpoint_spawn": f'NodePath("../../../Checkpoints/{cp[i]}")'}
    if cond:
        props["condition"] = f'NodePath("../../../{cond}")'
    if enc:
        props["encounter"] = f'NodePath("../../../Encounters/{enc}")'
    if opens:
        props["opens"] = f'NodePath("../../../{opens}")'
    if w in ("sec", "bridge"):
        props["reach_radius"] = 3.5
    S.node(f"Step{i + 1}", "Node", parent="Mission/Director", props=props)

S.node("AltitudeFog", "Node", parent=".", props={"script": f'ExtResource("{ALT_FOG}")', "top_density": 0.006,
                                                "haze_density": 0.014, "high_height": 110.0, "low_height": 14.0})
collider("Ground", "Ground", (20, -0.5, -20), (120, 1, 80), surface="tile")

# =======================================================================================
# CULLING: each floor / backdrop shows only where it can be seen from (BackdropCull rects)
# =======================================================================================
def aabb(x0, y0, z0, x1, y1, z1):
    return f"AABB({x0:g}, {y0:g}, {z0:g}, {x1 - x0:g}, {y1 - y0:g}, {z1 - z0:g})"


RIDE_GLASS_LOW = aabb(-24, 34, -1, -16, 62, 7)
RIDE_GLASS_HIGH = aabb(-24, 58, -1, -16, 90, 7)
VIEWS = [aabb(-27, 34, -8, -13, 41, 7), aabb(-11, 34, -53, -3, 41, -37), RIDE_GLASS_LOW, RIDE_GLASS_HIGH,
         aabb(-27, 82, -37, 27, 92, 1), aabb(-29, 118, -53, 61, 128, 6)]
CULLS = {
    FAR: VIEWS,
    NEAR: [aabb(-23, -1, -31, 23, 16, 1)] + VIEWS,
    LEVELS["TowerShell"]: [RIDE_GLASS_LOW, RIDE_GLASS_HIGH],
    LEVELS["Lobby"]: [aabb(-23, -1, -45, 23, 16, 1)],
    LEVELS["ServiceShaft"]: [aabb(13, -1, -51, 21, Y_GUEST + 4, -43)],
    LEVELS["GuestFloor"]: [aabb(-29, 34, -53, 23, 41, 1), aabb(13, 20, -51, 21, 41, -43), RIDE_GLASS_LOW],
    LEVELS["Aurora"]: [aabb(-27, 82, -37, 27, 92, 1), RIDE_GLASS_HIGH, aabb(15, 82, -53, 27, 101, -35)],
    LEVELS["Stairwell"]: [aabb(15, 82, -53, 27, 101, -35), aabb(-27, 82, -37, 27, 92, 1),
                          aabb(-27, 94, -53, 17, 102, -5)],
    LEVELS["Security"]: [aabb(-27, 94, -53, 17, 102, -5), aabb(15, 94, -53, 27, 101, -35)],
    LEVELS["PrivateShaft"]: [aabb(-26, 95, -18, -19, 122, -10)],
    LEVELS["Penthouse"]: [aabb(-29, 118, -53, 61, 128, 6), aabb(-26, 104, -18, -19, 122, -10)],
}
for i, (node, rects) in enumerate(CULLS.items()):
    S.node(f"Cull{i}", "Node", parent=".", props={
        "script": f'ExtResource("{CULL}")', "near_backdrop": f'NodePath("../{node}")', "visible_above": 10000.0,
        "rects": "Array[AABB]([" + ", ".join(rects) + "])"})

# Batchers: each culled subtree gets its own (truly moving boxes are in group "moving").
for node in LEVELS.values():
    S.node("Batcher", parent=node, instance=BATCH, props={"exclude_group": '&"moving"', "small_prop_range": 40.0,
                                                          "prop_range": 70.0, "kit_range": 120.0})
# Big cells for the backdrops: they are seen whole, so fewer, larger batches mean fewer draw calls.
S.node("Batcher", parent=FAR, instance=BATCH, props={"exclude_group": '&"moving"', "kit_range": 600.0,
                                                     "prop_range": 400.0, "small_prop_range": 200.0,
                                                     "cell_size": 120.0})
S.node("Batcher", parent=NEAR, instance=BATCH, props={"exclude_group": '&"moving"', "kit_range": 400.0,
                                                      "prop_range": 260.0, "small_prop_range": 150.0,
                                                      "cell_size": 60.0})
# Post-pass: every NeonBox / KitBuilding inside Outside/ and Levels/ joins group "dynamic" (so the
# main batcher skips it; its subtree's batcher takes it); boxes that really move are "moving" too.
for i, n in enumerate(S.nodes):
    head, _, rest = n.partition("\n")
    if 'parent="' not in head:
        continue
    par = head.split('parent="', 1)[1].split('"', 1)[0]
    if not (par.startswith("Outside") or par.startswith("Levels")):
        continue
    is_box = f'instance=ExtResource("{BOX}")' in head or f'ExtResource("{KIT}")' in rest
    if not is_box:
        continue
    if 'groups=["dynamic"]' in head:
        head = head.replace('groups=["dynamic"]', 'groups=["dynamic", "moving"]')
    elif "groups=" not in head:
        head = head[:-1] + ' groups=["dynamic"]]'
    S.nodes[i] = head + ("\n" + rest if rest else "")
# Floor planes outside the culled subtrees stay in Floors; the city/plaza ones were moved there.
S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH, props={"small_prop_range": 45.0, "prop_range": 80.0})

Path("scenes/levels").mkdir(parents=True, exist_ok=True)
S.write("scenes/levels/hotel_level.tscn")
n_people = sum(1 for n in S.nodes if 'name="Guest' in n and PERSON in n)
print(f"wrote scenes/levels/hotel_level.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings), "
      f"{neon_props.COUNT['props']} props, {n_people} people, {len(S.nodes)} nodes")
