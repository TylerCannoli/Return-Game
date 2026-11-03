"""Builds the detailed suited character (spec 20, task 3) and exports a GLB.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_suit_character.py -- assets/models/characters/suit.glb

Target: the receptionist in docs/reference/art-target-hotel.png. Same joints and
part names as the angular body (Pelvis, Chest, Head, ArmL/R, ThighL/R, ShinL/R)
so NeonMannequin can use it, but with real suit detail: jacket with notch
lapels, tie and knot, shirt collar, buttons, pockets, front opening,
sleeves with shirt cuffs, hands with fingers, creased trousers, dress
shoes, a faceted face with nose, brow, ears and slicked hair.

Detail lines come from geometry: lapels, tie, pockets and seams are thin raised
strips laid on the jacket surface, so their borders are hard (90 degree) edges
that show in every line mode, while the 8-sided body sections (45 degrees
between faces) drop out at a high threshold. Blender: Z up, facing +Y.
"""
import math
import sys

import bmesh
import bpy
from mathutils import Vector

JOINTS = {
    "Pelvis": (0, 0, 0.98), "HipL": (-0.11, 0, 0.94), "HipR": (0.11, 0, 0.94),
    "KneeL": (-0.11, 0, 0.49), "KneeR": (0.11, 0, 0.49), "Chest": (0, 0, 1.32),
    "ShoulderL": (-0.26, 0, 1.50), "ShoulderR": (0.26, 0, 1.50), "Head": (0, 0, 1.74),
}
SEG = 8  # body sections: 45 degrees between faces

# Jacket cross-sections (z, rx, ry, y offset). Front face is flat (8-gon, offset).
TORSO = [
    (0.86, 0.172, 0.118, 0.004),
    (0.98, 0.166, 0.112, 0.004),
    (1.10, 0.150, 0.102, 0.006),
    (1.25, 0.176, 0.112, 0.012),
    (1.42, 0.214, 0.124, 0.016),
    (1.52, 0.210, 0.110, 0.006),
    (1.575, 0.120, 0.086, 0.0),
]


def clear():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def new_object(name, bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def ring_angle(i, segments, vertex_front):
    # vertex_front puts a vertex (a crease) at +Y; otherwise a flat face faces +Y.
    off = 0.0 if vertex_front else 0.5
    return (i + off) / segments * math.tau + (math.pi / 2 if vertex_front else 0.0)


def loft(name, rings, segments=SEG, x=0.0, crease=False, caps=True):
    """Faceted section through cross-sections [(z, rx, ry, y_offset)]."""
    bm = bmesh.new()
    loops = []
    for z, rx, ry, yo in rings:
        loop = []
        for i in range(segments):
            a = ring_angle(i, segments, crease)
            loop.append(bm.verts.new((x + rx * math.cos(a), yo + ry * math.sin(a), z)))
        loops.append(loop)
    for k in range(len(loops) - 1):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((loops[k][i], loops[k][j], loops[k + 1][j], loops[k + 1][i]))
    if caps:
        bm.faces.new(list(reversed(loops[0])))
        bm.faces.new(loops[-1])
    return new_object(name, bm)


def block(name, size, loc, top=(1.0, 1.0), bottom=(1.0, 1.0), front=(1.0, 1.0)):
    """Box with tapered top/bottom (x, y scale) and a tapered front (+Y) end (x, z scale)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        sx, sy = top if v.co.z > 0 else bottom
        fx, fz = front if v.co.y > 0 else (1.0, 1.0)
        v.co.x = v.co.x * size[0] * sx * fx + loc[0]
        v.co.y = v.co.y * size[1] * sy + loc[1]
        v.co.z = v.co.z * size[2] * fz + loc[2]
    return new_object(name, bm)


def gem(name, radii, loc):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = radii
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o


# --- strips laid on the jacket front ------------------------------------------

def ring_at(rings, z):
    for (z0, *a), (z1, *b) in zip(rings, rings[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            return [p + (q - p) * t for p, q in zip(a, b)]
    raise ValueError(f"z {z} outside the section")


def surface_y(rings, crease, x, z, segments=SEG):
    """Y of a loft's front surface at (x, z): intersect the polygon's front edges."""
    rx, ry, yo = ring_at(rings, z)
    pts = [(rx * math.cos(ring_angle(i, segments, crease)), yo + ry * math.sin(ring_angle(i, segments, crease)))
           for i in range(segments)]
    best = None
    for i in range(segments):
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % segments]
        if max(ay, by) <= yo or not (min(ax, bx) - 1e-6 <= x <= max(ax, bx) + 1e-6) or abs(bx - ax) < 1e-9:
            continue
        y = ay + (by - ay) * (x - ax) / (bx - ax)
        best = y if best is None else max(best, y)
    if best is None:
        raise ValueError(f"x {x} outside the front at z {z}")
    return best


def torso_front_y(x, z):
    return surface_y(TORSO, False, x, z)


def strip(name, rows, lift=0.008, depth=0.02):
    """A raised panel following the jacket front. rows: [(z, x_a, x_b)] top to bottom
    or bottom to top. Lifted `lift` off the surface, sunk `depth` into it."""
    bm = bmesh.new()
    front, back = [], []
    for z, xa, xb in rows:
        f, b = [], []
        for x in (xa, xb):
            y = torso_front_y(x, z)
            f.append(bm.verts.new((x, y + lift, z)))
            b.append(bm.verts.new((x, y - depth, z)))
        front.append(f)
        back.append(b)
    for k in range(len(rows) - 1):
        bm.faces.new((front[k][0], front[k][1], front[k + 1][1], front[k + 1][0]))
        bm.faces.new((back[k][1], back[k][0], back[k + 1][0], back[k + 1][1]))
        for s in (0, 1):
            bm.faces.new((front[k][s], back[k][s], back[k + 1][s], front[k + 1][s]))
    for k in (0, len(rows) - 1):
        bm.faces.new((front[k][0], front[k][1], back[k][1], back[k][0]))
    return new_object(name, bm)


def mirror_rows(rows):
    return [(z, -xb, -xa) for z, xa, xb in rows]


# --- assembly ------------------------------------------------------------------

def join(name, objs, joint):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name
    o.data.name = name
    bpy.context.scene.cursor.location = Vector(JOINTS[joint])
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    for p in o.data.polygons:
        p.use_smooth = False
    return o


# Face style: "sculpt" (brows, eyes, mouth), "clean" (mask-like) or "shades"
# (sunglasses). Override from the command line: ... -- out.glb --face clean
FACE = "sculpt"

# Skull cross-sections. 10 sides with a vertex at the front: the faces meet at
# ~42 degrees there, soft enough that no line splits the face at a 50 degree threshold.
SKULL_SEG = 10
SKULL = [
    (1.665, 0.040, 0.034, 0.050),   # chin
    (1.700, 0.070, 0.080, 0.022),   # jaw
    (1.745, 0.084, 0.098, 0.006),   # cheekbones
    (1.795, 0.088, 0.104, 0.000),   # brow
    (1.845, 0.084, 0.098, -0.006),
    (1.885, 0.060, 0.074, -0.012),
    (1.902, 0.022, 0.026, -0.012),  # crown
]


def skull_front_y(x, z):
    return surface_y(SKULL, True, x, z, SKULL_SEG)


def plate(name, corners, lift=0.003, depth=0.012, surf=None):
    """A thin raised polygon on a surface. corners: (x, z) points in order; put a
    point at x = 0 where it crosses the face's centre ridge so it doesn't sink."""
    surf = surf or skull_front_y
    bm = bmesh.new()
    f = [bm.verts.new((x, surf(x, z) + lift, z)) for x, z in corners]
    b = [bm.verts.new((x, surf(x, z) - depth, z)) for x, z in corners]
    bm.faces.new(f)
    bm.faces.new(list(reversed(b)))
    n = len(corners)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[j], f[i], b[i], b[j]))
    return new_object(name, bm)


def mirror_x(corners):
    return [(-x, z) for x, z in reversed(corners)]


def nose():
    y_top = skull_front_y(0.0, 1.792)
    y_base = skull_front_y(0.0, 1.75)
    bm = bmesh.new()
    for co in [(0, y_top + 0.002, 1.792), (0, y_base + 0.026, 1.752), (-0.017, y_base + 0.004, 1.746),
               (0.017, y_base + 0.004, 1.746), (0, y_base - 0.012, 1.77)]:
        bm.verts.new(co)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    return new_object("Nose", bm)


def build_head():
    parts = [loft("Skull", SKULL, segments=SKULL_SEG, crease=True)]
    # Slicked-back hair: a shell over the crown, hairline set back from the brow.
    parts.append(loft("Hair", [
        (1.815, 0.094, 0.098, -0.018),
        (1.850, 0.092, 0.106, -0.008),
        (1.888, 0.068, 0.084, -0.012),
        (1.910, 0.026, 0.032, -0.014),
    ]))
    parts.append(nose())
    parts.append(loft("Neck", [(1.55, 0.052, 0.05, 0.0), (1.69, 0.048, 0.046, 0.004)], segments=6))
    if FACE != "clean":
        for sx in (-1, 1):
            parts.append(block(f"Ear{sx}", (0.016, 0.03, 0.05), (0.089 * sx, -0.004, 1.77),
                               top=(0.8, 0.8), bottom=(0.7, 0.6)))
        parts.append(plate("Mouth", [(-0.022, 1.704), (0.0, 1.704), (0.022, 1.704), (0.022, 1.707), (0.0, 1.707),
                                     (-0.022, 1.707)], lift=0.006))
    if FACE == "sculpt":
        # Stern brows (inner ends low) and narrow eye slits.
        brow = [(-0.064, 1.808), (-0.016, 1.797), (-0.016, 1.804), (-0.064, 1.817)]
        eye = [(-0.052, 1.783), (-0.024, 1.781), (-0.024, 1.785), (-0.052, 1.787)]
        parts += [plate("BrowL", brow, lift=0.009), plate("BrowR", mirror_x(brow), lift=0.009),
                  plate("EyeL", eye, lift=0.007), plate("EyeR", mirror_x(eye), lift=0.007)]
    elif FACE == "shades":
        lens = [(-0.064, 1.776), (-0.012, 1.774), (-0.014, 1.799), (-0.066, 1.801)]
        parts += [plate("LensL", lens, lift=0.013), plate("LensR", mirror_x(lens), lift=0.013),
                  plate("Bridge", [(-0.013, 1.792), (0.0, 1.792), (0.013, 1.792), (0.013, 1.797), (0.0, 1.797),
                                   (-0.013, 1.797)], lift=0.013)]
    return join("Head", parts, "Head")


def build_chest():
    parts = [loft("Jacket", TORSO)]
    # Shirt collar band around the neck, with collar points over the tie knot.
    parts.append(loft("Collar", [(1.55, 0.072, 0.068, 0.006), (1.605, 0.066, 0.062, 0.006)], segments=SEG))
    for sx in (-1, 1):
        parts.append(block(f"CollarPt{sx}", (0.03, 0.012, 0.04), (0.025 * sx, 0.07, 1.545), bottom=(0.3, 1.0)))
    # Notch lapels: widest just under the notch, meeting at the button.
    lapel = [
        (1.15, -0.008, -0.022),
        (1.25, -0.022, -0.090),
        (1.35, -0.036, -0.138),
        (1.43, -0.046, -0.156),
        (1.448, -0.048, -0.156),
        (1.462, -0.050, -0.112),  # the notch
        (1.52, -0.056, -0.104),
        (1.565, -0.060, -0.086),
    ]
    parts.append(strip("LapelL", lapel, lift=0.01))
    parts.append(strip("LapelR", mirror_rows(lapel), lift=0.01))
    # Tie: knot, then the blade down to the button.
    parts.append(strip("TieKnot", [(1.505, -0.016, 0.016), (1.545, -0.022, 0.022)], lift=0.016))
    parts.append(strip("Tie", [(1.16, -0.004, 0.004), (1.18, -0.030, 0.030), (1.30, -0.026, 0.026),
                               (1.50, -0.012, 0.012)], lift=0.012))
    # Front opening below the button: two edges flaring to the hem.
    for sx in (-1, 1):
        rows = [(0.87, 0.085 * sx - 0.006, 0.085 * sx + 0.006), (1.0, 0.03 * sx - 0.006, 0.03 * sx + 0.006),
                (1.14, -0.006, 0.006)]
        parts.append(strip(f"Opening{sx}", rows, lift=0.006))
    # Buttons, breast pocket, hip pocket flaps.
    for z in (1.15, 1.06):
        parts.append(block(f"Button{z}", (0.018, 0.012, 0.018), (0, torso_front_y(0.0, z) + 0.012, z)))
    parts.append(strip("BreastPocket", [(1.345, -0.172, -0.098), (1.362, -0.172, -0.098)], lift=0.006))
    for sx in (-1, 1):
        xa, xb = sorted((0.065 * sx, 0.145 * sx))
        parts.append(strip(f"HipPocket{sx}", [(0.985, xa, xb), (1.02, xa, xb)], lift=0.007))
    return join("Chest", parts, "Chest")


def build_pelvis():
    hips = loft("Hips", [(0.86, 0.118, 0.085, 0.0), (0.93, 0.158, 0.108, 0.0),
                         (1.05, 0.148, 0.1, 0.0), (1.1, 0.13, 0.09, 0.0)])
    return join("Pelvis", [hips], "Pelvis")


def build_arm(side, sx):
    x = 0.255 * sx
    upper = loft(f"Upper{side}", [(1.22, 0.049, 0.052, 0.0), (1.36, 0.054, 0.057, 0.0),
                                  (1.50, 0.058, 0.062, 0.0)], x=x - 0.01 * sx)
    fore = loft(f"Fore{side}", [(0.99, 0.045, 0.047, 0.006), (1.12, 0.047, 0.049, 0.004),
                                (1.24, 0.049, 0.052, 0.0)], x=x - 0.004 * sx)
    cuff = loft(f"Cuff{side}", [(0.955, 0.036, 0.038, 0.008), (1.0, 0.038, 0.04, 0.008)], x=x - 0.004 * sx)
    palm = block(f"Palm{side}", (0.042, 0.085, 0.085), (x - 0.004 * sx, 0.01, 0.905), bottom=(0.85, 0.9))
    fingers = block(f"Fingers{side}", (0.036, 0.078, 0.07), (x - 0.008 * sx, 0.016, 0.83),
                    top=(0.95, 0.95), bottom=(0.7, 0.85))
    thumb = loft(f"Thumb{side}", [(0.865, 0.014, 0.016, 0.052), (0.93, 0.018, 0.02, 0.046)],
                 segments=5, x=x - 0.03 * sx)
    return join(f"Arm{side}", [upper, fore, cuff, palm, fingers, thumb], f"Shoulder{side}")


def build_leg(side, sx):
    hx = 0.105 * sx
    # Trousers: a vertex at the front so the pressed crease reads as an edge.
    thigh = loft(f"ThighM{side}", [(0.47, 0.072, 0.074, 0.0), (0.72, 0.084, 0.088, 0.004),
                                   (0.95, 0.098, 0.1, 0.0)], x=hx, crease=True)
    shin = loft(f"Calf{side}", [(0.085, 0.07, 0.074, 0.006), (0.3, 0.066, 0.07, 0.004),
                                (0.51, 0.072, 0.075, 0.0)], x=hx, crease=True)
    # Dress shoe: tapered toe, separate heel and sole for the outline.
    upper = block(f"Shoe{side}", (0.09, 0.25, 0.065), (hx, 0.055, 0.058), top=(0.8, 0.8), front=(0.7, 0.75))
    sole = block(f"Sole{side}", (0.096, 0.27, 0.016), (hx, 0.058, 0.012), front=(0.75, 1.0))
    heel = block(f"Heel{side}", (0.08, 0.06, 0.03), (hx, -0.04, 0.03))
    t = join(f"Thigh{side}", [thigh], f"Hip{side}")
    s = join(f"Shin{side}", [shin, upper, sole, heel], f"Knee{side}")
    return t, s


def build():
    build_head()
    build_chest()
    build_pelvis()
    for side, sx in (("L", -1), ("R", 1)):
        build_arm(side, sx)
        build_leg(side, sx)


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "suit.glb"
    global FACE
    if "--face" in sys.argv:
        FACE = sys.argv[sys.argv.index("--face") + 1]
    clear()
    build()
    for o in bpy.data.objects:
        if o.type == "MESH":
            print(f"  {o.name:8s} {len(o.data.polygons):4d} faces")
    total = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print("total faces", total)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", out)


main()
