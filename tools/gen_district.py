"""Generates scenes/district/district.tscn: the full 150 x 150 m district.

Run from the project root:  python3 tools/gen_district.py
Layout and coordinates: docs/specs/08-district.md. Visual plan: docs/district-plan.html.
Re-running overwrites the scene, so edit this file, not the .tscn.
"""
import importlib.util
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import neon_gen  # noqa: E402

neon_gen.init(2026)
from neon_gen import *  # noqa: E402,F401,F403
import neon_props  # noqa: E402
from neon_props import prop  # noqa: E402

# District-only resources (registered after the shared ones, so ids are stable).
CLUB = S.ext_res("Script", "res://scripts/district/club_controller.gd")
DANCE_SHADER = S.ext_res("Shader", "res://shaders/dance_floor.gdshader")
LINE_MAT = S.ext_res("Material", "res://assets/materials/neon_line.tres")
VEHICLE = S.ext_res("Script", "res://scripts/props/vehicle_prop.gd")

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
# Glow accents for lit windows and signs (kit), per area.
ACCENT = {
    "alley": hexc("ff6fb5"), "club": hexc("4dff6a"), "market": hexc("ffd36b"), "hotel": hexc("c8b8ff"),
    "rail": hexc("c8ff3d"), "plaza": hexc("fff4d6"), "docks": hexc("ff8a1e"),
}
# Alley test-room buildings dressed with the kit, facing the alley (left side +X, right -X).
ALLEY_KIT = {"L_Building1": PX, "L_Building2": PX, "L_Building3": PX,
             "R_Building1": NX, "R_Building2": NX, "R_Building3": NX}
# Yaw (degrees) that turns a prop's front (Blender +Y = Godot -Z) to face a direction.
FACE_N, FACE_S, FACE_W, FACE_E = 0, 180, 90, -90


def motorbike(parent, pos, yaw, color):
    """A parked motorcycle (VehicleProp, visual only) with a simple box collider."""
    S.node("Motorbike", "Node3D", parent=parent, props={
        "transform": xf(pos, (0, yaw, 0)), "script": f'ExtResource("{VEHICLE}")',
        "model": '"motorcycle"', "line_color": f"Color({fmt(color)}, 1)"})
    collider("MotorbikeCol", parent, (pos[0], 0.55, pos[2]), (0.5, 1.1, 2.0), rot=(0, yaw, 0))


# --- Root ------------------------------------------------------------------------
S.node("District", "Node3D", parent=None, groups=["navigation_source"])
group("Floors")

# Floor scheme (docs/rendering.md): wet asphalt for the streets and every open block, grid
# sidewalks along the block edges (see "Street furniture"), grid variants inside the hotel and club.
# Street floor (also the ground collider) + far shore; the canal is a gap between them.
floor_plane("Streets", -82, 82, -82, 58, STREET, STREET, y=0.0, energy=0.35, cell=3.0, paving=1)
floor_plane("FarShore", -82, 82, 75, 95, P["docks"][0], P["docks"][2], y=0.0, energy=0.3, cell=3.0, paving=1)
group("Ground")
collider("MainGround", "Ground", (0, -0.5, -12), (164, 1, 140))
collider("FarShoreGround", "Ground", (0, -0.5, 85), (164, 1, 20))
collider("CanalBed", "Ground", (0, -1.7, 66.5), (164, 1, 17))

# Area floors (visual only, slightly above the street floor).
floor_plane("AlleyFloor", -72, -30, -21, 21, P["alley"][0], P["alley"][2], paving=1)
floor_plane("PlazaFloor", -21, 21, -21, 21, P["plaza"][0], P["plaza"][2], paving=1)
floor_plane("MarketFloor", 30, 72, -21, 21, P["market"][0], P["market"][1], paving=1)
floor_plane("HotelFloor", -21, 21, -72, -30, P["hotel"][0], P["hotel"][1], paving=1)
floor_plane("RailFloor", -72, -30, -72, -30, P["rail"][0], P["rail"][1], paving=1)
floor_plane("ClubFloor", 30, 72, -72, -30, P["club"][0], P["club"][1], paving=1)
floor_plane("DocksFloor", -72, 72, 30, 58, P["docks"][0], P["docks"][1], paving=1)
# Interiors (above the block floors).
interior_floor("HotelLobbyFloor", -15, 15, -52, -34, P["hotel"][0], P["hotel"][1], kind="lobby", y=0.01, surface=None)
interior_floor("ClubInteriorFloor", 34, 68, -66, -38, P["club"][0], P["club"][1], kind="major", y=0.01, energy=0.4,
               surface=None)

# Canal water.
water_mat = S.sub_res("ShaderMaterial", {"shader": f'ExtResource("{WATER_SHADER}")'})
water_mesh = S.sub_res("PlaneMesh", {"material": f'SubResource("{water_mat}")', "size": "Vector2(164, 17)"})
S.node("Water", "MeshInstance3D", parent="Floors",
       props={"transform": xf((0, -1.2, 66.5)), "mesh": f'SubResource("{water_mesh}")', "cast_shadow": 0})

# --- Perimeter ring (closes the world) ---------------------------------------------
group("Perimeter")
# North edge: rail | hotel | club colours.
# Kit facades face into the district ("in"); towers above 24 m.
for x0, x1, key in [(-82, -26, "rail"), (-26, 26, "hotel"), (26, 82, "club")]:
    ring("Perimeter", x0, x1, -82, -72, P[key], (18, 32), depth=10, sides="n",
         style="tenement", faces="in", tower_above=24, ends=False, accent=ACCENT[key])
# West edge: rail (north), alley (middle), docks (south).
for z0, z1, key in [(-72, -26, "rail"), (-26, 26, "alley"), (26, 68, "docks")]:
    ring("Perimeter", -82, -72, z0, z1, P[key], (16, 30), depth=10, sides="w",
         style="tenement", faces="in", tower_above=24, ends=False, accent=ACCENT[key])
for z0, z1, key in [(-72, -26, "club"), (-26, 26, "market"), (26, 68, "docks")]:
    ring("Perimeter", 72, 82, z0, z1, P[key], (16, 30), depth=10, sides="e",
         style="tenement", faces="in", tower_above=24, ends=False, accent=ACCENT[key])
# Far shore warehouses (unreachable backdrop), facing the canal.
ring("Perimeter", -82, 82, 76, 92, P["docks"], (8, 18), depth=12, seg=(12, 20), sides="n",
     style="warehouse", faces="out", ends=False, accent=ACCENT["docks"])

# --- The Alley (start) ----------------------------------------------------------------
group("Alley")
spec = importlib.util.spec_from_file_location("gen_test_room", Path(__file__).with_name("gen_test_room.py"))
test_room = importlib.util.module_from_spec(spec)
spec.loader.exec_module(test_room)
AX = -51.0
for name, pos, size, col, extra in test_room.BOXES:
    if name in ("FrontWall", "BackWall", "BackGate"):
        continue  # the alley opens onto the streets at both ends
    if name in ALLEY_KIT:
        kit("Alley", name, (pos[0] + AX, pos[1], pos[2]), size, col, "tenement", faces=ALLEY_KIT[name],
            accent=ACCENT["alley"], lit=0.3)
        continue
    box("Alley", name, (pos[0] + AX, pos[1], pos[2]), size, col,
        panel=extra.get("panel_lines", 0.0), glow=extra.get("solid_glow", False),
        collide=extra.get("collide", True), thickness=extra.get("line_thickness"))
# Extend the alley walls to the block ends (test room covered z -18..12).
for zc, length in [(16.5, 9.0), (-19.5, 3.0)]:
    end_face = PZ if zc > 0 else NZ  # the block-end face onto the street
    kit("Alley", "L_Ext", (AX - 7.0, 0, zc), (4, rng.uniform(10, 14), length), P["alley"][0], "tenement",
        faces=PX | end_face, accent=ACCENT["alley"], lit=0.3)
    kit("Alley", "R_Ext", (AX + 7.0, 0, zc), (4, rng.uniform(10, 14), length), P["alley"][2], "tenement",
        faces=NX | end_face, accent=ACCENT["alley"], lit=0.3)
# Fill the rest of the block (west of the alley, east of the alley).
ring("Alley", -72, AX - 9.5, -21, 21, P["alley"], (10, 18), depth=AX - 9.5 + 72, sides="w",
     style="tenement", faces="in", accent=ACCENT["alley"], lit=0.3)
ring("Alley", AX + 9.5, -30, -21, 21, P["alley"], (10, 18), depth=-30 - (AX + 9.5), sides="e",
     style="shop", faces="out", accent=ACCENT["alley"], lit=0.3)
# Street clutter in the alley (test-room local x/z + AX). Spawns sit at z -16/-12/-11 near x 0..+-2.5,
# the jump steps at x 3.8 (z 2..7), the crouch overhang at z -8..-5: all kept clear.
ac = P["alley"]
prop("Alley", "vending_machine", (AX - 4.5, 0, 1.5), rot=(0, FACE_E, 0), color=ac[0], glow=hexc("ff6fb5"))
prop("Alley", "street_bin", (AX - 4.55, 0, 11.0), rot=(0, FACE_E, 0), color=ac[0])
prop("Alley", "street_bin", (AX - 4.55, 0, -3.6), rot=(0, FACE_E, 0), color=ac[1])
prop("Alley", "crate_stack", (AX - 4.3, 0, -15.0), rot=(0, FACE_E, 0), color=ac[1])
prop("Alley", "produce_crate", (AX - 3.2, 0, -16.5), rot=(0, 20, 0), color=ac[1], collide=False)
prop("Alley", "hydrant", (AX + 4.55, 0, 9.6), color=ac[2])
prop("Alley", "street_bin", (AX + 4.5, 0, -9.2), rot=(0, FACE_W, 0), color=ac[2])
for dx, dz, ry in [(2.4, 10.2, 0), (3.1, 10.9, 30), (4.0, -10.6, 15)]:
    prop("Alley", "traffic_cone", (AX + dx, 0, dz), rot=(0, ry, 0), color=hexc("ff6fb5"), collide=False)
prop("Alley", "street_sign", (AX + 4.5, 0, 14.5), rot=(0, FACE_W, 0), color=ac[2])
prop("Alley", "street_sign", (AX - 4.5, 0, -19.5), rot=(0, FACE_E, 0), color=ac[0])
# Landmark: tall vertical sign at the north mouth of the alley.
box("Alley", "LandmarkSignFrame", (AX + 4.8, 4.0, -20.0), (0.3, 9.0, 1.4), P["alley"][2], collide=False)
box("Alley", "LandmarkSignPanel", (AX + 4.62, 4.4, -20.0), (0.05, 8.2, 1.0), hexc("ff6fb5"), glow=True, collide=False)
loop_emitter("Alley", "SignBuzz", (AX + 4.4, 2.4, -20.0), "buzz_neon", volume_db=-14.0, unit_size=1.5, max_distance=25.0)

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
    a2 = k * 45 + 22.5
    th2 = math.radians(a2)
    # Benches face the fountain; lamp posts stand between them; planters on the outer ring.
    prop("Plaza", "bench", (13 * math.cos(th2), 0, 13 * math.sin(th2)), rot=(0, 90 - a2, 0), color=pc[1])
    prop("Plaza", "lamp_post", (13 * math.cos(th), 0, 13 * math.sin(th)), rot=(0, 90 - k * 45, 0), color=pc[0])
    prop("Plaza", "planter", (17.5 * math.cos(th), 0, 17.5 * math.sin(th)), rot=(0, rng.uniform(0, 90), 0),
         color=pc[0] if k % 2 else pc[2])
for sx in (-1, 1):
    for sz in (-1, 1):
        kit("Plaza", "CornerTower", (sx * 17.5, 0, sz * 17.5), (7, rng.uniform(24, 32), 7), pc[0] if sx < 0 else pc[2],
            "tower", accent=ACCENT["plaza"], lit=0.3)

# --- Night Market (east) ------------------------------------------------------------
group("Market")
mc = P["market"]
ring("Market", 30, 72, -21, 21, mc, (9, 16), depth=6,
     gaps=[("w", -5, 5), ("n", 46, 56), ("s", 46, 56)], style="shop", faces="both", accent=ACCENT["market"], lit=0.35)


PRODUCE = ["produce_crate", "produce_melons"]


def stall(parent, x, z, facing):
    """Market stall (lanterns built in) centred at (x, z); facing = +1 (south) or -1 (north).
    Produce sits on the counter top (y 1.06, front half) and on the display step at the back."""
    yaw = FACE_S if facing > 0 else FACE_N
    prop(parent, "market_stall", (x, 0, z), rot=(0, yaw, 0), color=mc[0])
    # Two produce crates per counter (fruit facets are line-heavy: ~8k line triangles each).
    for dx in (-0.65, 0.65):
        name = rng.choice(PRODUCE)
        col = rng.choice([mc[1], mc[2], hexc("ffe14d")])
        prop(parent, name, (x + dx, 1.06, z + facing * 0.22), rot=(0, yaw + rng.uniform(-8, 8), 0),
             color=col, collide=False)
    if rng.random() < 0.3:
        prop(parent, "produce_crate", (x + rng.choice([-0.6, 0.6]), 1.38, z - facing * 0.4), rot=(0, yaw, 0),
             color=rng.choice([mc[1], mc[2]]), collide=False)
    # A produce stand in the 1.5 m gap beside some stalls (out of the aisle).
    if rng.random() < 0.45:
        prop(parent, "produce_pile", (x + 2.5, 0, z - facing * 0.3), rot=(0, yaw, 0),
             color=rng.choice([mc[1], hexc("ffe14d")]))


for row_z, facing, xs in [(-10.5, 1, range(38, 66, 5)), (10.5, -1, range(38, 66, 5)), (0, 1, range(45, 62, 5))]:
    for x in xs:
        stall("Market", x + 0.5, row_z, facing)
# Torii gate at the west entrance (spans the 10 m gap in the block).
prop("Market", "torii_gate", (32.5, 0, 0), rot=(0, FACE_E, 0), color=mc[1])
for dz in (-1.6, 1.6):
    prop("Market", "lantern", (32.5, 4.55, dz), color=mc[0], glow=hexc("ffd36b"))
# Strings of lights across the aisles (4 m segments, hung from their top).
for z in (-5.5, 5.5):
    for i, x in enumerate(range(39, 64, 4)):
        prop("Market", "string_lights", (x, 4.4, z), color=mc[2], glow=mc[1] if i % 2 else hexc("ffd36b"))
# Noodle carts at the aisle ends and street furniture behind the rows (z +-12..15).
prop("Market", "noodle_cart", (64.8, 0, 0), rot=(0, FACE_W, 0), color=mc[1])
prop("Market", "noodle_cart", (40.0, 0, 0), rot=(0, FACE_E, 0), color=mc[2])
for x, z, yaw in [(39, -14.3, FACE_S), (57.5, -14.3, FACE_S), (43, 14.3, FACE_N), (62, 14.3, FACE_N)]:
    prop("Market", "vending_machine", (x, 0, z), rot=(0, yaw, 0), color=mc[rng.randrange(3)], glow=ACCENT["market"])
for x, z in [(41, -13.6), (60, -13.6), (58.5, 14.0), (39.5, 13.6)]:
    prop("Market", "street_bin", (x, 0, z), rot=(0, rng.uniform(-10, 10), 0), color=mc[0])
for x, z, yaw in [(62.5, -13.5, 0), (37.5, 12.8, 0), (65, 13.0, 90)]:
    prop("Market", "crate_stack", (x, 0, z), rot=(0, yaw, 0), color=mc[1])
for x, z in [(44.5, -13.8), (64.4, -12.0), (36.8, -13.0), (45.5, 13.9), (66.0, 5.0), (66.0, -5.6)]:
    prop("Market", rng.choice(["produce_crate", "produce_melons"]), (x, 0, z), rot=(0, rng.uniform(0, 90), 0),
         color=rng.choice([mc[1], mc[2]]), collide=False)
prop("Market", "bike_rack", (50, 0, 14.4), color=mc[2])
prop("Market", "bike_rack", (52.5, 0, -14.4), color=mc[2])
motorbike("Market", (48.0, 0, 13.6), 90, mc[0])
motorbike("Market", (55.0, 0, -13.6), -90, mc[1])

# --- Zenith Hotel (north centre) ----------------------------------------------------
group("Hotel")
hc = P["hotel"]
shell("Hotel", -15, 15, -52, -34, 9.0, hc[0], door=("s", -3, 3), glass_side="e",
      outside={"s": "tower", "w": "tower"}, accent=ACCENT["hotel"], clear={"n": (-4, 4, 9)})
kit("Hotel", "Tower", (0, 0, -63), (24, 30, 14), hc[1], "tower", accent=ACCENT["hotel"], lit=0.35)
box("Hotel", "TowerLogo", (0, 31.5, -56), (2.4, 2.4, 0.2), hc[2], rot=(0, 0, 45), glow=True, collide=False)
# Lobby interior.
for x in (-4.06, 0.0, 4.06):
    prop("Hotel", "reception_desk", (x, 0, -48.5), rot=(0, FACE_S, 0), color=hc[0])
box("Hotel", "LogoDiamond", (0, 5.6, -51.42), (1.5, 1.5, 0.08), hc[2], rot=(0, 0, 45), glow=True, collide=False)
box("Hotel", "LogoBar", (0, 3.9, -51.42), (6, 0.35, 0.05), hc[2], glow=True, collide=False)
loop_emitter("Hotel", "LogoBuzz", (0, 3.9, -51.2), "buzz_neon", volume_db=-16.0, unit_size=1.5, max_distance=20.0)
surface_area("HotelLobbySurface", -15, 15, -52, -34, "tile")
# Pendant lamps hang from the ceiling (underside at 8.8 m), two rows over the lobby.
for x in (-7, -2.5, 2.5, 7):
    for z in (-44, -40):
        prop("Hotel", "pendant_lamp", (x, 8.8, z), color=hc[0], glow=hexc("c06cff"), scale=1.4)
for x, z in [(-13, -36.2), (13, -36.2)]:
    prop("Hotel", "planter", (x, 0, z), rot=(0, rng.uniform(0, 90), 0), color=hc[1])
for x, z in [(-4.4, -35.6), (4.4, -35.6), (-13.5, -46.5), (13.8, -50.6), (10.5, -50.8)]:
    prop("Hotel", "potted_plant", (x, 0, z), rot=(0, rng.uniform(0, 90), 0), color=hexc("9b7bff"))
for x in (-7.6, 7.6):
    prop("Hotel", "planter", (x, 0, -50.4), rot=(0, rng.uniform(0, 90), 0), color=hc[1])
# Lounge by the glass wall: sofas facing west, coffee tables, armchairs opposite.
for z in (-46, -40):
    prop("Hotel", "sofa", (12.0, 0, z), rot=(0, FACE_W, 0), color=hc[1])
    prop("Hotel", "coffee_table", (10.2, 0, z), rot=(0, FACE_W, 0), color=hc[2], glow=hexc("c06cff"))
    for dz in (-0.75, 0.75):
        prop("Hotel", "armchair", (8.4, 0, z + dz), rot=(0, FACE_E, 0), color=hc[1])
# A second seating group west of the entrance (south-west, clear of the stairs at x -12..-9).
prop("Hotel", "sofa", (-6.0, 0, -38.2), rot=(0, FACE_S, 0), color=hc[1])
prop("Hotel", "coffee_table", (-6.0, 0, -36.6), color=hc[2], glow=hexc("c06cff"))
prop("Hotel", "armchair", (-7.9, 0, -36.4), rot=(0, FACE_E, 0), color=hc[1])
# Stairs up to the west mezzanine.
# Steps are visual; an invisible ramp underneath makes them walkable (29 deg).
for i in range(10):
    box("Hotel", "Step", (-10.5, 0, -37.5 - i * 0.8), (3.0, 0.45 * (i + 1), 0.8), hc[0], collide=False)
collider("StairRamp", "Hotel", (-10.5, 2.25 - 0.1, -41.1), (3.0, 0.2, math.hypot(8, 4.5)), rot=(math.degrees(math.atan2(4.5, 8)), 0, 0),
         surface="tile")
box("Hotel", "Mezzanine", (-10.5, 4.2, -48.5), (9.0, 0.3, 7.0), hc[0], panel=0.4, surface="tile")
box("Hotel", "MezzRail", (-6.0, 5.4, -48.5), (0.06, 0.06, 7.0), hc[2], collide=False, thickness=0.01)
box("Hotel", "MezzGlass", (-6.0, 4.5, -48.5), (0.05, 0.9, 7.0), hc[2], thickness=0.006)
prop("Hotel", "sofa", (-13.6, 4.35, -49), rot=(0, FACE_E, 0), color=hc[1])
prop("Hotel", "coffee_table", (-12.0, 4.35, -49), rot=(0, FACE_E, 0), color=hc[2], glow=hexc("c06cff"))
prop("Hotel", "potted_plant", (-14.3, 4.35, -51.5), color=hexc("9b7bff"))

# --- Rail Yard (north-west) ---------------------------------------------------------
group("RailYard")
rc = P["rail"]
box("RailYard", "TrackDeck", (-72, 5.5, -51), (76, 0.5, 4), rc[1], panel=0.4, surface="metal")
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
# Rumble while the train moves (LoopEmitter.motion_gain; full volume at ~top speed).
loop_emitter(path_of("RailYard", train), "Rumble", (-12.2, 1.0, 0), "train_rumble", volume_db=-2.0, unit_size=10.0,
             max_distance=90.0, motion=True, full_speed=14.0)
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
                prop("RailYard", "shipping_container", (x + 3, k * 2.59, zc),
                     rot=(0, 90 + rng.choice([0, 0, 3, -3, 180]), 0), color=rng.choice(rc))
                surface_last("metal")
        x += rng.uniform(7, 9.5)
# Fence along the street sides with a gate.
for a, b in [(-72, -40), (-36, -30)]:
    box("RailYard", "Fence", ((a + b) / 2, 0, -30.5), (b - a, 2.2, 0.1), rc[1], thickness=0.012)
for a, b in [(-72, -56), (-50, -31)]:
    box("RailYard", "Fence", (-30.5, 0, (a + b) / 2), (0.1, 2.2, b - a), rc[1], thickness=0.012)

# --- Nightclub "PRISM" (north-east) ---------------------------------------------------
group("Nightclub")
cc = P["club"]
shell("Nightclub", 34, 68, -66, -38, 10.0, hexc("6a1fb0"), door=("s", 49, 53),
      outside={"s": "warehouse", "w": "warehouse", "e": "warehouse"}, accent=ACCENT["club"], lit=0.15,
      clear={"e": (-60, -44, 4.0)})
# Facade: vertical PRISM sign, triangle logo, queue rails, bouncer booth.
box("Nightclub", "PrismSignFrame", (40, 0.5, -37.3), (2.2, 19, 0.4), cc[0], collide=False)
box("Nightclub", "PrismSign", (40, 1.0, -37.05), (1.6, 18, 0.1), cc[1], glow=True, collide=False)
loop_emitter("Nightclub", "SignBuzz", (40, 2.5, -36.8), "buzz_neon", volume_db=-14.0, unit_size=1.5, max_distance=25.0)
for rz in (0, 60, -60):
    off = {0: (0, -0.9), 60: (-0.78, 0.45), -60: (0.78, 0.45)}[rz]
    box("Nightclub", "Logo", (51 + off[0], 6.4 + off[1], -37.1), (3.0, 0.12, 0.08), cc[2], rot=(0, 0, rz), glow=True, collide=False)
for x in range(42, 49, 2):
    box("Nightclub", "QueuePost", (x, 0, -34.5), (0.1, 1.0, 0.1), cc[1], thickness=0.012)
box("Nightclub", "QueueRope", (45, 0.9, -34.5), (6, 0.05, 0.05), cc[1], collide=False, thickness=0.01)
box("Nightclub", "BouncerBooth", (55.5, 0, -35.5), (1.6, 2.4, 1.6), cc[0], panel=0.4)
# Interior: stage + DJ booth + speakers.
box("Nightclub", "Stage", (51, 0, -63), (14, 0.9, 4.4), cc[0], panel=0.4, surface="metal")
prop("Nightclub", "dj_booth", (51, 0.9, -62.2), rot=(0, FACE_S, 0), color=cc[1], glow=cc[2], scale=1.3)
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
# Speaker stacks (scale 1.5: 1.8 x 1.2 x 3.1 m) facing the floor. The pulsing cones (ClubController/Pulse,
# group "dynamic") are diamonds over the two woofers (model: x +-0.3, 0.51 m up, front face 0.4 m).
SPK = 1.5
for x in (44.8, 57.2):
    prop("Nightclub", "speaker_stack", (x, 0.9, -63.2), rot=(0, FACE_S, 0), color=cc[0], glow=cc[2], scale=SPK)
    for wx in (-0.3, 0.3):
        s = 0.34 * SPK
        cxw, cyw = x + wx * SPK, 0.9 + 0.51 * SPK
        # NeonBox origin is its base centre; rotated 45 deg about z, the centre sits at (-s/2, s/2) * 0.707.
        box(f"{CP}/Pulse", "Cone", (cxw + s * 0.3536 - CX, cyw - s * 0.3536, -63.2 + 0.41 * SPK + 0.02 - CZ),
            (s, s, 0.04), cc[1], rot=(0, 0, 45), collide=False, thickness=0.012, dynamic=True)
# Bar along the east wall: counters facing the room, stools, bottle shelves on the back wall.
for i in range(5):
    prop("Nightclub", "bar_counter", (63.5, 0, -52 + (i - 2) * 3.1), rot=(0, FACE_W, 0), color=cc[1])
for z in range(-58, -45, 2):
    prop("Nightclub", "bar_stool", (62.3, 0, z + 0.5), rot=(0, rng.uniform(0, 90), 0), color=cc[2])
for i in range(8):
    prop("Nightclub", "bottle_shelf", (67.25, 0, -52 + (i - 3.5) * 2.04), rot=(0, FACE_W, 0), color=cc[0],
         glow=cc[(i % 2) + 1])
# VIP mezzanine along the west wall + stairs along the south wall.
box("Nightclub", "VIPDeck", (37.3, 4.2, -52), (5.4, 0.3, 27.4), cc[0], panel=0.4, surface="metal")
box("Nightclub", "VIPRail", (40.0, 5.4, -53.5), (0.06, 0.06, 24.0), cc[2], collide=False, thickness=0.01)
box("Nightclub", "VIPGlass", (40.0, 4.5, -53.5), (0.05, 0.9, 24.0), cc[2], thickness=0.006)
for i in range(10):
    box("Nightclub", "Step", (46.0 - i * 0.6, 0, -39.6), (0.6, 0.45 * (i + 1), 2.0), cc[0], collide=False)
collider("StairRamp", "Nightclub", (43.3, 2.25 - 0.1, -39.6), (math.hypot(6, 4.5), 0.2, 2.0), rot=(0, 0, -math.degrees(math.atan2(4.5, 6))),
         surface="metal")
surface_area("ClubBarSurface", 61, 68, -59, -44, "wood")
for z in (-60, -52, -44):
    prop("Nightclub", "sofa", (35.4, 4.35, z), rot=(0, FACE_E, 0), color=cc[1])
    prop("Nightclub", "coffee_table", (36.9, 4.35, z), rot=(0, FACE_E, 0), color=cc[2])
# Dance-floor frame (tiles are the DanceFloor shader under the controller).
for dx, dz, sx, sz in [(0, -6.1, 12.4, 0.1), (0, 6.1, 12.4, 0.1), (-6.1, 0, 0.1, 12.2), (6.1, 0, 0.1, 12.2)]:
    box("Nightclub", "DanceFloorEdge", (51 + dx, 0, -52 + dz), (sx, 0.05, sz), cc[1], glow=True, collide=False)

# --- Docks & Canal (south) ------------------------------------------------------------
group("Docks")
dc = P["docks"]
for x in (-58, -30, -2, 26, 54):
    w = rng.uniform(15, 18)
    kit("Docks", "Warehouse", (x, 0, 37), (w, 9, 12), dc[0], "warehouse", accent=ACCENT["docks"], roof=False,
        clear=(-2.8, 2.8, 5.6))
    box("Docks", "Roof", (x, 9, 37), (w, 0.4, 12.4), dc[0])
    box("Docks", "DoorStrip", (x, 5.2, 43.05), (5, 0.25, 0.1), dc[1], glow=True, collide=False)
    box("Docks", "Door", (x, 0, 43.0), (5, 5, 0.1), dc[1], panel=0.3)
CRANE_X = 8.0
for x in range(-70, 71, 6):
    if abs(x - CRANE_X) < 5:
        continue  # the crane leg stands here
    prop("Docks", "bollard", (x, 0, 56.8), color=dc[1])
# Crate stacks, pallets and a few containers along the warehouse fronts (doors stay clear).
for i, x in enumerate((-58, -30, -2, 26, 54)):
    for side in (-1, 1):
        if rng.random() < 0.8:
            prop("Docks", "crate_stack", (x + side * 6.0, 0, 44.6), rot=(0, rng.choice([0, 180]), 0),
                 color=dc[1] if (i + side) % 2 else dc[2])
    prop("Docks", "street_bin", (x + 3.6, 0, 43.6), color=dc[2])
for x, z in [(-68, 46), (68, 46), (-16, 46.2), (40, 46.2)]:
    prop("Docks", "shipping_container", (x, 0, z), rot=(0, 90 + rng.choice([0, 4, -4]), 0), color=rng.choice(dc[:2]))
    surface_last("metal")
for x in range(-66, 67, 22):
    if abs(x - CRANE_X) > 6:
        prop("Docks", "lamp_post", (x, 0, 56.0), rot=(0, FACE_S, 0), color=dc[2], glow=dc[1])
box("Docks", "Railing", (0, 1.0, 57.6), (144, 0.06, 0.06), dc[2], collide=False, thickness=0.012)
for x in range(-72, 73, 4):
    box("Docks", "RailPost", (x, 0, 57.6), (0.06, 1.0, 0.06), dc[2], collide=False, thickness=0.01)
box("Docks", "QuayWall", (0, -1.2, 58.25), (144, 1.2, 0.5), dc[0], panel=0.5)
collider("CanalBarrier", "Docks", (0, 1.5, 58.2), (150, 3, 0.4))
for x in (-52, -18, 18, 52):  # water lapping against the quay wall
    loop_emitter("Docks", "WaterLap", (x, -0.6, 59.2), "water_lap", volume_db=-8.0, unit_size=5.0, max_distance=40.0)
# Gantry crane spanning the canal (model span 12 m between legs; x1.5 puts the legs on the
# quay edge at z 57.5 and on the far shore at z 75.5).
prop("Docks", "gantry_crane", (CRANE_X, 0, 66.5), rot=(0, 90, 0), color=dc[1], glow=dc[2], scale=1.5)
# Moored boats (visual only: the canal is behind the quay barrier).
for x, z, yaw in [(-40, 64, 90), (-15, 68, -90), (35, 65, 90), (-58, 70, -90)]:
    prop("Docks", "small_boat", (x, -1.55, z), rot=(0, yaw, 0), color=dc[0], glow=dc[1], scale=1.4, collide=False)

# --- Street furniture ------------------------------------------------------------------
# Lamp posts on alternating sidewalks of the four streets between the blocks, each with a piece of
# clutter beside it. Intersections (where the Plaza encounter spawns, +-25.5) stay clear.
group("Street")
BLOCKS = {"alley": (-72, -30, -21, 21), "plaza": (-21, 21, -21, 21), "market": (30, 72, -21, 21),
          "hotel": (-21, 21, -72, -30), "rail": (-72, -30, -72, -30), "club": (30, 72, -72, -30),
          "docks": (-72, 72, 30, 58)}


def area_at(x, z):
    """Palette key of the block nearest to a street point."""
    def dist(r):
        dx = max(r[0] - x, 0, x - r[1])
        dz = max(r[2] - z, 0, z - r[3])
        return math.hypot(dx, dz)
    return min(BLOCKS, key=lambda k: dist(BLOCKS[k]))


# Sidewalks: a 2 m grid strip outside every block edge that faces a street, kerb on the road side.
SIDES = {"alley": "esn", "plaza": "nsew", "market": "wns", "hotel": "swe", "rail": "es", "club": "ws", "docks": "n"}
for key, sides in SIDES.items():
    bx0, bx1, bz0, bz1 = BLOCKS[key]
    c = P[key]
    for side in sides:
        if side == "n":
            sidewalk(f"Walk_{key}_n", bx0, bx1, bz0 - 2, bz0, c[0], c[-1], kerb="n", energy=0.45)
        elif side == "s":
            sidewalk(f"Walk_{key}_s", bx0, bx1, bz1, bz1 + 2, c[0], c[-1], kerb="s", energy=0.45)
        elif side == "w":
            sidewalk(f"Walk_{key}_w", bx0 - 2, bx0, bz0, bz1, c[0], c[0], kerb="w", energy=0.45)
        else:
            sidewalk(f"Walk_{key}_e", bx1, bx1 + 2, bz0, bz1, c[0], c[0], kerb="e", energy=0.45)


def street_spot(x, z, face_yaw, along_x, i):
    key = area_at(x, z)
    c = P[key]
    prop("Street", "lamp_post", (x, 0, z), rot=(0, face_yaw, 0), color=c[1], glow=ACCENT[key])
    # Key light under every other lamp head (lamps alternate sides, so one light per ~28 m of street;
    # docs/rendering.md rules 1 and 5).
    if i % 2 == 0:
        S.node("LampLight", "OmniLight3D", parent="Street", props={
            "transform": xf((x, 4.2, z)), "light_color": f"Color({fmt(ACCENT[key])}, 1)", "light_energy": 1.5,
            "omni_range": 12.0, "omni_attenuation": 1.2, "shadow_enabled": "false"})
    kind = ["street_bin", "hydrant", "bike_rack", "street_sign", "street_bin", "bike_rack"][i % 6]
    px, pz = (x + 2.2, z) if along_x else (x, z + 2.2)
    prop("Street", kind, (px, 0, pz), rot=(0, face_yaw + (90 if kind == "bike_rack" and not along_x else 0), 0),
         color=c[0])


def near_cross(v):
    return abs(abs(v) - 25.5) < 6.5


i = 0
for zc in (-25.5, 25.5):
    for k, x in enumerate(range(-66, 67, 14)):
        if near_cross(x):
            continue
        z = zc + (3.1 if k % 2 == 0 else -3.1)
        street_spot(x, z, FACE_N if z > zc else FACE_S, True, i)
        i += 1
for xc in (-25.5, 25.5):
    for k, z in enumerate(range(-66, 20, 14)):
        if near_cross(z):
            continue
        x = xc + (3.1 if k % 2 == 0 else -3.1)
        street_spot(x, z, FACE_W if x > xc else FACE_E, False, i)
        i += 1

# --- Encounters + area zones ------------------------------------------------------------
group("Encounters")
encounter("Alley", [2, 3], ENEMY["alley"], (-51, 1.5, -3), (9, 3, 4),
          [(-51, 0, -16), (-48.5, 0, -12), (-53.5, 0, -11)], tiers={"grunt": 1})
encounter("Market", [3, 3], ENEMY["market"], (35.5, 1.5, 0), (4, 3, 8),
          [(63, 0, -5), (63, 0, 5), (50, 0, -5.2), (50, 0, 5.2)], tiers={"grunt": 4, "armored": 1})
encounter("Plaza", [3, 4, 4], ENEMY["plaza"], (0, 1.5, 0), (18, 3, 18),
          [(-25.5, 0, -25.5), (25.5, 0, -25.5), (25.5, 0, 25.5), (-25.5, 0, 25.5), (5, 0, -15)], tiers={"grunt": 2, "armored": 2, "heavy": 1}, heavy_from=1, max_heavy=2)
encounter("Hotel", [2, 3], ENEMY["hotel"], (0, 1.5, -37.5), (10, 3, 4),
          [(-10.5, 4.5, -50), (8, 0, -48), (-3, 0, -46), (11, 0, -36.5)], tiers={"grunt": 2, "armored": 1})
encounter("RailYard", [3, 3], ENEMY["rail"], (-50, 1.5, -51), (34, 3, 7),
          [(-66, 0, -48.5), (-56, 0, -53.5), (-44, 1, -56.5), (-64, 0, -53.5)], tiers={"grunt": 2, "armored": 2, "heavy": 1})
encounter("Nightclub", [3, 4], ENEMY["club"], (51, 1.5, -41), (6, 3, 4),
          [(51, 0, -55), (37, 4.5, -58), (37, 4.5, -46), (60.5, 0, -58)], tiers={"grunt": 2, "armored": 1})
encounter("Docks", [3, 4], ENEMY["docks"], (0, 1.5, 50), (140, 3, 12),
          [(-45, 0, 52), (15, 0, 50), (45, 0, 52), (-15, 0, 53)], tiers={"grunt": 2, "armored": 2, "heavy": 1})

group("Zones")
# Ambience beds per area (spec 18); the streets between blocks use Main's default (amb_city).
zone("The Alley", P["alley"][0], -72, -30, -21, 21, ambience="amb_city")
zone("Plaza", P["plaza"][0], -21, 21, -21, 21, ambience="amb_city")
zone("Night Market", P["market"][0], 30, 72, -21, 21, ambience="amb_market")
zone("Zenith Hotel", P["hotel"][2], -21, 21, -72, -30, ambience="amb_hotel")
zone("Rail Yard", P["rail"][0], -72, -30, -72, -30, ambience="amb_railyard")
zone("PRISM", P["club"][1], 30, 72, -72, -30, ambience="amb_club_ext")
zone("Docks", P["docks"][2], -72, 72, 30, 58, ambience="amb_docks")
# Inside the club the ClubController's music is the sound: no bed (smaller zone wins).
zone("PRISM Interior", P["club"][1], 34, 68, -66, -38, ambience="none", banner=False, height=10.0)

# --- Navigation + batching -------------------------------------------------------------
S.node("NavRegion", parent=".", instance=NAV)
S.node("StaticBatcher", parent=".", instance=BATCH)

S.write("scenes/district/district.tscn")
print(f"wrote scenes/district/district.tscn: {COUNT['boxes']} boxes ({COUNT['kit']} kit buildings), "
      f"{neon_props.COUNT['props']} props")
