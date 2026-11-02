"""Generates scenes/story/park_level.tscn: the sunny park (spec 10, beat 1).

Run from the project root:  python3 tools/gen_park.py
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import neon_gen  # noqa: E402

neon_gen.init(1010)
from neon_gen import *  # noqa: E402,F401,F403

TREE = S.ext_res("PackedScene", "res://scenes/props/tree.tscn")
SWING = S.ext_res("PackedScene", "res://scenes/props/swing.tscn")
CAR = S.ext_res("PackedScene", "res://scenes/props/car.tscn")
NPC = S.ext_res("PackedScene", "res://scenes/story/npc.tscn")

GOLD = hexc("ffc861")
PEACH = hexc("ff9f6b")
MINT = hexc("7fe3c4")
SKY = hexc("7fc8ff")
CREAM = hexc("fff4d6")
LAVENDER = hexc("c9b8ff")

S.node("Park", "Node3D", parent=None, groups=["navigation_source"])
group("Floors")
group("Ground")
collider("Ground", "Ground", (0, -0.5, 0), (240, 1, 240))
floor_plane("Grass", -110, 110, -110, 110, MINT, GOLD, y=0.0, energy=0.35, cell=3.0)

# Paths: a loop plus a spur to the car park.
for name, x0, x1, z0, z1 in [("PathN", -23, 23, -24, -20), ("PathS", -23, 23, 20, 24), ("PathW", -24, -20, -23, 23),
                              ("PathE", 20, 24, -23, 23), ("PathLot", -2, 2, 24, 33)]:
    floor_plane(name, x0, x1, z0, z1, GOLD, CREAM, y=0.006, energy=0.6, cell=1.0)
floor_plane("CarPark", -16, 16, 33, 48, CREAM, SKY, y=0.006, energy=0.45, cell=2.5)

group("Props")
# Playground.
S.node("Swing", parent="Props", instance=SWING, props={"transform": xf((-12, 0, -10))})
box("Props", "SlideLadder", (-5, 0, -15), (0.8, 2.2, 0.3), PEACH)
box("Props", "SlideTop", (-5, 2.2, -14.4), (1.0, 0.1, 1.0), PEACH)
# Slide: top at z -14.4 (y 2.2) down to z -11 (y 0); +X rotation lifts the -Z end.
box("Props", "Slide", (-5, 1.1 - 0.05, -12.7), (0.8, 0.1, math.hypot(3.4, 2.2)), GOLD, rot=(math.degrees(math.atan2(2.2, 3.4)), 0, 0))
for dx, dz, sx, sz in [(0, -2, 4.2, 0.2), (0, 2, 4.2, 0.2), (-2, 0, 0.2, 3.8), (2, 0, 0.2, 3.8)]:
    box("Props", "Sandbox", (-18 + dx, 0, -3 + dz), (sx, 0.3, sz), PEACH)
# Pond with a border.
water_mat = S.sub_res("ShaderMaterial", {"shader": f'ExtResource("{WATER_SHADER}")',
                                         "shader_parameter/ripple_color": f"Color({fmt(SKY)}, 1)",
                                         "shader_parameter/base_color": "Color(0.01, 0.02, 0.04, 1)"})
water_mesh = S.sub_res("PlaneMesh", {"material": f'SubResource("{water_mat}")', "size": "Vector2(16, 10)"})
S.node("Pond", "MeshInstance3D", parent="Floors", props={"transform": xf((12, -0.12, -8)), "mesh": f'SubResource("{water_mesh}")', "cast_shadow": 0})
for dx, dz, sx, sz in [(0, -5.1, 16.4, 0.3), (0, 5.1, 16.4, 0.3), (-8.1, 0, 0.3, 10), (8.1, 0, 0.3, 10)]:
    box("Props", "PondEdge", (12 + dx, 0, -8 + dz), (sx, 0.5, sz), SKY)
box("Props", "DuckA", (10, -0.05, -9), (0.35, 0.25, 0.5), CREAM, rot=(0, 30, 0), collide=False)
box("Props", "DuckB", (14, -0.05, -6.5), (0.35, 0.25, 0.5), CREAM, rot=(0, -50, 0), collide=False)
# Ice-cream cart on the north path.
CART = (4.0, 0, -18.0)
box("Props", "Cart", (CART[0], 0.3, CART[2]), (2.2, 0.9, 1.0), CREAM, panel=0.3)
for dx in (-0.8, 0.8):
    box("Props", "CartWheel", (CART[0] + dx, 0, CART[2] + 0.55), (0.5, 0.5, 0.08), PEACH, collide=False)
box("Props", "UmbrellaPole", (CART[0], 1.2, CART[2]), (0.06, 1.6, 0.06), CREAM, collide=False)
for k in range(8):
    a = k * 45
    box("Props", "Umbrella", (CART[0] + 0.55 * math.sin(math.radians(a)), 2.75, CART[2] + 0.55 * math.cos(math.radians(a))),
        (0.7, 0.04, 1.3), PEACH if k % 2 else CREAM, rot=(-18, a, 0), collide=False)
box("Props", "CartSign", (CART[0], 1.25, CART[2] + 0.52), (0.6, 0.35, 0.03), hexc("ff8fb8"), glow=True, collide=False)
S.node("Vendor", parent="Props", instance=NPC, props={"transform": xf((CART[0], 0, CART[2] - 1.0)), "color": f"Color({fmt(LAVENDER)}, 1)"})
# Benches with families along the paths.
for x, z, yaw, colors in [(-26, -8, 90, [PEACH, MINT]), (-26, 8, 90, [LAVENDER]), (26, 4, -90, [GOLD, SKY]),
                          (8, 26, 180, [MINT, PEACH]), (-10, -26, 0, [SKY])]:
    box("Props", "Bench", (x, 0, z), (2.2, 0.45, 0.7), GOLD, rot=(0, yaw, 0))
    for i, col in enumerate(colors):
        off = (i - (len(colors) - 1) / 2) * 0.8
        ox, oz = off * math.cos(math.radians(yaw)), -off * math.sin(math.radians(yaw))
        S.node("Parent", parent="Props", instance=NPC, props={"transform": xf((x + ox, 0, z + oz), (0, yaw + 180, 0)),
                                                              "color": f"Color({fmt(col)}, 1)", "sitting": "true"})
for x, z, col in [(-20, 12, PEACH), (18, -18, MINT), (24, 14, LAVENDER), (-6, 27, SKY)]:
    S.node("Kid", parent="Props", instance=NPC, props={"transform": xf((x, 0, z), (0, rng.uniform(0, 360), 0)),
                                                       "color": f"Color({fmt(col)}, 1)", "child": "true"})
# Lamp posts along the loop.
for x, z in [(-22, -22), (22, -22), (-22, 22), (22, 22), (0, -22), (0, 22), (-22, 0), (22, 0)]:
    box("Props", "LampPost", (x + 2.4, 0, z + 2.4), (0.14, 3.6, 0.14), CREAM, collide=False)
    box("Props", "Lamp", (x + 2.4, 3.6, z + 2.4), (0.4, 0.3, 0.4), GOLD, glow=True, collide=False)
# Hedge boundary (gap to the south for the car park exit).
for name, pos, size in [("HedgeN", (0, 0, -48), (96, 1.2, 1.2)), ("HedgeW", (-48, 0, 0), (1.2, 1.2, 96)),
                        ("HedgeE", (48, 0, 0), (1.2, 1.2, 96)), ("HedgeSW", (-29, 0, 50), (38, 1.2, 1.2)),
                        ("HedgeSE", (29, 0, 50), (38, 1.2, 1.2))]:
    box("Props", name, pos, size, MINT, panel=0.4)

# Trees, scattered away from paths, playground, pond, cart and car park.
group("Trees")


def clear(x, z):
    if abs(x) < 26 and abs(z) < 26 and (abs(abs(x) - 22) < 3.5 or abs(abs(z) - 22) < 3.5):
        return False  # paths
    if -22 < x < -2 and -18 < z < 2:
        return False  # playground
    if 2 < x < 22 and -15 < z < -1:
        return False  # pond
    if -1 < x < 9 and -22 < z < -14:
        return False  # cart
    if -18 < x < 18 and 24 < z < 52:
        return False  # car park
    if -8 < x < 4 and 4 < z < 18:
        return False  # start
    return True


placed = 0
while placed < 46:
    x, z = rng.uniform(-45, 45), rng.uniform(-45, 47)
    if clear(x, z):
        h = rng.uniform(4.0, 7.5)
        S.node("Tree", parent="Trees", instance=TREE, props={
            "transform": xf((x, 0, z), (0, rng.uniform(0, 360), 0)), "height": round(h, 2),
            "canopy_color": f"Color({fmt(rng.choice([MINT, MINT, hexc('9df2a8'), hexc('ffd38a')]))}, 1)",
            "tiers": rng.choice([2, 2, 3])})
        placed += 1

# Car park: the family car (faces north, driver door on the west side) + parked cars.
S.node("FamilyCar", parent="Props", instance=CAR, props={"transform": xf((-3, 0, 40)), "body_color": f"Color({fmt(MINT)}, 1)"})
for x, col in [(-9, PEACH), (3, LAVENDER), (9, SKY)]:
    S.node("ParkedCar", parent="Props", instance=CAR, props={"transform": xf((x, 0, 40)), "body_color": f"Color({fmt(col)}, 1)",
                                                             "lights_on": "false"})
for x in range(-15, 16, 6):
    box("Props", "BayLine", (x, 0, 40), (0.12, 0.02, 5), CREAM, glow=True, collide=False)

# The neon city on the horizon.
group("Skyline")
ring("Skyline", -190, 190, -190, 190, [hexc("ff26d9"), hexc("9933ff"), hexc("1accff")], (35, 90), depth=18, seg=(16, 30))

S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH)

Path("scenes/story").mkdir(parents=True, exist_ok=True)
S.write("scenes/story/park_level.tscn")
print(f"wrote scenes/story/park_level.tscn: {COUNT['boxes']} boxes")
