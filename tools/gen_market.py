"""Generates scenes/levels/market_level.tscn: the Night Market (spec 22).

Run from the project root:  PYTHONDONTWRITEBYTECODE=1 python3 tools/gen_market.py
Re-running overwrites the scene, so edit this file, not the .tscn.

Route (forward is -Z):
  U   underpass mouth   x -4..4,    z 14..0      arrive from the Alley's tunnel
  LR  Lantern Row       x -6..6,    z 0..-34     long stall street; side alley west to the pachinko parlour
  PP  Lucky 7 parlour   x -28..-14, z -9..-24    back room (pachinko rows)
  SQ  Market Square     x -32..32,  z -40..-86   lantern tree, stalls, crowds; clinic (W), arms (E), bar (NW)
  BA  back alley        x 16..20,   z -86..-112  stairs up to the noodle-house roof (side task)
  MI  the Neon Mile     x -7..7,    z -86..-176  party street: block party at the Volt, homeless nook
  PL  Plaza gate        z -176..-196            end card
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import neon_gen  # noqa: E402

neon_gen.init(2222)
from neon_gen import *  # noqa: E402,F401,F403
import neon_props  # noqa: E402
from neon_props import prop  # noqa: E402

DIRECTOR = S.ext_res("Script", "res://scripts/missions/mission_director.gd")
STEP = S.ext_res("Script", "res://scripts/missions/mission_step.gd")
SQUAD = S.ext_res("Script", "res://scripts/world/squad.gd")
GRUNT = S.ext_res("PackedScene", "res://scenes/enemies/grunt.tscn")
FIRE = S.ext_res("Script", "res://scripts/world/fire_fx.gd")
FLICKER = S.ext_res("Script", "res://scripts/world/flicker.gd")
VEHICLE = S.ext_res("Script", "res://scripts/props/vehicle_prop.gd")
SPAWN_DOOR = S.ext_res("Script", "res://scripts/world/spawn_door.gd")
CROWD = S.ext_res("Script", "res://scripts/world/crowd.gd")
PERSON = S.ext_res("Script", "res://scripts/world/crowd_person.gd")
INTERACT = S.ext_res("Script", "res://scripts/market/interactable.gd")
SHOP = S.ext_res("Script", "res://scripts/market/shop_counter.gd")
COLLECT = S.ext_res("Script", "res://scripts/market/collectible.gd")
COMMOTION = S.ext_res("Script", "res://scripts/market/commotion.gd")
FLAG = S.ext_res("Script", "res://scripts/market/flag_condition.gd")
ALLDONE = S.ext_res("Script", "res://scripts/market/all_done.gd")
SPEAKERS = S.ext_res("Script", "res://scripts/market/speaker_music.gd")
DROPS = S.ext_res("Script", "res://scripts/market/cred_drops.gd")

# --- Palettes (spec 22) ----------------------------------------------------------------
PINK, AMBER, ORANGE = hexc("ff4fa3"), hexc("ffb13b"), hexc("ff7a3d")   # the market (district palette)
GOLD = hexc("ffd36b")
LANTERN = hexc("ff8a5a")
WARM = hexc("ffc27a")
TEAL = hexc("2ee6c8")
CYAN = hexc("33e0ff")
VIOLET, HOTPINK, GREEN = hexc("b026ff"), hexc("ff2e9a"), hexc("4dff6a")  # the Neon Mile (club palette)
CLINIC = hexc("7fe8ff")
ARMS = hexc("ff5a2a")
BAR = hexc("ffb35c")
WALL_MK = hexc("8a4a6a")       # market building lines: dusky rose
WALL_MILE = hexc("5a3a8c")     # Mile building lines: violet
SILVA = hexc("33e0ff")         # Silva men: cyan against the warm market
BYSTANDER = hexc("e8dcc0")     # armed but not with Garett: bone white
WHITE = hexc("e6ecff")
SODIUM = hexc("ffb347")

FACE_N, FACE_S, FACE_W, FACE_E = 0, 180, 90, -90  # prop yaw: front faces -Z / +Z / -X / +X
R = neon_gen.rng
PR = random.Random(2223)  # people (kept apart so layout tweaks don't reshuffle the crowd)

S.node("Market", "Node3D", parent=None, groups=["navigation_source"])
for g in ("Floors", "Ground", "Buildings", "Interiors", "Dressing", "Signs", "Lights", "People", "Waypoints",
          "Checkpoints", "Encounters", "Zones", "Mission", "Story"):
    group(g)


# --- Helpers (from gen_alley.py) -----------------------------------------------------------
def bldg(x0, x1, z0, z1, h, faces, col=WALL_MK, style="shop", accent=GOLD, lit=0.4, parent="Buildings"):
    kit(parent, "Bldg", ((x0 + x1) / 2, 0, (z0 + z1) / 2), (x1 - x0, h, z1 - z0), col, style,
        faces=faces, accent=accent, lit=lit)


def row(x0, x1, z0, z1, along, faces, heights=(10, 16), seg=(6, 10), first=0, last=0, **kw):
    a0, a1 = (x0, x1) if along == "x" else (z0, z1)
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


def cable_pts(a, b, sag, segs):
    pts = []
    for i in range(segs + 1):
        t = i / segs
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t),
                    a[2] + (b[2] - a[2]) * t))
    return pts


def cable(parent, a, b, sag=0.6, color=(0.3, 0.3, 0.4), segs=6):
    pts = cable_pts(a, b, sag, segs)
    for p, q in zip(pts, pts[1:]):
        mid = tuple((p[i] + q[i]) / 2 for i in range(3))
        dx, dy, dz = q[0] - p[0], q[1] - p[1], q[2] - p[2]
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        yaw = math.degrees(math.atan2(-dx, -dz))
        pitch = math.degrees(math.atan2(dy, math.hypot(dx, dz)))
        box(parent, "Cable", (mid[0], mid[1] - 0.015, mid[2]), (0.03, 0.03, ln), color,
            rot=(pitch, yaw, 0), collide=False, thickness=0.004)


def lantern_line(a, b, sag=0.8, every=2.0, cols=(PINK, AMBER), glow=LANTERN, light_every=0, parent="Dressing"):
    """A cable strung between two points with paper lanterns hanging along it."""
    cable(parent, a, b, sag, color=(0.35, 0.25, 0.3), segs=8)
    ln = math.dist(a, b)
    n = max(1, int(ln / every))
    for i in range(1, n):
        t = i / n
        x = a[0] + (b[0] - a[0]) * t
        z = a[2] + (b[2] - a[2]) * t
        y = a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t)
        prop(parent, "lantern", (x, y, z), rot=(0, R.uniform(0, 90), 0), color=cols[i % len(cols)], glow=glow,
             scale=0.75)
        if light_every and i % light_every == 0:
            omni("Lights", (x, y - 0.8, z), LANTERN, 0.9, 7)


def sign(parent, text, pos, yaw, color, size=1.0, energy=1.5, outline=True):
    """Glowing text (Label3D, unshaded) like a neon tube sign; faces +Z rotated by yaw."""
    c = tuple(v * energy for v in color)
    props = {"transform": xf(pos, (0, yaw, 0)), "text": f'"{text}"', "font_size": 96,
             "pixel_size": round(0.006 * size, 5), "modulate": f"Color({fmt(c)}, 1)", "shaded": "false",
             "double_sided": "false", "outline_size": 18 if outline else 0,
             "outline_modulate": f"Color({fmt(tuple(v * 0.35 for v in color))}, 1)",
             "texture_filter": 4, "render_priority": 1}
    return S.node("Sign", "Label3D", parent=parent, props=props)


def sign_board(parent, text, pos, yaw, color, w, h, frame=None, size=1.0, light=True):
    """A framed sign board on a wall: dark panel, glowing border, glowing text; pos = centre."""
    rad = math.radians(yaw)
    fx, fz = math.sin(rad), math.cos(rad)          # the board's facing (+Z rotated)
    rx, rz = math.cos(rad), -math.sin(rad)         # its right
    frame = frame or color
    box(parent, "Board", (pos[0], pos[1] - h / 2, pos[2]), (w, h, 0.12), tuple(v * 0.5 for v in frame),
        rot=(0, yaw, 0), collide=False, panel=0.0)
    for s in (-1, 1):
        box(parent, "BoardEdge", (pos[0] + rx * s * w / 2 + fx * 0.07, pos[1] - h / 2, pos[2] + rz * s * w / 2 + fz * 0.07),
            (0.05, h, 0.04), frame, rot=(0, yaw, 0), glow=True, collide=False)
        box(parent, "BoardEdge", (pos[0] + fx * 0.07, pos[1] + (h / 2 - 0.05 if s > 0 else -h / 2), pos[2] + fz * 0.07),
            (w, 0.05, 0.04), frame, rot=(0, yaw, 0), glow=True, collide=False)
    sign("Signs", text, (pos[0] + fx * 0.1, pos[1], pos[2] + fz * 0.1), yaw, color, size)
    if light:
        omni("Lights", (pos[0] + fx * 1.2, pos[1], pos[2] + fz * 1.2), color, 0.8, 6)


def grunt(parent, name, pos, yaw, color=SILVA, kind="gun", variant="grunt", pose="guard", neutral=True,
          patrol=None, bystander=False, accessories=None, unaware=False):
    props = {"transform": xf(pos, (0, yaw, 0)), "faction_color": f"Color({fmt(color)}, 1)",
             "variant": f'"{variant}"', "weapon_kind": f'"{kind}"', "idle_pose": f'"{pose}"'}
    if neutral:
        props["neutral"] = "true"
    if unaware:
        props["unaware"] = "true"
    if bystander:
        props["bystander"] = "true"
    if patrol:
        props["patrol"] = "PackedVector3Array(" + ", ".join(fmt((x, 0, z)) for x, z in patrol) + ")"
    if accessories is not None:
        props["accessories"] = "Array[String]([" + ", ".join(f'"{a}"' for a in accessories) + "])"
    return S.node(name, parent=parent, instance=GRUNT, props=props)


def lines(*ls):
    return "Array[String]([" + ", ".join(f'"{l}"' for l in ls) + "])"


def squad(name, alert_lines, speaker="SILVA", parent="Encounters"):
    props = {"script": f'ExtResource("{SQUAD}")', "on_alert_lines": lines(*alert_lines),
             "chatter_speaker": f'"{speaker}"'}
    return f"{parent}/" + S.node(name, "Node3D", parent=parent, props=props)


def spawn_door(enc, name, pos, yaw, width=1.6, walk_out=2.2, frame=WALL_MILE, leaf=hexc("6a5a8a")):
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


def door_encounter(area, count, color, doors, stagger=0.8, **kw):
    """One group of `count` enemies that file out of `doors` [(name, pos, yaw, walk_out)] ahead.
    Started by the area's Commotion (no trigger volume: far away, under the floor)."""
    extra = kw.pop("extra", {})
    extra.update({"stagger": stagger, "route_forward": "Vector3(0, 0, -1)", "min_ahead": 6.0,
                  "first_delay": 1.2})
    encounter(area, [count], color, (0, -50, 0), (1, 1, 1), [], extra=extra, **kw)
    enc = f"Encounters/{area}Encounter"
    for name, pos, yaw, walk in doors:
        spawn_door(enc, name, pos, yaw, walk_out=walk)
    return enc


def npc(parent, name, pos, yaw, color, talking=False, sitting=False, outfit=None):
    """A shopkeeper or bar patron: a CrowdPerson that never runs (the Indoors crowd ticks it at a
    limited rate, so it costs less than a StoryNPC with its own rig process)."""
    props = {"transform": xf(pos, (0, yaw, 0)), "script": f'ExtResource("{PERSON}")', "color": f"Color({fmt(color)}, 1)",
             "role": '"sit"' if sitting else ('"talk"' if talking else '"idle"'), "stays": "true"}
    if outfit is not None:
        props["outfit"] = "Array[String]([" + ", ".join(f'"{a}"' for a in outfit) + "])"
    return S.node(name, "Node3D", parent=INDOORS, props=props)


def interactable(parent, name, pos, yaw, prompt, radius=2.2, enabled=True):
    props = {"transform": xf(pos, (0, yaw, 0)), "script": f'ExtResource("{INTERACT}")', "prompt": f'"{prompt}"',
             "radius": radius}
    if not enabled:
        props["enabled"] = "false"
    return S.node(name, "Node3D", parent=parent, props=props)


def shop_counter(name, pos, yaw, shop, title, greeting, accent):
    return S.node(name, "Node3D", parent="Story", props={
        "transform": xf(pos, (0, yaw, 0)), "script": f'ExtResource("{SHOP}")', "shop": f'"{shop}"',
        "shop_title": f'"{title}"', "greeting": f'"{greeting}"', "accent": f"Color({fmt(accent)}, 1)",
        "prompt": f'"{title}"', "radius": 2.4})


def stairs(parent, x0, x1, z_low, z_high, h, color, steps=None):
    """A visual flight of steps rising from z_low (y 0) to z_high (y h), with a walkable ramp."""
    run = abs(z_high - z_low)
    n = steps or max(4, int(h / 0.3))
    dz = (z_high - z_low) / n
    for i in range(n):
        z = z_low + dz * (i + 0.5)
        box(parent, "Step", ((x0 + x1) / 2, 0, z), (x1 - x0, h * (i + 1) / n, abs(dz)), color, collide=False,
            panel=0.0, surface="metal")
    ang = math.degrees(math.atan2(h, run))
    sgn = -1 if z_high > z_low else 1
    collider("StairRamp", parent, ((x0 + x1) / 2, h / 2 - 0.08, (z_low + z_high) / 2),
             (x1 - x0, 0.2, math.hypot(run, h)), rot=(sgn * ang, 0, 0), surface="metal")


def color_civ():
    h = PR.random()
    return hsv(h, PR.uniform(0.3, 0.6), 1.0)


def hsv(h, s, v):
    import colorsys
    return colorsys.hsv_to_rgb(h, s, v)


INDOORS = "People/" + S.node("Indoors", "Node3D", parent="People", props={"script": f'ExtResource("{CROWD}")'},
                             groups=["dynamic"])

# =======================================================================================
# GROUND + FLOORS (wet asphalt for streets/square, grid for sidewalks, grid variants inside)
# =======================================================================================
collider("Ground", "Ground", (0, -0.5, -90), (140, 1, 230), surface="concrete")
floor_plane("UnderpassFloor", -4, 4, 0, 14, TEAL, TEAL, paving=1, surface="concrete")
floor_plane("RowFloor", -6, 6, -40, 0, AMBER, PINK, paving=1, surface="concrete")
floor_plane("PachinkoAlleyFloor", -14, -6, -18, -14, PINK, AMBER, paving=1, surface="concrete")
floor_plane("SquareFloor", -32, 32, -86, -40, PINK, AMBER, paving=1, surface="concrete")
floor_plane("BackAlleyFloor", 16, 20, -112, -86, ORANGE, PINK, paving=1, surface="concrete")
floor_plane("MileRoad", -4.5, 4.5, -176, -86, VIOLET, HOTPINK, paving=1, surface="concrete")
floor_plane("MileWalkW", -7, -4.5, -176, -86, VIOLET, HOTPINK, energy=0.45, cell=1.25, surface="concrete")
floor_plane("MileWalkE", 4.5, 7, -176, -86, HOTPINK, VIOLET, energy=0.45, cell=1.25, surface="concrete")
floor_plane("PlazaFloor", -22, 22, -200, -176, GOLD, WHITE, paving=1, surface="concrete")

# =======================================================================================
# U: THE UNDERPASS MOUTH (arrive from the Alley)
# =======================================================================================
TCOL = hexc("2a6a66")
for x in (-4.25, 4.25):
    box("Buildings", "TunnelWall", (x, 0, 7.5), (0.5, 5.0, 15.0), TCOL, panel=0.35, surface="concrete")
box("Buildings", "TunnelCeiling", (0, 5.0, 7.5), (9.0, 0.4, 15.0), TCOL, panel=0.4)
box("Buildings", "TunnelMass", (0, 5.4, 7.5), (20.0, 8.0, 15.0), TCOL, collide=False)
box("Buildings", "TunnelBack", (0, 0, 14.6), (8.0, 5.0, 0.4), (0.05, 0.06, 0.07))
for z in (12.0, 7.5, 3.0):
    prop("Dressing", "tunnel_light", (0, 4.8, z), rot=(0, 90, 0), color=TCOL, glow=TEAL)
omni("Lights", (0, 4.2, 9.0), TEAL, 0.8, 8)
omni("Lights", (0, 4.2, 3.0), TEAL, 0.6, 7)
box("Buildings", "PortalFace", (-10.0, 0, -0.2), (12.0, 9.0, 0.4), TCOL, panel=0.4)
box("Buildings", "PortalFace", (10.0, 0, -0.2), (12.0, 9.0, 0.4), TCOL, panel=0.4)
box("Buildings", "PortalTop", (0, 5.0, -0.2), (8.4, 4.0, 0.4), TCOL, panel=0.4)
prop("Dressing", "trash_bags", (-3.3, 0, 5.0), rot=(0, 40, 0), color=hexc("6a4a8a"))
prop("Dressing", "cardboard_boxes", (3.2, 0, 9.5), rot=(0, 10, 0), color=hexc("6a4a8a"))

# =======================================================================================
# LR: LANTERN ROW (the long stall street into the square)
# =======================================================================================
row(-14, -6, -14, 0, "z", PX, heights=(9, 14), first=NZ)
row(-14, -6, -34, -18, "z", PX, heights=(9, 14), last=PZ)
row(6, 14, -34, 0, "z", NX, heights=(9, 15))
prop("Dressing", "torii_gate", (0, 0, -2.0), color=PINK, glow=GOLD)
sign("Signs", "NIGHT MARKET", (0, 4.75, -1.6), 0, GOLD, size=1.1)
for x in (-3.2, 3.2):
    prop("Dressing", "lantern", (x, 4.5, -2.0), color=PINK, glow=LANTERN)
ROW_STALLS = [(-4.3, z, FACE_E) for z in (-5.5, -10.5, -22.5, -28.0)] + [(4.3, z, FACE_W) for z in (-6.0, -11.5, -17.0, -22.5, -28.5)]
PRODUCE = ["produce_crate", "produce_melons", "produce_pile"]


GOODS = [AMBER, ORANGE, hexc("ffe14d"), GREEN, CYAN, PINK]


def stall(x, z, yaw, col, glow=GOLD, produce=False):
    """A market stall with goods on the counter. The produce props are line-heavy (~8k line
    triangles each), so only a few stalls get one; the rest get cheap glowing boxes."""
    prop("Dressing", "market_stall", (x, 0, z), rot=(0, yaw, 0), color=col, glow=glow)
    fx, fz = -math.sin(math.radians(yaw)), -math.cos(math.radians(yaw))  # the stall's front (-Z rotated)
    rx, rz = math.cos(math.radians(yaw)), -math.sin(math.radians(yaw))
    if produce:
        prop("Dressing", R.choice(PRODUCE[:2]), (x + rx * 0.65 + fx * 0.22, 1.06, z + rz * 0.65 + fz * 0.22),
             rot=(0, yaw + R.uniform(-8, 8), 0), color=R.choice(GOODS[:3]), collide=False)
    for d in ((-0.9, -0.3, 0.3) if produce else (-0.9, -0.3, 0.3, 0.9)):
        w, h = R.uniform(0.25, 0.45), R.uniform(0.1, 0.3)
        box("Dressing", "Goods", (x + rx * d + fx * 0.2, 1.06, z + rz * d + fz * 0.2), (w, h, 0.35),
            R.choice(GOODS), rot=(0, yaw + R.uniform(-10, 10), 0), collide=False, glow=R.random() < 0.3)


for i, (x, z, yaw) in enumerate(ROW_STALLS):
    stall(x, z, yaw, PINK if R.random() < 0.6 else ORANGE, produce=i % 2 == 0)
for z in range(-4, -36, -5):
    lantern_line((-6.0, 6.2, z + R.uniform(-0.5, 0.5)), (6.0, 6.0, z + R.uniform(-0.5, 0.5)), sag=0.9,
                 light_every=0)
for z in (-6, -16, -26):
    omni("Lights", (0, 4.5, z), LANTERN, 1.3, 11)
omni("Lights", (0, 2.5, -11), PINK, 0.6, 8)
# Signs down the row: vertical blades and boards.
for x, z, yaw, txt, col in ((-6.0, -8.0, FACE_E, "RAMEN", ORANGE), (6.0, -14.0, FACE_W, "TEA", GREEN),
                            (-6.0, -26.0, FACE_E, "TOYS", CYAN), (6.0, -26.0, FACE_W, "FISH", PINK)):
    prop("Signs", "neon_sign_vertical", (x, 5.0, z), rot=(0, yaw, 0), color=col, glow=col)
    sign("Signs", txt, (x + (0.12 if x < 0 else -0.12), 3.2, z), 90 if x < 0 else -90, col, size=0.7)
prop("Dressing", "noodle_cart", (2.2, 0, -33.0), rot=(0, 200, 0), color=ORANGE, glow=GOLD)
steam("Dressing", (2.2, 1.4, -33.0), 0.2)
for x, z in ((-5.4, -15.0), (5.3, -2.5), (-5.2, -32.5)):
    prop("Dressing", R.choice(["crate_stack", "cardboard_boxes"]), (x, 0, z), rot=(0, R.uniform(0, 90), 0),
         color=hexc("8a5a6a"))
prop("Dressing", "produce_pile", (-5.6, 0, -19.5), rot=(0, 90, 0), color=AMBER)

# Side alley west to the pachinko parlour (a back room off the row).
sign_board("Signs", "LUCKY 7", (-10.0, 4.6, -13.9), 180 + 0, PINK, 3.2, 0.9, frame=AMBER, size=1.0)
cable("Dressing", (-14, 5.5, -14), (-6, 5.8, -18), 0.5)
prop("Dressing", "ac_unit", (-13.9, 3.2, -16.0), rot=(0, FACE_E, 0), color=WALL_MK)
omni("Lights", (-10, 3.0, -16), PINK, 0.8, 7)
# Pachinko parlour interior: rows of machines, low ceiling, loud colour.
PP = (-28.0, -14.0, -24.0, -9.0)
shell("Interiors", PP[0], PP[1], PP[2], PP[3], 4.2, hexc("8a3a7a"), door=("e", -17.6, -14.4), accent=PINK,
      lit=0.4)
floor_plane("PachinkoFloor", PP[0], PP[1], PP[2], PP[3], PINK, CYAN, energy=0.35, cell=0.8, surface="tile")
for zr in (-12.0, -16.5, -21.0):
    for i in range(6):
        x = -26.0 + i * 1.6
        box("Interiors", "Pachinko", (x, 0, zr), (1.2, 1.8, 0.6), hexc("ff6fd0"), panel=0.25)
        box("Interiors", "PachinkoFace", (x, 0.9, zr - 0.31), (0.9, 0.7, 0.02),
            hsv(PR.random(), 0.8, 1.0), glow=True, collide=False)
        box("Interiors", "PachinkoFace", (x, 0.9, zr + 0.31), (0.9, 0.7, 0.02),
            hsv(PR.random(), 0.8, 1.0), glow=True, collide=False)
for zr in (-12.0, -16.5, -21.0):
    omni("Lights", (-22.0, 3.2, zr), hsv(PR.random(), 0.7, 1.0), 0.9, 6)
sign("Signs", "JACKPOT", (-27.7, 2.9, -16.5), 90, GOLD, size=1.0)
surface_area("PachinkoTile", PP[0], PP[1], PP[2], PP[3], "tile")

# =======================================================================================
# SQ: THE MARKET SQUARE
# =======================================================================================
SQ = (-32.0, 32.0, -86.0, -40.0)
CX, CZ = 0.0, -63.0
# South side (faces the square), split by the row.
row(-40, -14, -40, -34, "x", NZ, heights=(9, 13))
row(14, 40, -40, -34, "x", NZ, heights=(9, 13))
bldg(-14, -6.1, -40, -34.1, 13.0, NZ | PX)   # row corners facing the square
bldg(6.1, 14, -40, -34.1, 12.0, NZ | NX)
# West side: the clinic (interior) in the middle.
row(-40, -32, -52, -40, "z", PX, heights=(9, 13))
row(-40, -32, -86, -66, "z", PX, heights=(9, 13))
# East side: the arms dealer (interior) in the middle.
row(32, 40, -52, -40, "z", NX, heights=(9, 13))
row(32, 40, -86, -66, "z", NX, heights=(9, 13))
# North side: bar (interior, NW), a block, the Mile gap, a block, the back alley gap, the noodle house.
row(-40, -34, -110, -86, "z", 0, heights=(10, 14))  # behind the bar: no facade
bldg(-12.0, -7.1, -106.1, -86.1, 14.0, PZ | PX, col=WALL_MK)
bldg(7.1, 16.0, -104, -86.1, 13.0, PZ | NX | PX, col=WALL_MK)
NOODLE = (20.0, 32.0, -104.0, -86.0)  # its roof (y 6) is the side-task spot
ROOF_Y = 6.0
bldg(NOODLE[0] + 0.05, NOODLE[1], NOODLE[2], NOODLE[3] - 0.05, ROOF_Y, PZ | NX, col=hexc("9a5a4a"), accent=WARM,
     lit=0.55)
bldg(32.0, 40.0, -104, -86.1, 12.0, PZ)
bldg(-34.0, -22.1, -112, -106.2, 10.0, 0)  # behind the bar
bldg(16.0, 34.0, -116, -112.0, 12.0, PZ)    # closes the back alley
# Fill behind the square's west/east interiors.
bldg(-50.0, -46.1, -66, -52, 9.0, 0)
bldg(46.1, 50.0, -66, -52, 9.0, 0)

# The lantern tree: an octagonal pool, a tall column, lantern strings radiating to the facades.
for i in range(8):
    a = math.radians(i * 45 + 22.5)
    r = 4.4
    box("Dressing", "PoolRim", (CX + math.cos(a) * r, 0, CZ + math.sin(a) * r), (3.7, 0.55, 0.45),
        hexc("c87a5a"), rot=(0, -math.degrees(a) + 90, 0), panel=0.0, surface="concrete")
box("Dressing", "PoolWater", (CX, 0.02, CZ), (8.2, 0.05, 8.2), (0.08, 0.2, 0.25), collide=False, thickness=0.004)
box("Dressing", "Column", (CX, 0, CZ), (1.3, 10.5, 1.3), hexc("d08a5a"), panel=0.6)
for y in (2.4, 5.0, 7.6, 10.2):
    box("Dressing", "ColumnRing", (CX, y, CZ), (1.7, 0.12, 1.7), GOLD, glow=True, collide=False)
for i in range(8):
    a = math.radians(i * 45)
    prop("Dressing", "lantern", (CX + math.cos(a) * 1.4, 10.0, CZ + math.sin(a) * 1.4), color=PINK, glow=LANTERN)
omni("Lights", (CX, 9.0, CZ), LANTERN, 2.5, 22)
omni("Lights", (CX, 2.0, CZ), GOLD, 1.2, 9)
TREE_TOP = (CX, 10.5, CZ)
ANCHORS = [(-31.8, 9.5, -46), (-31.8, 9.0, -72), (-20, 9.5, -40.1), (20, 9.5, -40.1), (31.8, 9.5, -47),
           (31.8, 9.0, -74), (-20, 9.0, -86.0), (24, 6.2, -86.0)]
for a in ANCHORS:
    lantern_line(TREE_TOP, a, sag=1.6, every=3.0, cols=(PINK, AMBER, ORANGE), light_every=0)

# Stalls: a ring around the tree facing out, plus rows along the west/east sides.
for i, ang in enumerate((30, 60, 120, 150, 210, 240, 300, 330)):
    a = math.radians(ang)
    r = 12.5
    x, z = CX + math.cos(a) * r, CZ + math.sin(a) * r
    yaw = math.degrees(math.atan2(-math.cos(a), -math.sin(a))) + 180  # front faces away from the tree
    stall(x, z, yaw, [PINK, ORANGE, AMBER][i % 3])
SIDE_STALLS = [(-27.5, z, FACE_E) for z in (-46.0, -51.0, -68.0, -74.0, -80.0)] + \
              [(27.5, z, FACE_W) for z in (-46.0, -51.0, -68.0, -74.0, -80.0)]
for x, z, yaw in SIDE_STALLS:
    stall(x, z, yaw, PINK if x < 0 else ORANGE)
# Food corner (SE): noodle carts and tables with people eating.
for x, z, yaw in ((23.0, -44.0, 160), (-23.0, -44.0, 200)):
    prop("Dressing", "noodle_cart", (x, 0, z), rot=(0, yaw, 0), color=ORANGE, glow=GOLD)
    steam("Dressing", (x, 1.4, z), 0.2)
TABLES = [(13.0, -45.5), (18.5, -46.0), (-13.0, -45.5), (-18.5, -46.0)]
for x, z in TABLES:
    prop("Dressing", "picnic_table", (x, 0, z), rot=(0, 90, 0), color=hexc("c88a5a"))
for x, z in ((22.0, -84.0), (-1.0, -84.5), (-8.0, -42.5), (9.0, -42.0)):
    prop("Dressing", "vending_machine", (x, 0, z), rot=(0, 0 if z < -60 else 180, 0), color=PINK, glow=CYAN)
for x, z in ((-29.0, -62.5), (29.0, -63.0), (5.0, -84.5)):
    prop("Dressing", "street_bin", (x, 0, z), color=PINK)
for x, z, yaw in ((-30.5, -84.0, 30), (30.0, -42.0, 120)):
    prop("Dressing", "crate_stack", (x, 0, z), rot=(0, yaw, 0), color=hexc("8a5a6a"))
# Square signs and adverts on the facades.
sign_board("Signs", "CHROME SAINT  BIONICS", (-32.1, 6.2, -59.0), 90, CLINIC, 8.0, 1.2, size=1.1)
sign_board("Signs", "IRONHOUSE ARMS", (32.1, 6.2, -59.0), -90, ARMS, 7.0, 1.2, size=1.2)
sign_board("Signs", "THE DROWNED LANTERN", (-23.0, 5.6, -85.9), 0, BAR, 8.0, 1.1, size=1.0)
sign_board("Signs", "NOODLE HOUSE", (26.0, 4.8, -85.9), 0, WARM, 5.5, 1.0, size=1.0)
sign_board("Signs", "NEURO-SODA  - THINK FASTER", (-26.0, 10.5, -40.05), 180, GREEN, 9.0, 1.6, frame=CYAN, size=1.0)
sign_board("Signs", "SYNTH SAKE", (25.0, 11.0, -40.05), 180, PINK, 6.0, 1.6, frame=AMBER, size=1.4)
sign_board("Signs", "SLEEP IS FOR THE DEAD", (-36.0 + 4.05, 11.5, -77.0), 90, VIOLET, 7.0, 1.2, frame=PINK, size=0.9)
sign_board("Signs", "KAIJU NOODLES", (31.95, 11.0, -78.0), -90, ORANGE, 6.0, 1.4, size=1.2)
prop("Signs", "neon_sign_vertical", (-12.0, 7.5, -85.9), rot=(0, FACE_S, 0), color=GREEN, glow=GREEN, scale=1.6)
prop("Signs", "neon_sign_vertical", (16.0, 7.0, -85.9), rot=(0, FACE_S, 0), color=CYAN, glow=CYAN, scale=1.6)
# Square light pools.
for x, z, c in ((-22, -50, LANTERN), (22, -50, LANTERN), (-22, -76, PINK), (22, -76, ORANGE), (0, -45, GOLD),
                (0, -81, GOLD), (-14, -63, AMBER), (14, -63, AMBER)):
    omni("Lights", (x, 4.2, z), c, 1.1, 12)
# The Mile gate on the square's north side.
box("Dressing", "MileGateL", (-7.0, 0, -86.4), (0.6, 8.0, 0.6), VIOLET, panel=0.5)
box("Dressing", "MileGateR", (7.0, 0, -86.4), (0.6, 8.0, 0.6), VIOLET, panel=0.5)
box("Dressing", "MileGateTop", (0, 7.0, -86.4), (14.6, 1.4, 0.4), VIOLET, panel=0.3)
sign("Signs", "NEON MILE", (0, 7.7, -86.15), 0, HOTPINK, size=1.6)
omni("Lights", (0, 6.0, -85.0), HOTPINK, 1.2, 10)

# --- The bionics clinic (west) ------------------------------------------------------------
CL = (-46.0, -32.0, -66.0, -52.0)
shell("Interiors", CL[0], CL[1], CL[2], CL[3], 4.5, hexc("4a8a9a"), door=("e", -61.0, -57.0),
      outside={"e": "shop"}, accent=CLINIC, lit=0.5, clear={"e": (-61.2, -56.8, 3.4)})
floor_plane("ClinicFloor", CL[0], CL[1], CL[2], CL[3], CLINIC, WHITE, energy=0.3, cell=1.0, surface="tile")
surface_area("ClinicTile", CL[0], CL[1], CL[2], CL[3], "tile")
box("Interiors", "ClinicCounter", (-39.5, 0, -59.0), (0.9, 1.05, 5.0), CLINIC, panel=0.3)
box("Interiors", "ClinicCounterTop", (-39.5, 1.05, -59.0), (1.1, 0.05, 5.2), CLINIC, collide=False)
box("Interiors", "ClinicCounterStrip", (-38.98, 0.9, -59.0), (0.04, 0.05, 5.0), CLINIC, glow=True, collide=False)
for z in (-57.6, -60.4):  # holo screens on the counter
    box("Interiors", "Holo", (-39.6, 1.1, z), (0.04, 0.5, 0.8), CLINIC, glow=True, collide=False, rot=(0, 0, -15))
for z in (-53.5, -56.0, -62.0, -64.5):  # anatomy charts and arm schematics on the walls
    box("Interiors", "Chart", (-45.72, 1.4, z), (0.04, 1.4, 1.0), hsv(0.52, 0.5, 0.7), collide=False, panel=0.2)
    box("Interiors", "ChartGlow", (-45.68, 1.8, z), (0.02, 0.5, 0.6), CLINIC, glow=True, collide=False)
for x in (-44.0, -41.0, -36.0):  # ceiling strip lights
    box("Interiors", "CeilStrip", (x, 4.38, -59.0), (0.12, 0.05, 6.0), WHITE, glow=True, collide=False)
for z in (-54.0, -64.0):
    box("Interiors", "ImplantCase", (-35.0, 0, z), (2.2, 1.2, 0.8), CLINIC, panel=0.3)
    for k in range(4):
        box("Interiors", "Implant", (-35.8 + k * 0.5, 1.25, z), (0.18, 0.18, 0.18), hsv(0.5 + k * 0.05, 0.6, 1.0),
            glow=True, collide=False)
box("Interiors", "SurgeryChair", (-43.5, 0, -55.0), (1.0, 0.7, 2.2), WHITE, panel=0.3)
box("Interiors", "SurgeryBack", (-43.5, 0.7, -54.2), (1.0, 0.8, 0.3), WHITE, rot=(-25, 0, 0), collide=False)
box("Interiors", "SurgeryLamp", (-43.5, 3.6, -55.0), (1.2, 0.08, 0.6), WHITE, glow=True, collide=False)
spot("Lights", (-43.5, 3.5, -55.0), (-90, 0, 0), WHITE, 2.0, 5, 40)
box("Interiors", "XRay", (-45.7, 1.2, -61.0), (0.1, 1.6, 2.4), CLINIC, glow=True, collide=False)
prop("Interiors", "server_rack", (-45.3, 0, -64.5), rot=(0, FACE_E, 0), color=CLINIC, glow=CLINIC)
omni("Lights", (-39.0, 3.6, -59.0), CLINIC, 1.4, 10)
omni("Lights", (-35.0, 3.6, -55.0), WHITE, 0.6, 6)
sign("Signs", "CHROME SAINT", (-45.7, 3.2, -59.0), 90, CLINIC, size=0.9)
npc(None, "DocVex", (-41.4, 0, -59.0), FACE_E, CLINIC, talking=True, outfit=["Visor", "Collar"])
shop_counter("ClinicShop", (-38.6, 0, -59.0), FACE_E, "bionics", "CHROME SAINT BIONICS",
             "Doc Vex: Crash rattled your hardware. I can patch some of it. Not cheap.", CLINIC)

# --- The arms dealer (east) ---------------------------------------------------------------
AR = (32.0, 46.0, -66.0, -52.0)
shell("Interiors", AR[0], AR[1], AR[2], AR[3], 4.5, hexc("8a5a3a"), door=("w", -61.0, -57.0),
      outside={"w": "shop"}, accent=ARMS, lit=0.4, clear={"w": (-61.2, -56.8, 3.4)})
floor_plane("ArmsFloor", AR[0], AR[1], AR[2], AR[3], ARMS, AMBER, energy=0.3, cell=1.5, surface="tile")
surface_area("ArmsTile", AR[0], AR[1], AR[2], AR[3], "tile")
box("Interiors", "ArmsCounter", (39.5, 0, -59.0), (0.9, 1.05, 6.0), ARMS, panel=0.3)
box("Interiors", "ArmsGlass", (39.5, 1.05, -59.0), (1.0, 0.06, 6.2), AMBER, collide=False)
box("Interiors", "ArmsStrip", (38.98, 0.9, -59.0), (0.04, 0.05, 6.0), ARMS, glow=True, collide=False)
for z in (-57.0, -59.0, -61.0):  # guns in the glass counter
    box("Interiors", "CaseGun", (39.5, 1.12, z), (0.4, 0.06, 0.12), AMBER, glow=True, collide=False, rot=(0, 20, 0))
for x in (34.5, 37.0, 42.5):
    box("Interiors", "CeilStrip", (x, 4.38, -59.0), (0.12, 0.05, 6.0), WARM, glow=True, collide=False)
for zz in range(-55, -64, -2):
    box("Interiors", "Rack", (45.7, 1.0, zz), (0.12, 1.8, 1.6), ARMS, panel=0.25)
    for k in range(3):
        box("Interiors", "RackGun", (45.55, 1.3 + k * 0.45, zz), (0.06, 0.12, 1.1), AMBER, glow=True, collide=False)
for x in (34.0, 36.5):
    prop("Interiors", "crate_stack", (x, 0, -64.6), rot=(0, 0, 0), color=ARMS)
box("Interiors", "Target", (33.0, 1.0, -53.0), (1.2, 1.6, 0.1), ARMS, panel=0.25)
omni("Lights", (39.0, 3.6, -59.0), ARMS, 1.3, 10)
omni("Lights", (44.0, 3.4, -59.0), AMBER, 0.8, 6)
sign("Signs", "IRONHOUSE", (45.6, 3.3, -59.0), -90, ARMS, size=0.9)
npc(None, "Brann", (41.4, 0, -59.0), FACE_W, ARMS, talking=True, outfit=["Beanie", "Scarf"])
shop_counter("ArmsShop", (38.6, 0, -59.0), FACE_W, "arms", "IRONHOUSE ARMS",
             "Brann: Lost your guns? Everyone loses their guns. I sell them back.", ARMS)

# --- The bar (north-west): no combat, information and allies ------------------------------
BA_ = (-34.0, -12.0, -106.0, -86.0)
shell("Interiors", BA_[0], BA_[1], BA_[2], BA_[3], 4.2, hexc("8a6a4a"), door=("s", -25.0, -21.0),
      outside={"s": "shop"}, accent=BAR, lit=0.45, clear={"s": (-25.2, -20.8, 3.4)})
floor_plane("BarFloor", BA_[0], BA_[1], BA_[2], BA_[3], BAR, TEAL, energy=0.25, cell=1.5, surface="wood")
surface_area("BarWood", BA_[0], BA_[1], BA_[2], BA_[3], "wood")
for i in range(4):
    prop("Interiors", "bar_counter", (-28.0 + i * 3.1, 0, -101.5), rot=(0, FACE_S, 0), color=BAR)
for i in range(5):
    prop("Interiors", "bottle_shelf", (-29.0 + i * 2.05, 0, -105.5), rot=(0, FACE_S, 0), color=BAR, glow=TEAL)
STOOLS = [(-28.5 + i * 2.0, -100.3) for i in range(6)]
for x, z in STOOLS:
    prop("Interiors", "bar_stool", (x, 0, z), rot=(0, R.uniform(0, 90), 0), color=TEAL)
# Booths along the west wall and a back booth (Juno's).
for z in (-90.5, -95.0):
    prop("Interiors", "sofa", (-32.6, 0, z), rot=(0, FACE_E, 0), color=hexc("a05a5a"))
    prop("Interiors", "coffee_table", (-31.0, 0, z), color=BAR)
prop("Interiors", "sofa", (-14.0, 0, -92.0), rot=(0, FACE_W, 0), color=hexc("a05a5a"))
prop("Interiors", "coffee_table", (-15.6, 0, -92.0), color=BAR)
for x in (-30.0, -24.0, -18.0):
    prop("Interiors", "pendant_lamp", (x, 4.2, -100.8), color=BAR, glow=WARM)
omni("Lights", (-23.0, 3.4, -101.0), WARM, 1.5, 10)
omni("Lights", (-31.0, 2.8, -92.0), TEAL, 0.8, 6)
omni("Lights", (-15.0, 2.8, -92.0), BAR, 0.7, 6)
omni("Lights", (-23.0, 3.4, -90.0), BAR, 0.6, 9)
sign("Signs", "THE DROWNED LANTERN", (-23.0, 3.5, -105.6), 0, TEAL, size=0.8)
# The drowned lantern itself: an aquarium along the back of the bar with a lantern sunk in it.
box("Interiors", "Tank", (-23.0, 1.9, -105.7), (11.0, 1.6, 0.5), TEAL, panel=0.0, collide=False)
box("Interiors", "TankWater", (-23.0, 1.95, -105.42), (10.8, 1.5, 0.04), (0.05, 0.35, 0.4), glow=True, collide=False)
prop("Interiors", "lantern", (-20.0, 3.2, -105.6), color=BAR, glow=LANTERN, scale=0.8)
for k in range(9):  # fish
    box("Interiors", "Fish", (-27.8 + k * 1.15 + PR.uniform(-0.3, 0.3), 2.1 + PR.uniform(-0.5, 0.6), -105.38),
        (0.22, 0.08, 0.02), hsv(PR.choice([0.05, 0.12, 0.5, 0.9]), 0.7, 1.0), glow=True, collide=False)
for x in (-30.0, -26.0, -22.0, -18.0, -14.0):  # ceiling beams
    box("Interiors", "Beam", (x, 3.9, -96.0), (0.25, 0.3, 19.5), BAR, panel=0.0, collide=False)
for z in (-89.0, -93.0, -97.0):
    lantern_line((-33.6, 3.9, z), (-12.4, 3.9, z - 0.5), sag=0.35, every=2.2, cols=(BAR, PINK), parent="Interiors")
box("Interiors", "BarFrontStrip", (-23.0, 0.12, -100.95), (12.4, 0.04, 0.04), BAR, glow=True, collide=False)
box("Interiors", "Jukebox", (-12.8, 0, -97.0), (0.6, 1.7, 1.0), hexc("ff6fd0"), panel=0.4)
box("Interiors", "JukeboxGlow", (-13.1, 1.0, -97.0), (0.05, 0.6, 0.7), HOTPINK, glow=True, collide=False)
npc(None, "Mags", (-23.0, 0, -103.4), FACE_S, BAR, talking=True, outfit=["Scarf"])
interactable("Story", "Bartender", (-23.0, 0, -100.0), FACE_S, "ASK MAGS ABOUT THE GIRL", radius=2.4)
npc(None, "JunoNPC", (-32.3, 0.05, -95.0), FACE_E, hexc("b8ff6a"), sitting=True, outfit=["Hood", "Visor"])
interactable("Story", "Juno", (-30.6, 0, -95.0), FACE_E, "TALK TO JUNO (BOOTH)", radius=1.9)
# Patrons: seated at the bar and in the booths, a pair talking by the jukebox.
for i, (x, z) in enumerate(STOOLS):
    if i in (1, 2, 4):
        npc(None, "Patron", (x, 0.25, z + 0.05), FACE_N, color_civ(), sitting=True)
npc(None, "Patron", (-32.3, 0.05, -90.5), FACE_E, color_civ(), sitting=True)
npc(None, "Patron", (-14.4, 0.05, -92.0), FACE_W, color_civ(), sitting=True)
npc(None, "Patron", (-14.6, 0, -95.5), 120, color_civ(), talking=True)
npc(None, "Patron", (-15.6, 0, -96.6), -60, color_civ(), talking=True)

# --- Back alley (north-east): stairs to the noodle-house roof (side task) ------------------
BAY = (16.0, 20.0, -112.0, -86.0)
stairs("Dressing", 16.3, 17.9, -89.0, -100.0, ROOF_Y, hexc("8a6a5a"))
box("Dressing", "Landing", (18.0, ROOF_Y - 0.25, -102.0), (4.0, 0.25, 4.0), hexc("8a6a5a"), panel=0.3, surface="metal")
box("Dressing", "StairRail", (17.95, ROOF_Y / 2 + 1.0, -94.5), (0.06, 0.06, math.hypot(ROOF_Y, 11.0)), ORANGE,
    collide=False, thickness=0.01, rot=(math.degrees(math.atan2(ROOF_Y, 11.0)), 0, 0), glow=True)
box("Dressing", "LandingRail", (16.1, ROOF_Y, -102.0), (0.06, 1.0, 4.0), ORANGE)
box("Dressing", "LandingRailN", (18.0, ROOF_Y, -103.95), (4.0, 1.0, 0.06), ORANGE)
# Parapet on the roof (front and the alley side), a few roof props, the view over the square.
for x0, x1 in ((20.0, 32.0),):
    box("Dressing", "Parapet", ((x0 + x1) / 2, ROOF_Y, -86.25), (x1 - x0, 0.9, 0.3), hexc("9a5a4a"), panel=0.3)
box("Dressing", "RoofBridge", (20.0, ROOF_Y - 0.25, -102.0), (0.6, 0.25, 4.0), hexc("8a6a5a"), surface="metal")
prop("Dressing", "water_tank", (29.5, ROOF_Y, -100.5), color=hexc("9a5a4a"))
prop("Dressing", "satellite_dish", (23.0, ROOF_Y, -101.5), rot=(0, 160, 0), color=hexc("9a5a4a"))
prop("Dressing", "ac_unit", (26.0, ROOF_Y + 0.4, -96.0), color=hexc("9a5a4a"))
prop("Dressing", "tarp_awning", (28.0, ROOF_Y, -90.0), rot=(0, 0, 0), color=ORANGE, glow=GOLD)
S.node("LuckyCat", "Node3D", parent="Story", props={
    "transform": xf((28.0, ROOF_Y, -89.0)), "script": f'ExtResource("{COLLECT}")', "item_id": '"lucky_cat"',
    "item_name": '"LUCKY CAT"', "enabled": "false"}, groups=["dynamic"])
for z in (-90.0, -100.0, -109.0):
    prop("Dressing", "wall_lamp", (19.9, 3.0, z), rot=(0, FACE_W, 0), color=WALL_MK, glow=WARM)
    omni("Lights", (19.3, 2.8, z), WARM, 0.7, 6)
prop("Dressing", "dumpster", (19.0, 0, -88.5), rot=(0, FACE_W, 0), color=hexc("8a5a6a"))
prop("Dressing", "trash_bags", (16.8, 0, -110.0), rot=(0, 30, 0), color=hexc("8a5a6a"))
cable("Dressing", (16, 7.5, -95), (20, 7.8, -97), 0.4)
omni("Lights", (26.0, ROOF_Y + 2.0, -94.0), GOLD, 0.8, 9)

# =======================================================================================
# MI: THE NEON MILE (party street)
# =======================================================================================
MZ0, MZ1 = -86.0, -176.0
# West: buildings to the block party, the recess (x -22..-7, z -110..-134), buildings after.
bldg(-22, -7.1, -110, -106.2, 13.0, PX | NZ, col=WALL_MILE, accent=HOTPINK)
row(-30, -22, -134, -110, "z", PX, heights=(11, 15), col=WALL_MILE, accent=VIOLET, lit=0.3)
row(-22, -7, -176, -134, "z", PX, heights=(10, 15), col=WALL_MILE, accent=HOTPINK, lit=0.35, last=PZ)
# East: shops and bars, the homeless nook (x 7..13, z -146..-152), more after.
row(7, 20, -146, -104, "z", NX, heights=(10, 14), col=WALL_MILE, accent=GREEN, lit=0.35, first=NZ)
row(7, 20, -176, -152, "z", NX, heights=(10, 15), col=WALL_MILE, accent=VIOLET, lit=0.35, last=PZ)
bldg(13, 20, -152, -146, 11.0, NX, col=WALL_MILE)
# The block party: a raised LED dance floor, DJ booth on a stage against the Volt, speakers.
DF = (-20.5, -9.0, -131.0, -113.0)
box("Dressing", "DanceDeck", ((DF[0] + DF[1]) / 2, 0, (DF[2] + DF[3]) / 2), (DF[1] - DF[0], 0.12, DF[3] - DF[2]),
    VIOLET, panel=0.0, surface="metal")
floor_plane("DanceFloor", DF[0], DF[1], DF[2], DF[3], HOTPINK, GREEN, y=0.13, energy=0.9, cell=1.5, surface="metal")
box("Dressing", "Stage", (-21.0, 0, -122.0), (2.0, 0.8, 8.0), VIOLET, panel=0.3, surface="metal")
prop("Dressing", "dj_booth", (-21.0, 0.8, -122.0), rot=(0, FACE_E, 0), color=HOTPINK, glow=GREEN)
SPK = S.node("Speakers", "Node3D", parent="Dressing", props={
    "transform": xf((-15.0, 0, -122.0)), "script": f'ExtResource("{SPEAKERS}")'}, groups=["dynamic"])
for x, z in ((-21.0, -116.0), (-21.0, -128.0), (-9.6, -113.6), (-9.6, -130.4)):
    prop(f"Dressing/{SPK}", "speaker_stack", (x + 15.0, 0, z + 122.0), rot=(0, FACE_E if x < -15 else 90, 0),
         color=VIOLET, glow=GREEN, dynamic=True)
sign_board("Signs", "VOLT", (-21.95, 8.2, -122.0), 90, GREEN, 6.0, 2.4, frame=HOTPINK, size=3.4)
sign_board("Signs", "VOLT", (-5.4, 6.4, -110.3), 0, GREEN, 2.8, 1.3, frame=HOTPINK, size=1.6)
box("Signs", "VoltArm", (-6.3, 6.95, -110.3), (1.4, 0.08, 0.08), HOTPINK, collide=False)
for k in range(5):  # light truss over the dance floor
    z = -114.0 - k * 4.0
    box("Dressing", "Truss", (-14.75, 6.0, z), (11.5, 0.2, 0.2), VIOLET, collide=False, thickness=0.01)
    f = flicker("Lights", f"Strobe{k}", "buzz")
    box(f"Lights/{f}", "TrussLamp", (-14.75 + (k - 2) * 2.0, 5.85, z), (0.4, 0.15, 0.4), [HOTPINK, GREEN, VIOLET, CYAN, HOTPINK][k],
        glow=True, collide=False, dynamic=True)
    omni(f"Lights/{f}", (-14.75 + (k - 2) * 2.0, 5.0, z), [HOTPINK, GREEN, VIOLET, CYAN, HOTPINK][k], 1.6, 9)
for x in (-20.6, -9.0):
    box("Dressing", "TrussPost", (x, 0, -114.0), (0.2, 6.0, 0.2), VIOLET, collide=False)
    box("Dressing", "TrussPost", (x, 0, -130.0), (0.2, 6.0, 0.2), VIOLET, collide=False)
# Street dressing down the Mile: signs, adverts, string lights, bikes.
for z in range(-92, -176, -7):
    cable("Dressing", (-7.0, 7.5 + R.uniform(-0.5, 0.5), z), (7.0, 7.5 + R.uniform(-0.5, 0.5), z - 2.0), 0.7,
          color=(0.3, 0.25, 0.4))
for z in (-94, -108, -122, -136, -150, -164):
    prop("Dressing", "string_lights", (0, 6.6, z), color=HOTPINK, glow=GREEN if z % 4 else VIOLET, scale=3.4)
MILE_SIGNS = [(-7.0, -98.0, "KARAOKE", CYAN), (7.0, -100.0, "PACHINKO", PINK), (7.0, -116.0, "HOTPOT", ORANGE),
              (-7.0, -140.0, "LOVE HOTEL", HOTPINK), (7.0, -132.0, "BAR 99", GREEN), (7.0, -160.0, "TATTOO", VIOLET),
              (-7.0, -156.0, "RAMEN 24H", AMBER), (-7.0, -170.0, "CLUB ECHO", CYAN), (7.0, -172.0, "NOODLES", ORANGE)]
for x, z, txt, col in MILE_SIGNS:
    yaw = 90 if x < 0 else -90
    prop("Signs", "neon_sign_vertical", (x, 6.0, z), rot=(0, FACE_E if x < 0 else FACE_W, 0), color=col, glow=col,
         scale=1.4)
    sign_board("Signs", txt, (x + (0.06 if x < 0 else -0.06), 3.6, z - 2.6), yaw, col, len(txt) * 0.42 + 0.8, 0.8,
               size=0.8, light=False)
    omni("Lights", (x + (1.4 if x < 0 else -1.4), 3.8, z - 1.5), col, 1.0, 9)
ADS = [(-7.05, 13.0, -150.0, 90, "SILVA HOLDINGS - BUILDING TOMORROW", CYAN, 12.0),
       (7.05, 12.0, -125.0, -90, "HOLO-GIRL  LIVE", HOTPINK, 8.0),
       (7.05, 14.0, -165.0, -90, "VOLT ENERGY", GREEN, 8.0),
       (-7.05, 11.0, -100.0, 90, "EAT. SLEEP. UPGRADE.", VIOLET, 9.0)]
for x, y, z, yaw, txt, col, w in ADS:
    sign_board("Signs", txt, (x, y, z), yaw, col, w, 2.4, size=1.3)
for x, z in ((5.6, -110.0), (5.8, -138.0), (-5.6, -160.0)):
    vehicle("Dressing", "motorcycle", (x, 0, z), R.uniform(-20, 20), hsv(PR.random(), 0.6, 1.0))
for x, z in ((6.3, -127.0), (-6.4, -150.5), (6.4, -166.0)):
    prop("Dressing", "street_bin", (x, 0, z), color=VIOLET)
for x, z in ((-6.4, -136.5), (6.4, -143.0)):
    prop("Dressing", "vending_machine", (x, 0, z), rot=(0, FACE_E if x < 0 else FACE_W, 0), color=VIOLET, glow=GREEN)
prop("Dressing", "neon_sign_box", (-6.95, 4.5, -112.5), rot=(0, FACE_E, 0), color=GREEN, glow=GREEN)
for z in (-96, -116, -136, -156, -172):
    omni("Lights", (0, 5.5, z), HOTPINK if (z // 20) % 2 else VIOLET, 1.1, 13)
# The homeless nook: a burning barrel, cardboard, a tarp.
prop("Dressing", "oil_drum", (10.5, 0, -149.0), color=ORANGE)
fire("Lights", (10.5, 0.9, -149.0), 2.0, 9.0)
prop("Dressing", "cardboard_boxes", (12.2, 0, -147.0), rot=(0, 20, 0), color=hexc("7a5a6a"))
prop("Dressing", "cardboard_boxes", (12.4, 0, -150.8), rot=(0, 80, 0), color=hexc("7a5a6a"))
prop("Dressing", "trash_bags", (8.0, 0, -151.3), rot=(0, 10, 0), color=hexc("7a5a6a"))
prop("Dressing", "tarp_awning", (11.0, 0, -149.0), rot=(0, FACE_W, 0), color=hexc("7a6a9a"), glow=WARM, scale=0.9)
prop("Dressing", "shopping_cart" if "shopping_cart" in neon_props.manifest() else "pallet", (8.4, 0, -146.9),
     rot=(0, 30, 0), color=hexc("7a6a9a"))

# =======================================================================================
# PL: THE PLAZA GATE (the end of this level)
# =======================================================================================
row(-34, -7, -186, -176, "x", NZ | PZ, heights=(14, 22), col=hexc("6a6a9a"), accent=GOLD, lit=0.4)
row(7, 34, -186, -176, "x", NZ | PZ, heights=(14, 22), col=hexc("6a6a9a"), accent=GOLD, lit=0.4)
for x in (-6.0, 6.0):
    box("Dressing", "PlazaPillar", (x, 0, -181.0), (1.2, 10.0, 1.2), GOLD, panel=0.5)
box("Dressing", "PlazaLintel", (0, 9.0, -181.0), (13.2, 1.6, 1.2), GOLD, panel=0.3)
sign("Signs", "THE PLAZA", (0, 9.8, -180.35), 0, GOLD, size=1.8)
omni("Lights", (0, 7.0, -179.0), GOLD, 1.5, 14)
# Beyond: the plaza's sign tower and the Zenith's twin towers (backdrop, unreachable).
box("Dressing", "SignTower", (0, 0, -240.0), (4.0, 46.0, 4.0), WHITE, panel=1.0, collide=False)
box("Dressing", "SignTowerGlow", (0, 30.0, -237.9), (3.0, 14.0, 0.1), CYAN, glow=True, collide=False)
for x in (-28.0, 28.0):
    box("Dressing", "Zenith", (x, 0, -275.0), (14.0, 90.0, 14.0), hexc("c8b8ff"), panel=1.0, collide=False)
omni("Lights", (0, 10.0, -200.0), WHITE, 1.2, 20)
for i in range(12):  # the plaza's fountain ring, glimpsed through the arch
    a = math.radians(i * 30)
    box("Dressing", "FountainRim", (math.cos(a) * 9.0, 0, -222.0 + math.sin(a) * 9.0), (4.8, 0.6, 0.5), GOLD,
        rot=(0, -i * 30 + 90, 0), collide=False)
box("Dressing", "FountainJet", (0, 0, -222.0), (0.6, 5.0, 0.6), CYAN, glow=True, collide=False)
omni("Lights", (0, 3.0, -222.0), CYAN, 2.0, 18)
omni("Lights", (-12, 4.0, -205.0), HOTPINK, 1.4, 14)
omni("Lights", (12, 4.0, -205.0), GOLD, 1.4, 14)
floor_plane("PlazaBeyond", -30, 30, -250, -200, GOLD, CYAN, paving=1)
# The plaza's frontage beyond the gate: lit facades, lamp posts, string lights, the towers' names.
for x0, x1, faces in ((-44, -26, PX), (26, 44, NX)):
    for z0 in (-196, -214, -232):
        h = R.uniform(14, 22)
        kit("Buildings", "PlazaBldg", ((x0 + x1) / 2, 0, z0 - 8), (x1 - x0, h, 16), hexc("8a7ab0"), "shop", faces=faces,
            accent=GOLD, lit=0.5)
for x in (-16, -8, 8, 16):
    for z in (-198, -212):
        prop("Dressing", "lamp_post", (x, 0, z), color=hexc("8a7a6a"), glow=GOLD)
lantern_line((-6, 8.6, -181.8), (6, 8.6, -181.8), sag=0.8, every=1.5, cols=(GOLD, PINK))
for x, txt in ((-28.0, "ZENITH"), (28.0, "ZENITH")):
    sign("Signs", txt, (x, 60.0, -267.9), 0, hexc("c8b8ff"), size=6.0)
box("Dressing", "SignTowerGlow2", (0, 18.0, -237.9), (3.0, 8.0, 0.1), HOTPINK, glow=True, collide=False)
for x in (-6.0, 6.0):
    prop("Dressing", "lamp_post", (x, 0, -176.5), color=hexc("8a7a6a"), glow=GOLD)
omni("Lights", (0, 4.0, -174.0), GOLD, 1.2, 12)
collider("PlazaStop", "Dressing", (0, 3.0, -190.0), (14.0, 6.0, 0.5))

# =======================================================================================
# PEOPLE: crowds (CrowdPerson under a Crowd with a lane graph)
# =======================================================================================
def crowd(name, pts, links, exits, hear=0.0):
    props = {"script": f'ExtResource("{CROWD}")',
             "points": "PackedVector3Array(" + ", ".join(fmt((x, 0, z)) for x, z in pts) + ")",
             "links": "PackedInt32Array(" + ", ".join(str(i) for ab in links for i in ab) + ")",
             "exits": "PackedInt32Array(" + ", ".join(str(e) for e in exits) + ")"}
    if hear:
        props["hear_radius"] = hear
    return "People/" + S.node(name, "Node3D", parent="People", props=props, groups=["dynamic"])


def person(cr, pos, yaw, role, **kw):
    props = {"transform": xf((pos[0], pos[1] if len(pos) > 2 else 0, pos[-1]), (0, yaw, 0)),
             "script": f'ExtResource("{PERSON}")', "role": f'"{role}"',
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


def face_to(p, q):
    return math.degrees(math.atan2(-(q[0] - p[0]), -(q[1] - p[1])))


def group_talk(cr, cx, cz, n, r=0.75, roles=("talk", "idle")):
    a0 = PR.uniform(0, 360)
    for i in range(n):
        a = math.radians(a0 + i * 360 / n + PR.uniform(-15, 15))
        p = (cx + math.cos(a) * r, cz + math.sin(a) * r)
        person(cr, p, face_to(p, (cx, cz)), roles[i % len(roles)] if PR.random() < 0.8 else "talk")


def walkers(cr, links, pts, n, speed=(1.1, 1.5)):
    for _ in range(n):
        a, b = links[PR.randrange(len(links))]
        if PR.random() < 0.5:
            a, b = b, a
        t = PR.uniform(0.05, 0.95)
        pa, pb = pts[a], pts[b]
        p = (pa[0] + (pb[0] - pa[0]) * t, pa[1] + (pb[1] - pa[1]) * t)
        person(cr, p, face_to(pa, pb), "walk", start_edge=(a, b), start_t=round(t, 3),
               lane_offset=round(PR.uniform(-1.2, 1.2), 2), walk_speed=round(PR.uniform(*speed), 2))


# --- Lantern Row ---------------------------------------------------------------------------
ROW_PTS = [(0, 6), (0, -2), (0, -10), (0, -18), (0, -26), (0, -33), (-10, -16), (-20, -16), (0, -44)]
ROW_LINKS = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (3, 6), (6, 7), (5, 8)]
RC = crowd("RowCrowd", ROW_PTS, ROW_LINKS, [0, 7, 8])
walkers(RC, ROW_LINKS[:5], ROW_PTS, 5)
for x, z, yaw in ROW_STALLS:
    if PR.random() < 0.8:
        fx, fz = -math.sin(math.radians(yaw)), -math.cos(math.radians(yaw))
        p = (x + fx * 1.9 + PR.uniform(-0.3, 0.3), z + fz * 1.9 + PR.uniform(-0.6, 0.6))
        person(RC, p, face_to(p, (x, z)), "shop" if PR.random() < 0.7 else "talk")
group_talk(RC, -1.2, -14.0, 3)
group_talk(RC, 1.0, -24.5, 2)

# --- The square ---------------------------------------------------------------------------
SQ_PTS = []
for i in range(12):  # outer ring (r 19)
    a = math.radians(i * 30 + 15)
    SQ_PTS.append((CX + math.cos(a) * 18.0, CZ + math.sin(a) * 17.0))
for i in range(8):   # inner ring (r 8)
    a = math.radians(i * 45)
    SQ_PTS.append((CX + math.cos(a) * 8.0, CZ + math.sin(a) * 8.0))
SQ_PTS += [(0, -38), (0, -92), (-35, -59), (35, -59), (-23, -90), (18, -92)]  # 20..25: exits
SQ_LINKS = [(i, (i + 1) % 12) for i in range(12)] + [(12 + i, 12 + (i + 1) % 8) for i in range(8)]
for i in range(8):  # spokes inner -> nearest outer
    a = i * 45
    best = min(range(12), key=lambda k: abs(((k * 30 + 15) - a + 180) % 360 - 180))
    SQ_LINKS.append((12 + i, best))


def nearest_pt(pts, p, among):
    return min(among, key=lambda k: math.dist(pts[k], p))


for e in range(20, 26):
    SQ_LINKS.append((e, nearest_pt(SQ_PTS, SQ_PTS[e], range(12))))
SC = crowd("SquareCrowd", SQ_PTS, SQ_LINKS, list(range(20, 26)))
walkers(SC, SQ_LINKS[:28], SQ_PTS, 9)
for i, ang in enumerate((30, 60, 120, 150, 210, 240, 300, 330)):
    a = math.radians(ang)
    x, z = CX + math.cos(a) * 12.5, CZ + math.sin(a) * 12.5
    p = (CX + math.cos(a) * 14.6 + PR.uniform(-0.6, 0.6), CZ + math.sin(a) * 14.6 + PR.uniform(-0.6, 0.6))
    person(SC, p, face_to(p, (x, z)), "shop")
    if PR.random() < 0.4:
        p2 = (p[0] + PR.uniform(-1.0, 1.0), p[1] + PR.uniform(-1.0, 1.0))
        person(SC, p2, face_to(p2, (x, z)), "talk")
for x, z, yaw in SIDE_STALLS[::2]:
    fx = 1 if x < 0 else -1
    p = (x + fx * 1.9, z + PR.uniform(-0.6, 0.6))
    person(SC, p, face_to(p, (x, z)), "shop")
for x, z in TABLES:  # eaters on the benches
    for dz in (-0.7, 0.7):
        if PR.random() < 0.6:
            person(SC, (x - 0.55, 0.0, z + dz), FACE_E, "sit", seat_height=0.52)
        if PR.random() < 0.3:
            person(SC, (x + 0.55, 0.0, z + dz), FACE_W, "sit", seat_height=0.52)
for cx, cz, n in ((-6.0, -50.5, 3), (7.0, -76.0, 3), (21.0, -63.0, 3), (-20.5, -63.5, 2)):
    group_talk(SC, cx, cz, n)
for p in ((5.5, -58.0), (-3.0, -70.0)):
    person(SC, p, PR.uniform(0, 360), "phone")
# Sitting on the pool rim.
for i in (1, 4, 6):
    a = math.radians(i * 45 + 22.5)
    p = (CX + math.cos(a) * 4.9, CZ + math.sin(a) * 4.9)
    person(SC, p, face_to((CX, CZ), p), "sit", seat_height=0.62)

# --- The Neon Mile ------------------------------------------------------------------------
MI_PTS = [(0, -90), (0, -104), (1.5, -112), (1.5, -122), (1.5, -132), (2, -142), (2, -154), (0, -166), (0, -180),
          (-15, -122), (10, -149), (0, -84)]
MI_LINKS = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 8), (3, 9), (5, 10), (0, 11)]
MC = crowd("MileCrowd", MI_PTS, MI_LINKS, [8, 11])
walkers(MC, MI_LINKS[:7], MI_PTS, 7, speed=(1.0, 1.4))
# Dancers on the deck (y 0.12), in loose rows facing the DJ.
for i in range(15):
    x = PR.uniform(DF[0] + 1.6, DF[1] - 0.8)
    z = PR.uniform(DF[2] + 0.8, DF[3] - 0.8)
    person(MC, (x, 0.12, z), face_to((x, z), (-21.0, -122.0)) + PR.uniform(-40, 40), "dance",
           dance_clip=PR.choice(["dance_a", "dance_a", "dance_b", "dance_c"]))
# Hanging out on the sidewalks, a queue at the Volt, smokers.
for cx, cz, n in ((5.0, -106.0, 3), (-5.2, -142.0, 3), (5.2, -158.0, 2), (-5.0, -164.0, 3), (5.4, -120.0, 2)):
    group_talk(MC, cx, cz, n)
for k in range(4):
    p = (-8.0 + 0.0, -110.6 - k * 0.9)
    person(MC, (-7.6 + PR.uniform(-0.1, 0.1), -135.5 - k * 0.85), 0, "phone" if k % 2 else "idle")
# Homeless at the barrel (they don't run: nowhere to go).
for p, role in (((9.4, -148.2), "warm"), ((11.5, -150.0), "warm"), ((12.4, -147.0, 0.0), "sit")):
    q = (p[0], p[-1])
    person(MC, (p[0], 0.0, p[-1]), face_to(q, (10.5, -149.0)), role, color=hexc("9a8ab0"),
           seat_height=0.62, stays=True, outfit=["Hood"] if role == "warm" else ["Beanie", "Scarf"])

# =======================================================================================
# ARMED PEOPLE: neutral until it kicks off
# =======================================================================================
# The square: three Silva men loitering (one at the tree, two walking a beat) and armed bystanders.
SQS = squad("SquareSilva", ["SILVA|It's Rhett! Take him!", "SILVA|Call it in! He's in the market!"])
grunt(SQS, "SilvaTree", (2.6, 0, -57.5), 160, pose="guard", accessories=["Shades"])
grunt(SQS, "SilvaBeatA", (-18.0, 0, -56.0), 0, patrol=[(-18, -56), (-18, -72), (-8, -79), (-8, -47)],
      accessories=["Cap"])
grunt(SQS, "SilvaBeatB", (18.0, 0, -70.0), 0, patrol=[(18, -70), (18, -54), (8, -47), (8, -79)], pose="phone")
BYS = S.node("SquareBystanders", "Node3D", parent="Encounters")
grunt(f"Encounters/{BYS}", "BouncerA", (-25.6, 0, -84.5), 180, color=BYSTANDER, bystander=True, pose="guard",
      accessories=["Shades"])
grunt(f"Encounters/{BYS}", "BouncerB", (-20.4, 0, -84.5), 180, color=BYSTANDER, bystander=True, pose="guard",
      accessories=["Cap"])
grunt(f"Encounters/{BYS}", "Merc", (36.5, 0, -56.5), 120, color=BYSTANDER, bystander=True, pose="phone",
      variant="armored")
S.node("SquareCommotion", "Node3D", parent="Encounters", props={
    "script": f'ExtResource("{COMMOTION}")', "bounds": "AABB(-48, -2, -87, 96, 14, 87)",
    "crowds": "Array[NodePath]([NodePath(\"../../People/RowCrowd\"), NodePath(\"../../People/SquareCrowd\")])",
    "squads": "Array[NodePath]([NodePath(\"../SquareSilva\")])",
    "bystanders": f"Array[NodePath]([NodePath(\"../{BYS}\")])"})

# The Mile: the Volt crew (they recognise Rhett), two Silva men among the dancers, bouncers.
VC = squad("VoltCrew", ["SILVA|Light him up!", "SILVA|Garett wants him alive! ...Ish!"])
grunt(VC, "CrewBoss", (-4.6, 0, -121.0), 70, pose="guard", variant="armored", accessories=["Shades"])
grunt(VC, "CrewA", (-5.4, 0, -119.4), 110, pose="phone", accessories=["Cap"])
grunt(VC, "CrewB", (-3.4, 0, -122.6), 20, pose="guard")
grunt(VC, "CrewC", (-12.0, 0.12, -117.0), -40, pose="guard", accessories=["Beanie"])
grunt(VC, "CrewD", (-13.5, 0.12, -127.5), -120, pose="phone", kind="knife")
MBY = S.node("MileBystanders", "Node3D", parent="Encounters")
grunt(f"Encounters/{MBY}", "VoltBouncer", (-7.0, 0, -133.4), 90, color=BYSTANDER, bystander=True, pose="guard",
      accessories=["Shades"])
grunt(f"Encounters/{MBY}", "Drunk", (5.6, 0, -145.0), -60, color=BYSTANDER, bystander=True, pose="warm",
      kind="pipe")
MILE_DOORS = [("ShopW1", (-7.0, 0, -144.5), FACE_E, 2.0), ("ShopE1", (7.0, 0, -139.0), FACE_W, 2.0),
              ("ShopW2", (-7.0, 0, -160.0), FACE_E, 2.0), ("ShopE2", (7.0, 0, -156.5), FACE_W, 2.0),
              ("ShopE3", (7.0, 0, -168.0), FACE_W, 2.0)]
ME = door_encounter("Mile", 5, SILVA, MILE_DOORS, stagger=0.8, tiers={"grunt": 3, "armored": 1.2}, heavy_from=9,
                    extra={"on_start_lines": lines("RADIO|All Silva on the Mile! Rhett's at the Volt!",
                                                    "RADIO|Don't let him reach the Plaza!"),
                           "flee_chance": 0.25, "melee_chance": 0.2})
S.node("MileCommotion", "Node3D", parent="Encounters", props={
    "script": f'ExtResource("{COMMOTION}")', "bounds": "AABB(-32, -2, -180, 54, 16, 92.5)",
    "crowds": "Array[NodePath]([NodePath(\"../../People/MileCrowd\")])",
    "squads": "Array[NodePath]([NodePath(\"../VoltCrew\")])",
    "bystanders": f"Array[NodePath]([NodePath(\"../{MBY}\")])",
    "encounters": "Array[NodePath]([NodePath(\"../MileEncounter\")])",
    "speakers": f"Array[NodePath]([NodePath(\"../../Dressing/{SPK}\")])"})
S.node("CredDrops", "Node", parent="Encounters", props={"script": f'ExtResource("{DROPS}")'})

# =======================================================================================
# AMBIENCE ZONES + AREA BANNERS
# =======================================================================================
zone("Lantern Row", PINK, -6, 6, -40, 0, ambience="amb_market", banner=True, height=10)
zone("Lucky 7", PINK, -28, -6, -24, -9, ambience="amb_club_ext", banner=False, height=6)
zone("Night Market", AMBER, -32, 32, -86, -40, ambience="amb_market", banner=True, height=14)
zone("Chrome Saint", CLINIC, CL[0], CL[1], CL[2], CL[3], ambience="amb_servers", banner=False, height=5)
zone("Ironhouse", ARMS, AR[0], AR[1], AR[2], AR[3], ambience="amb_office", banner=False, height=5)
zone("The Drowned Lantern", BAR, BA_[0], BA_[1], BA_[2], BA_[3], ambience="amb_hotel", banner=True, height=5)
zone("Neon Mile", HOTPINK, -22, 20, -176, -86.5, ambience="amb_club_ext", banner=True, height=14)
zone("The Plaza", GOLD, -22, 22, -196, -176, ambience="amb_city", banner=False, height=14)

# =======================================================================================
# MISSION
# =======================================================================================
wp = {
    "bar": marker("Waypoints", "WpBar", (-23, 1.6, -87)),
    "volt": marker("Waypoints", "WpVolt", (-4, 1.6, -118)),
    "plaza": marker("Waypoints", "WpPlaza", (0, 1.6, -183)),
}
cp = [
    marker("Checkpoints", "CpStart", (0, 0, 10.0), 0),
    marker("Checkpoints", "CpBar", (-23, 0, -84.0), 0),
    marker("Checkpoints", "CpMile", (0, 0, -96.0), 0),
    marker("Checkpoints", "CpPlaza", (0, 0, -170.0), 0),
]
S.node("Asked", "Node", parent="Mission", props={"script": f'ExtResource("{FLAG}")', "flag": '"market_asked"'})
S.node("KickedOff", "Node", parent="Mission", props={"script": f'ExtResource("{FLAG}")',
                                                     "flag": '"market_kicked_off"'})
S.node("MileFight", "Node", parent="Mission", props={
    "script": f'ExtResource("{ALLDONE}")',
    "parts": "Array[NodePath]([NodePath(\"../../Encounters/VoltCrew\"), NodePath(\"../../Encounters/MileEncounter\")])"})
S.node("Director", "Node", parent="Mission", props={
    "script": f'ExtResource("{DIRECTOR}")', "mission_title": '"THE NIGHT MARKET"',
    "complete_subtitle": '"The Plaza is ahead"'})
steps = [  # (text, waypoint, condition)
    ("Ask around the market. Try the bar", "bar", "Mission/Asked"),
    ("Find the Silva crew at the Volt, on the Neon Mile", "volt", "Mission/KickedOff"),
    ("Fight down the Neon Mile", "plaza", "Mission/MileFight"),
    ("Reach the Plaza", "plaza", None),
]
for i, (text, w, cond) in enumerate(steps):
    props = {"script": f'ExtResource("{STEP}")', "text": f'"{text}"',
             "waypoint": f'NodePath("../../../Waypoints/{wp[w]}")',
             "checkpoint_spawn": f'NodePath("../../../Checkpoints/{cp[i]}")'}
    if cond:
        props["condition"] = f'NodePath("../../../{cond}")'
    S.node(f"Step{i + 1}", "Node", parent="Mission/Director", props=props)

S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH, props={
    "small_prop_range": 45.0, "prop_range": 80.0, "kit_range": 70.0, "kit_range_margin": 10.0})

Path("scenes/levels").mkdir(parents=True, exist_ok=True)
S.write("scenes/levels/market_level.tscn")
n_people = sum(1 for n in S.nodes if 'name="Civ' in n)
print(f"wrote scenes/levels/market_level.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings), "
      f"{neon_props.COUNT['props']} props, {n_people} civilians")
