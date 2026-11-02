"""Generates scenes/story/chase_level.tscn: the road home (spec 10, beats 2-3).

Suburbs at golden hour give way to the neon city; the intersection (moved at
runtime by ChaseDirector to the impact point) has a cross street for the truck.
Run from the project root:  python3 tools/gen_chase.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import neon_gen  # noqa: E402

neon_gen.init(1111)
from neon_gen import *  # noqa: E402,F401,F403

TREE = S.ext_res("PackedScene", "res://scenes/props/tree.tscn")
GOLD = hexc("ffc861")
PEACH = hexc("ff9f6b")
MINT = hexc("7fe3c4")
CREAM = hexc("fff4d6")
CITY = [hexc("ff26d9"), hexc("9933ff"), hexc("1accff")]

S.node("Road", "Node3D", parent=None)
group("Floors")
floor_plane("Fields", -400, 400, -1500, 100, MINT, GOLD, y=0.0, energy=0.22, cell=6.0)
floor_plane("Asphalt", -7, 7, -1500, 60, CREAM, GOLD, y=0.006, energy=0.35, cell=7.0)
group("Props")
for z in range(40, -1480, -12):
    box("Props", "Dash", (0, 0, z), (0.18, 0.02, 4.5), CREAM, glow=True, collide=False)
for x in (-6.8, 6.8):
    box("Props", "EdgeLine", (x, 0, -720), (0.14, 0.02, 1560), GOLD, glow=True, collide=False)
for z in range(20, -1460, -36):
    for x in (-8.5, 8.5):
        box("Props", "LampPost", (x, 0, z), (0.16, 6.5, 0.16), CREAM, collide=False)
        box("Props", "LampArm", (x * 0.85, 6.5, z), (abs(x) * 0.3, 0.1, 0.12), CREAM, collide=False)
        box("Props", "Lamp", (x * 0.72, 6.35, z), (0.7, 0.12, 0.35), GOLD, glow=True, collide=False)

# Suburbs: houses with pitched roofs and trees, for the first 500 m.
group("Suburbs")
for side in (-1, 1):
    z = 10.0
    while z > -520:
        x = side * rng.uniform(16, 24)
        w, d, h = rng.uniform(7, 10), rng.uniform(7, 9), rng.uniform(3.5, 6)
        col = rng.choice([GOLD, PEACH, MINT])
        # Kit house facade toward the road (lit windows at golden hour).
        kit("Suburbs", "House", (x, 0, z), (w, h, d), col, "house", faces=PX if side < 0 else NX, accent=GOLD,
            lit=0.4, roof=False)
        for s2 in (-1, 1):
            box("Suburbs", "Roof", (x, h, z + s2 * d * 0.25), (w + 0.4, 0.15, d * 0.56), col, rot=(s2 * 30, 0, 0))
        if rng.random() < 0.8:
            S.node("Tree", parent="Suburbs", instance=TREE, props={
                "transform": xf((x - side * rng.uniform(6, 8), 0, z + rng.uniform(-6, 6))), "height": round(rng.uniform(4, 7), 2)})
        z -= rng.uniform(20, 28)

# The city: towers rise as the road nears the centre.
group("City")
for side in (-1, 1):
    z = -520.0
    while z > -1480:
        if -1125 < z < -1075:
            z -= 9
            continue  # keep the cross street open
        t = min(1.0, (-z - 520) / 800)
        h = rng.uniform(18, 35) + t * rng.uniform(25, 60)
        w = rng.uniform(12, 20)
        road = PX if side < 0 else NX
        kit("City", "Tower", (side * rng.uniform(20, 30), 0, z), (rng.uniform(12, 18), h, w), rng.choice(CITY), "tower",
            faces=road | PZ | NZ, accent=hexc("ff6fb5"), lit=0.3)
        if rng.random() < 0.5:
            box("City", "Sign", (side * 12.9, rng.uniform(6, 16), z), (0.1, rng.uniform(3, 7), 1.2), rng.choice(CITY + [GOLD]), glow=True, collide=False)
        z -= w + rng.uniform(1, 5)
    # Back row of taller towers for the skyline.
    z = -600.0
    while z > -1480:
        kit("City", "BackTower", (side * rng.uniform(45, 70), 0, z), (rng.uniform(14, 24), rng.uniform(50, 110), rng.uniform(14, 24)),
            rng.choice(CITY), "tower", faces=PX if side < 0 else NX, accent=hexc("ff6fb5"), lit=0.3)
        z -= rng.uniform(26, 40)

# Intersection (positioned at the impact point at runtime).
group("Intersection")
floor_plane("CrossStreet", -220, 220, -1108, -1092, CREAM, GOLD, y=0.008, energy=0.35, cell=7.0)
for x, z in [(-8.5, -1090), (8.5, -1110)]:
    box("Intersection", "SignalPole", (x, 0, z), (0.2, 5.5, 0.2), CREAM)
    box("Intersection", "SignalHead", (x, 5.5, z), (0.4, 1.1, 0.4), CREAM)
    box("Intersection", "SignalGreen", (x, 5.6, z + (0.21 if z < -1100 else -0.21)), (0.25, 0.25, 0.03), hexc("4dff6a"), glow=True, collide=False)
for x in range(-200, 201, 12):
    if abs(x) > 9:
        box("Intersection", "CrossDash", (x, 0, -1100), (4.5, 0.02, 0.18), CREAM, glow=True, collide=False)

S.node("StaticBatcher", parent=".", instance=BATCH)
S.write("scenes/story/chase_level.tscn")
print(f"wrote scenes/story/chase_level.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings)")
