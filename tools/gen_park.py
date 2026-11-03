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
import neon_props  # noqa: E402
from neon_props import prop, tree  # noqa: E402
from park_terrain import height  # noqa: E402

SWING = S.ext_res("PackedScene", "res://scenes/props/swing.tscn")
CAR = S.ext_res("PackedScene", "res://scenes/props/car.tscn")
NPC = S.ext_res("PackedScene", "res://scenes/story/npc.tscn")
TERRAIN = S.ext_res("PackedScene", "res://assets/models/world/park_terrain.glb")
OVERRIDE = S.ext_res("Script", "res://scripts/world/material_override.gd")

GOLD = hexc("ffc861")
PEACH = hexc("ff9f6b")
MINT = hexc("7fe3c4")
SKY = hexc("7fc8ff")
CREAM = hexc("fff4d6")
LAVENDER = hexc("c9b8ff")

S.node("Park", "Node3D", parent=None, groups=["navigation_source"])
group("Floors")
group("Ground")
collider("Ground", "Ground", (0, -0.5, 0), (240, 1, 240), surface="grass")
# Matte lawn, no grid (DECISIONS #27); hills outside the hedge (tools/park_terrain.py).
floor_plane("Grass", -110, 110, -110, 110, MINT, GOLD, y=0.0, energy=0.35, cell=3.0, paving=3)
grass_mat = S.sub_res("ShaderMaterial", {"shader": f'ExtResource("{paving_shader()}")', "shader_parameter/pattern": 3})
S.node("Hills", "Node3D", parent="Ground", props={"script": f'ExtResource("{OVERRIDE}")',
                                                  "material": f'SubResource("{grass_mat}")'})
S.node("Terrain", parent="Ground/Hills", instance=TERRAIN)

# Paths (floor scheme, docs/rendering.md: footpaths and sidewalks are the glowing grid): a loop
# plus a spur to the car park. Staggered heights so the overlapping corners don't z-fight.
for i, (name, x0, x1, z0, z1) in enumerate([("PathN", -23, 23, -24, -20), ("PathS", -23, 23, 20, 24),
                                            ("PathW", -24, -20, -23, 23), ("PathE", 20, 24, -23, 23),
                                            ("PathLot", -2, 2, 24, 33)]):
    sidewalk(name, x0, x1, z0, z1, GOLD, CREAM, y=0.006 + 0.002 * i, energy=0.6, cell=2.0,
             params={"surface_roughness": 0.12, "tile_variation": 0.25})
DRY = {"puddle_amount": 0.0}
floor_plane("CarPark", -16, 16, 33, 48, CREAM, SKY, y=0.006, energy=0.45, cell=2.5, surface="concrete", paving=1,
            params=DRY)
floor_plane("Road", -8, 8, 48, 148, CREAM, SKY, y=0.004, surface="concrete", paving=1, params=DRY)

group("Props")
# Playground.
S.node("Swing", parent="Props", instance=SWING, props={"transform": xf((-12, 0, -10))})
# Slide: ladder at the north end, chute running south (model forward turned to +Z).
prop("Props", "slide", (-5, 0, -13.5), rot=(0, 180, 0), color=PEACH)
surface_last("metal")
prop("Props", "sandbox", (-18, 0, -3), rot=(0, 15, 0), color=PEACH)
surface_last("wood")
# Pond with a border.
water_mat = S.sub_res("ShaderMaterial", {"shader": f'ExtResource("{WATER_SHADER}")',
                                         "shader_parameter/ripple_color": f"Color({fmt(SKY)}, 1)",
                                         "shader_parameter/base_color": "Color(0.01, 0.02, 0.04, 1)"})
water_mesh = S.sub_res("PlaneMesh", {"material": f'SubResource("{water_mat}")', "size": "Vector2(16, 10)"})
S.node("Pond", "MeshInstance3D", parent="Floors", props={"transform": xf((12, -0.12, -8)), "mesh": f'SubResource("{water_mesh}")', "cast_shadow": 0})
for dx, dz, sx, sz in [(0, -5.1, 16.4, 0.3), (0, 5.1, 16.4, 0.3), (-8.1, 0, 0.3, 10), (8.1, 0, 0.3, 10)]:
    box("Props", "PondEdge", (12 + dx, 0, -8 + dz), (sx, 0.5, sz), SKY, surface="concrete")
loop_emitter("Props", "PondLap", (12, 0.0, -8), "water_lap", volume_db=-14.0, unit_size=3.0, max_distance=25.0)
box("Props", "DuckA", (10, -0.05, -9), (0.35, 0.25, 0.5), CREAM, rot=(0, 30, 0), collide=False)
box("Props", "DuckB", (14, -0.05, -6.5), (0.35, 0.25, 0.5), CREAM, rot=(0, -50, 0), collide=False)
# Ice-cream cart on the north path.
CART = (4.0, 0, -18.0)
# Serving side (model front) faces the path to the south; the vendor stands behind.
prop("Props", "icecream_cart", CART, rot=(0, 180, 0), color=CREAM, glow=hexc("ff8fb8"))
prop("Props", "park_bin", (CART[0] + 2.4, 0, CART[2] + 0.4), color=GOLD)
S.node("Vendor", parent="Props", instance=NPC, props={"transform": xf((CART[0], 0, CART[2] - 1.0)), "color": f"Color({fmt(LAVENDER)}, 1)",
                                                    "talking": "true"})
# Benches with families along the paths.
for x, z, yaw, colors in [(-26, -8, 90, [PEACH, MINT]), (-26, 8, 90, [LAVENDER]), (26, 4, -90, [GOLD, SKY]),
                          (8, 26, 180, [MINT, PEACH]), (-10, -26, 0, [SKY])]:
    # Bench front faces the sitters' way (yaw + 180), a bin at one end.
    prop("Props", "bench", (x, 0, z), rot=(0, yaw + 180, 0), color=GOLD)
    bx, bz = 1.5 * math.cos(math.radians(yaw)), -1.5 * math.sin(math.radians(yaw))
    prop("Props", "park_bin", (x + bx, 0, z + bz), color=MINT, visible_range=70)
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
    prop("Props", "lamp_post", (x + 2.4, 0, z + 2.4), rot=(0, 45, 0), color=CREAM, glow=GOLD, collide=False)
# Picnic lawn (south-east quadrant) and some street furniture by the car park.
for x, z, yaw in [(11, 9, 10), (15.5, 13, -20), (10, 15, 35)]:
    prop("Props", "picnic_table", (x, 0, z), rot=(0, yaw, 0), color=PEACH)
prop("Props", "bike_rack", (4.2, 0, 29), rot=(0, 90, 0), color=SKY)
prop("Props", "street_sign", (-2.6, 0, 32.4), rot=(0, 30, 0), color=CREAM)
prop("Props", "hydrant", (17.5, 0, 32.5), color=PEACH)
prop("Props", "street_bin", (-3.2, 0, 26), rot=(0, 90, 0), color=SKY)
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
    if 6 < x < 19 and 5 < z < 19:
        return False  # picnic lawn
    return True


placed = 0
while placed < 46:
    x, z = rng.uniform(-45, 45), rng.uniform(-45, 47)
    if clear(x, z):
        species = rng.choice(["round", "round", "pine", "poplar"])
        h = {"round": rng.uniform(4.5, 6.5), "pine": rng.uniform(5.0, 7.5), "poplar": rng.uniform(6.0, 8.5)}[species]
        tree("Trees", species, (x, 0, z), height=h, yaw=rng.uniform(0, 360),
             color=rng.choice([MINT, MINT, hexc('9df2a8'), hexc('ffd38a')]))
        placed += 1

# Car park: the family car (faces north, driver door on the west side) + parked cars.
S.node("FamilyCar", parent="Props", instance=CAR, props={"transform": xf((-3, 0, 40)), "body_color": f"Color({fmt(MINT)}, 1)"})
for x, col in [(-9, PEACH), (3, LAVENDER), (9, SKY)]:
    S.node("ParkedCar", parent="Props", instance=CAR, props={"transform": xf((x, 0, 40)), "body_color": f"Color({fmt(col)}, 1)",
                                                             "lights_on": "false"})
for x in range(-15, 16, 6):
    box("Props", "BayLine", (x, 0, 40), (0.12, 0.02, 5), CREAM, glow=True, collide=False)

# Tree belt on the hills outside the hedge: breaks up the horizon. Big trees and a
# long visible range, or the batcher would hide them past 110 m.
belt = 0
while belt < 140:
    x, z = rng.uniform(-128, 128), rng.uniform(-128, 128)
    d = max(abs(x), abs(z))
    if d < 54 or d > 126 or (abs(x) < 15 and z > 40):
        continue
    species = rng.choice(["round", "round", "pine", "pine", "poplar"])
    tree("Trees", species, (x, height(x, z) - 0.2, z), height=rng.uniform(7.0, 13.0), yaw=rng.uniform(0, 360),
         color=rng.choice([MINT, hexc("9df2a8"), hexc("6fd1b0"), hexc("ffd38a")]))
    S.nodes[-1] += "\nvisible_range = 450.0"
    belt += 1
# Copses inside the park: groups read as planted, scattered singles as props.
for cx, cz in [(-38, -36), (36, -38), (-40, 34), (38, 36), (-38, 2), (40, -6)]:
    for _ in range(6):
        x, z = cx + rng.uniform(-6, 6), cz + rng.uniform(-6, 6)
        if clear(x, z):
            tree("Trees", rng.choice(["round", "pine", "poplar"]), (x, 0, z), height=rng.uniform(5.0, 9.0),
                 yaw=rng.uniform(0, 360), color=rng.choice([MINT, hexc("9df2a8"), hexc("ffd38a")]))


# The neon city on the horizon in three layers; fog fades each further back.
WINDOW_COLORS = [hexc("ffd38a"), hexc("ffd38a"), hexc("ffb06b"), hexc("fff0c8"), hexc("ff7ad9"), hexc("7fd8ff")]
SKY_COLS = [hexc("ff26d9"), hexc("9933ff"), hexc("1accff")]


def skyline_layer(name, dist, heights, widths, depth, windows, dim):
    """Buildings around a square `dist` from the park, faces toward it, lit windows
    on the park side (`windows` per 100 m2 of face)."""
    group(name, parent="Skyline")
    for side in range(4):
        a = -dist - 20
        while a < dist + 20:
            w = rng.uniform(*widths)
            h = rng.uniform(*heights) * (1.8 if rng.random() < 0.08 else 1.0)
            dp = rng.uniform(*depth)
            back = dist + rng.uniform(0, 30) + dp / 2  # stagger the front line
            mid = a + w / 2
            col = tuple(c * dim for c in gradient(SKY_COLS, (mid + dist) / (2 * dist)))
            # side 0: north (-z), 1: south (+z), 2: west (-x), 3: east (+x)
            if side < 2:
                sz = -1 if side == 0 else 1
                pos, size = (mid, 0, sz * back), (w - 1.0, h, dp)
            else:
                sx = -1 if side == 2 else 1
                pos, size = (sx * back, 0, mid), (dp, h, w - 1.0)
            box(f"Skyline/{name}", "Bldg", pos, size, col, collide=False)
            n = int(w * h / 100 * windows)
            face = back - dp / 2 - 0.1  # distance of the park-facing wall
            for _ in range(n):
                u = rng.uniform(-w / 2 + 1.5, w / 2 - 1.5)
                v = round(rng.uniform(4, h - 3) / 3.5) * 3.5
                wc = tuple(c * dim for c in rng.choice(WINDOW_COLORS))
                if side < 2:
                    wpos, wsize = (mid + u, v, sz * face), (1.6, 1.1, 0.3)
                else:
                    wpos, wsize = (sx * face, v, mid + u), (0.3, 1.1, 1.6)
                box(f"Skyline/{name}", "Win", wpos, wsize, wc, glow=True, collide=False)
            a += w + rng.uniform(0, 4)


group("Skyline")
skyline_layer("Near", 160, (22, 55), (14, 26), (14, 24), 1.2, 1.0)
skyline_layer("Mid", 290, (40, 95), (20, 34), (18, 30), 0.7, 0.8)
skyline_layer("Far", 470, (70, 170), (26, 44), (24, 36), 0.35, 0.6)

S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH)

Path("scenes/story").mkdir(parents=True, exist_ok=True)
S.write("scenes/story/park_level.tscn")
print(f"wrote scenes/story/park_level.tscn: {COUNT['boxes']} boxes, {neon_props.COUNT['props']} props")
