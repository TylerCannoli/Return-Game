"""Builds armour, hats and accessories fitted to the angular clean body; exports a GLB.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_gear.py -- assets/models/characters/gear.glb

Objects are named <Kind>_<Pivot>_<Piece> (see docs/specs/13-gear-armour.md):
  Armor_  shoot-off armour plate (dark faces, bright edges, outline shell)
  Acc_    hat / accessory / clothing hint (the body's polygon-edge look)
  Glow_   solid light belonging to the piece of the same name (visor strip)
Every object's origin sits on its pivot's joint, matching angular_clean.glb
(tools/blender/build_angular_character.py). Low poly, even facets, closed
solids, flat shaded. Blender: Z up, facing +Y (= Godot -Z).
"""
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

JOINTS = {
    "Pelvis": (0, 0, 0.98), "HipL": (-0.11, 0, 0.94), "HipR": (0.11, 0, 0.94),
    "KneeL": (-0.11, 0, 0.49), "KneeR": (0.11, 0, 0.49), "Chest": (0, 0, 1.32),
    "ShoulderL": (-0.26, 0, 1.50), "ShoulderR": (0.26, 0, 1.50), "Head": (0, 0, 1.74),
    "ElbowL": (-0.248, 0, 1.225), "ElbowR": (0.248, 0, 1.225),  # rig pivots (tools/blender/build_rig.py)
}
DEG = math.pi / 180.0


def clear():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def new_object(name, bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def ring_point(ring, a, x0=0.0):
    """Point on an elliptical ring (z, rx, ry, yo[, rake]) at angle a (0 = +X, 90 deg = front)."""
    z, rx, ry, yo = ring[:4]
    rake = ring[4] if len(ring) > 4 else 0.0
    return Vector((x0 + rx * math.cos(a), yo + ry * math.sin(a), z + rake * math.sin(a)))


def shell(name, rings, a0=0.0, a1=360.0, segs=8, t=0.018, x0=0.0, cap_top=False, arcs=None):
    """A plate of thickness t following elliptical cross-sections.

    rings: [(z, rx, ry, yo[, rake])] bottom to top (outer surface). The arc runs
    a0..a1 degrees (full 360 = closed tube). arcs: optional per-ring (a0, a1).
    cap_top closes the last ring (outer and inner) with n-gons: a dome.
    Closed solid either way.
    """
    bm = bmesh.new()
    full = arcs is None and abs((a1 - a0) - 360.0) < 1e-6
    cols = segs if full else segs + 1
    outer, inner = [], []
    for k, r in enumerate(rings):
        lo, hi = arcs[k] if arcs else (a0, a1)
        r_in = (r[0], r[1] - t, r[2] - t, r[3]) + tuple(r[4:])
        ro, ri = [], []
        for i in range(cols):
            f = (i + 0.5) / segs if full else i / segs
            a = (lo + (hi - lo) * f) * DEG
            ro.append(bm.verts.new(ring_point(r, a, x0)))
            ri.append(bm.verts.new(ring_point(r_in, a, x0)))
        outer.append(ro)
        inner.append(ri)
    n = len(rings)
    for k in range(n - 1):
        for i in range(cols if full else cols - 1):
            j = (i + 1) % cols
            bm.faces.new((outer[k][i], outer[k][j], outer[k + 1][j], outer[k + 1][i]))
            bm.faces.new((inner[k][i], inner[k + 1][i], inner[k + 1][j], inner[k][j]))
        if not full:
            for i in (0, cols - 1):
                bm.faces.new((outer[k][i], outer[k + 1][i], inner[k + 1][i], inner[k][i]))
    # Bottom rim strip.
    for i in range(cols if full else cols - 1):
        j = (i + 1) % cols
        bm.faces.new((outer[0][i], inner[0][i], inner[0][j], outer[0][j]))
    if cap_top:
        bm.faces.new(outer[-1])
        bm.faces.new(list(reversed(inner[-1])))
    else:
        for i in range(cols if full else cols - 1):
            j = (i + 1) % cols
            bm.faces.new((outer[-1][i], outer[-1][j], inner[-1][j], inner[-1][i]))
    return new_object(name, bm)


def loft(name, rings, segs=8, x0=0.0):
    """Closed faceted solid through elliptical cross-sections, capped both ends."""
    bm = bmesh.new()
    loops = []
    for r in rings:
        loops.append([bm.verts.new(ring_point(r, (i + 0.5) / segs * math.tau, x0)) for i in range(segs)])
    for k in range(len(loops) - 1):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((loops[k][i], loops[k][j], loops[k + 1][j], loops[k + 1][i]))
    bm.faces.new(list(reversed(loops[0])))
    bm.faces.new(loops[-1])
    return new_object(name, bm)


def band(name, inner_pts, outer_pts, t, closed=False):
    """Flat-ish strip (hat brim) between two point rows, thickness t downward.
    closed: the rows are loops (fedora brim) rather than open arcs (cap brim)."""
    bm = bmesh.new()
    n = len(inner_pts)
    down = Vector((0, 0, -t))
    ti = [bm.verts.new(p) for p in inner_pts]
    to = [bm.verts.new(p) for p in outer_pts]
    bi = [bm.verts.new(p + down) for p in inner_pts]
    bo = [bm.verts.new(p + down) for p in outer_pts]
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        bm.faces.new((ti[i], to[i], to[j], ti[j]))
        bm.faces.new((bi[i], bi[j], bo[j], bo[i]))
        bm.faces.new((to[i], bo[i], bo[j], to[j]))
        bm.faces.new((ti[i], ti[j], bi[j], bi[i]))
    if not closed:
        for i in (0, n - 1):
            bm.faces.new((ti[i], bi[i], bo[i], to[i]))
    return new_object(name, bm)


def slab(name, pts, t, normal=(0, 1, 0)):
    """Extrudes a polygon (3D points, roughly planar) by t against [normal]."""
    bm = bmesh.new()
    off = Vector(normal).normalized() * -t
    top = [bm.verts.new(Vector(p)) for p in pts]
    bot = [bm.verts.new(Vector(p) + off) for p in pts]
    bm.faces.new(top)
    bm.faces.new(list(reversed(bot)))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i], bot[i], bot[j], top[j]))
    return new_object(name, bm)


def sweep(name, path, width, thick, side=(1, 0, 0)):
    """Flat strap along a polyline: a width x thick rectangle swept through path points."""
    bm = bmesh.new()
    side = Vector(side).normalized()
    loops = []
    for i, p in enumerate(path):
        p = Vector(p)
        a = Vector(path[max(i - 1, 0)])
        b = Vector(path[min(i + 1, len(path) - 1)])
        tan = (b - a).normalized()
        s = (side - tan * side.dot(tan)).normalized() * (width / 2)
        nrm = tan.cross(s).normalized() * (thick / 2)
        loops.append([bm.verts.new(p + s + nrm), bm.verts.new(p - s + nrm),
                      bm.verts.new(p - s - nrm), bm.verts.new(p + s - nrm)])
    for k in range(len(loops) - 1):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((loops[k][i], loops[k][j], loops[k + 1][j], loops[k + 1][i]))
    bm.faces.new(loops[0])
    bm.faces.new(list(reversed(loops[-1])))
    return new_object(name, bm)


def block(name, size, loc, top=(1.0, 1.0), bottom=(1.0, 1.0), rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        sx, sy = top if v.co.z > 0 else bottom
        v.co.x *= size[0] * sx
        v.co.y *= size[1] * sy
        v.co.z *= size[2]
    if rot is not None:
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(rot[1] * DEG, 3, rot[0]))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(loc))
    return new_object(name, bm)


def prism(name, r, length, loc, axis="X", sides=6):
    """Short faceted cylinder (cups, buttons) along an axis."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r, radius2=r, depth=length)
    if axis == "X":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(90 * DEG, 3, "Y"))
    elif axis == "Y":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(90 * DEG, 3, "X"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(loc))
    return new_object(name, bm)


def gem(name, radii, loc):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * radii[0] + loc[0], v.co.y * radii[1] + loc[1], v.co.z * radii[2] + loc[2]))
    return new_object(name, bm)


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


def mirror(pts):
    return [(-p[0], p[1], p[2]) for p in pts]


# Torso front surface (matches build_angular_character.py's Torso rings), for
# pieces that lie on the chest (tie, lapels, straps).
TORSO = [(1.04, 0.14, 0.095, 0.0), (1.15, 0.12, 0.09, 0.0), (1.3, 0.165, 0.105, 0.01),
         (1.44, 0.225, 0.128, 0.016), (1.53, 0.215, 0.108, 0.004), (1.585, 0.11, 0.08, 0.0)]


def torso_front(x, z, off):
    for (z0, rx0, ry0, y0), (z1, rx1, ry1, y1) in zip(TORSO, TORSO[1:]):
        if z0 <= z <= z1:
            f = (z - z0) / (z1 - z0)
            rx, ry, yo = rx0 + (rx1 - rx0) * f, ry0 + (ry1 - ry0) * f, y0 + (y1 - y0) * f
            u = min(abs(x) / rx, 0.98)
            return yo + ry * math.sqrt(1 - u * u) + off
    return 0.1 + off


def on_chest(pts_xz, off):
    return [(x, torso_front(x, z, off), z) for x, z in pts_xz]


# --- Armour ---------------------------------------------------------------------

def armour():
    # Helmet: raked dome (front rim high for the visor, back low over the neck).
    join("Armor_Head_Helmet", [
        shell("Dome", [
            (1.722, 0.132, 0.147, -0.012, 0.05),
            (1.80, 0.14, 0.155, -0.012, 0.024),
            (1.875, 0.124, 0.138, -0.014, 0.0),
            (1.932, 0.07, 0.08, -0.016, 0.0),
        ], segs=8, t=0.02, cap_top=True),
        # Brow ridge over the visor.
        shell("Brow", [(1.772, 0.146, 0.162, -0.012), (1.79, 0.146, 0.162, -0.012)], 50, 130, segs=4, t=0.018),
        # Cheek guards hanging down the sides of the jaw.
        shell("CheekL", [(1.66, 0.125, 0.14, -0.012), (1.73, 0.132, 0.147, -0.012)], 145, 215, segs=2, t=0.016),
        shell("CheekR", [(1.66, 0.125, 0.14, -0.012), (1.73, 0.132, 0.147, -0.012)], -35, 35, segs=2, t=0.016),
    ], "Head")
    join("Glow_Head_Helmet", [
        shell("Visor", [(1.738, 0.124, 0.142, -0.008), (1.768, 0.128, 0.146, -0.008)], 38, 142, segs=5, t=0.012),
    ], "Head")

    plate_rings = [
        (1.19, 0.17, 0.128, 0.004),
        (1.32, 0.205, 0.146, 0.012),
        (1.44, 0.258, 0.17, 0.016),
        (1.53, 0.243, 0.147, 0.006),
        (1.578, 0.172, 0.118, 0.0),
    ]
    join("Armor_Chest_ChestPlate", [shell("Front", plate_rings, 16, 164, segs=6, t=0.022)], "Chest")
    join("Armor_Chest_BackPlate", [shell("Back", plate_rings, 196, 344, segs=6, t=0.022)], "Chest")

    pad = [(1.385, 0.088, 0.09, 0.0), (1.47, 0.103, 0.104, 0.0), (1.535, 0.094, 0.096, 0.0),
           (1.575, 0.062, 0.064, 0.0), (1.592, 0.028, 0.03, 0.0)]
    lame = [(1.33, 0.094, 0.096, 0.0), (1.39, 0.1, 0.102, 0.0)]
    for side, sx in (("L", -1), ("R", 1)):
        c = 180 if sx < 0 else 0
        x0 = 0.252 * sx
        join(f"Armor_Shoulder{side}_ShoulderPad{side}", [
            shell(f"Pad{side}", pad, c - 105, c + 105, segs=6, t=0.018, x0=x0),
            shell(f"Lame{side}", lame, c - 80, c + 80, segs=4, t=0.016, x0=x0 + 0.008 * sx),
        ], f"Shoulder{side}")

        hx = 0.105 * sx
        a0, a1 = (55, 205) if sx < 0 else (-25, 125)
        join(f"Armor_Hip{side}_ThighPlate{side}", [
            shell(f"Thigh{side}", [(0.66, 0.112, 0.112, 0.012), (0.76, 0.124, 0.124, 0.012),
                                   (0.86, 0.128, 0.124, 0.008), (0.91, 0.118, 0.112, 0.004)],
                  a0 + 15, a1 - 15, segs=4, t=0.018, x0=hx),
        ], f"Hip{side}")
        join(f"Armor_Knee{side}_KneePlate{side}", [
            shell(f"Knee{side}", [(0.37, 0.088, 0.092, 0.004), (0.445, 0.096, 0.104, 0.012),
                                  (0.505, 0.098, 0.116, 0.022), (0.565, 0.09, 0.098, 0.01)],
                  38, 142, segs=4, t=0.018, x0=hx),
        ], f"Knee{side}")


# --- Hats and accessories ---------------------------------------------------------

def hats():
    # Baseball cap: snug crown + forward brim sloping down.
    crown = [(1.795, 0.124, 0.14, -0.006, 0.012), (1.85, 0.122, 0.137, -0.008), (1.9, 0.096, 0.108, -0.01),
             (1.93, 0.048, 0.054, -0.012)]
    inner = [ring_point((1.807, 0.124, 0.14, -0.006), a * DEG) for a in range(20, 161, 28)]
    outer = [ring_point((1.79, 0.134, 0.265, -0.006), a * DEG) for a in range(20, 161, 28)]
    join("Acc_Head_Cap", [
        shell("Crown", crown, segs=8, t=0.014, cap_top=True),
        band("Brim", inner, [p + Vector((0, 0, -0.04 * max(0.0, p.y - 0.14) / 0.125)) for p in outer], 0.012),
        prism("Button", 0.014, 0.012, (0, -0.012, 1.934), axis="Z", sides=5),
    ], "Head")

    join("Acc_Head_Beanie", [
        shell("Knit", [(1.80, 0.127, 0.143, -0.008, 0.012), (1.865, 0.128, 0.143, -0.01), (1.935, 0.098, 0.11, -0.014),
                       (1.978, 0.048, 0.054, -0.018)], segs=8, t=0.016, cap_top=True),
        shell("Cuff", [(1.762, 0.136, 0.152, -0.008, 0.014), (1.812, 0.137, 0.153, -0.008, 0.014)], segs=8, t=0.022),
        gem("Pom", (0.032, 0.032, 0.03), (0, -0.018, 1.995)),
    ], "Head")

    f_crown = [(1.83, 0.118, 0.132, -0.006), (1.9, 0.114, 0.127, -0.006), (1.948, 0.092, 0.1, -0.006, -0.008)]
    f_in = [ring_point((1.836, 0.118, 0.132, -0.006), (i + 0.5) / 10 * math.tau) for i in range(10)]
    f_out = []
    for i in range(10):
        a = (i + 0.5) / 10 * math.tau
        p = ring_point((1.83, 0.212, 0.228, -0.006), a)
        p.z += 0.022 * math.cos(a) ** 2 - 0.012 * max(0.0, math.sin(a))  # sides up, front dips
        f_out.append(p)
    join("Acc_Head_Fedora", [
        shell("Crown", f_crown, segs=8, t=0.014, cap_top=True),
        band("Brim", f_in, f_out, 0.01, closed=True),
    ], "Head")
    join("Glow_Head_Fedora", [
        shell("Band", [(1.838, 0.121, 0.135, -0.006), (1.856, 0.12, 0.134, -0.006)], segs=8, t=0.006),
    ], "Head")

    # Hood: open at the face, closing over the top, draping onto the shoulders.
    hood = [(1.58, 0.19, 0.17, -0.05), (1.665, 0.152, 0.152, -0.03), (1.765, 0.148, 0.162, -0.022),
            (1.86, 0.135, 0.15, -0.03), (1.93, 0.092, 0.11, -0.045), (1.962, 0.035, 0.05, -0.075)]
    arcs = [(128, 412), (118, 422), (110, 430), (102, 438), (96, 444), (92, 448)]
    join("Acc_Head_Hood", [shell("Hood", hood, segs=8, t=0.02, cap_top=True, arcs=arcs)], "Head")

    # Headphones: band over the top, faceted cups, glowing cup faces.
    arc = [(0.142 * math.cos(a * DEG), -0.01, 1.78 + 0.16 * math.sin(a * DEG)) for a in range(8, 173, 22)]
    join("Acc_Head_Headphones", [
        sweep("Band", arc, 0.032, 0.012, side=(0, 1, 0)),
        prism("CupL", 0.047, 0.036, (-0.124, -0.008, 1.765), sides=6),
        prism("CupR", 0.047, 0.036, (0.124, -0.008, 1.765), sides=6),
    ], "Head")
    join("Glow_Head_Headphones", [
        prism("LedL", 0.026, 0.006, (-0.144, -0.008, 1.765), sides=6),
        prism("LedR", 0.026, 0.006, (0.144, -0.008, 1.765), sides=6),
    ], "Head")

    # Sunglasses: two angled lenses, bridge, arms back to the ears.
    lens = [(0.012, 0.128, 1.795), (0.07, 0.118, 1.798), (0.082, 0.112, 1.778), (0.062, 0.118, 1.756),
            (0.02, 0.126, 1.758)]
    join("Acc_Head_Shades", [
        slab("LensR", lens, 0.008, normal=(0.12, 1, 0)),
        slab("LensL", mirror(lens), 0.008, normal=(-0.12, 1, 0)),
        block("Bridge", (0.026, 0.008, 0.008), (0, 0.126, 1.789)),
        sweep("ArmR", [(0.08, 0.11, 1.79), (0.104, 0.06, 1.786), (0.108, -0.02, 1.776)], 0.008, 0.006, side=(0, 0, 1)),
        sweep("ArmL", mirror([(0.08, 0.11, 1.79), (0.104, 0.06, 1.786), (0.108, -0.02, 1.776)]), 0.008, 0.006, side=(0, 0, 1)),
    ], "Head")
    # Cyber visor: a single wraparound strip of light.
    join("Glow_Head_Visor", [
        shell("Visor", [(1.758, 0.118, 0.136, -0.004), (1.79, 0.12, 0.138, -0.004)], 28, 152, segs=6, t=0.01),
    ], "Head")

    # Hair bow (the daughter): two triangular loops and a knot at the top-left of
    # the head, facing forward-left so it reads from the front.
    knot = Vector((-0.07, 0.015, 1.905))
    face = Vector((-0.3, 0.8, 0.5)).normalized()
    u = Vector((0, 0, 1)).cross(face).normalized()
    v = face.cross(u)
    loop_r = [(0.0, 0.0), (0.085, 0.05), (0.09, -0.036)]
    loop_l = [(0.0, 0.0), (-0.09, -0.036), (-0.085, 0.05)]
    def bow_pts(pts):
        return [knot + u * a + v * b for a, b in pts]
    join("Acc_Head_Bow", [
        slab("LoopR", bow_pts(loop_r), 0.022, normal=face),
        slab("LoopL", bow_pts(loop_l), 0.022, normal=face),
        gem("Knot", (0.02, 0.02, 0.02), knot + face * -0.006),
    ], "Head")


def accessories():
    # Backpack: tapered pack, flap, side pocket, straps over the shoulders.
    strap = [(0.0, -0.142, 1.47), (0.0, -0.105, 1.575), (0.0, -0.02, 1.612), (0.0, 0.075, 1.578),
             (0.0, 0.0, 1.47), (0.0, 0.0, 1.35)]
    def strap_path(x):
        pts = []
        for p in strap:
            y = p[1] if p[2] > 1.5 else torso_front(x, p[2], 0.01)
            pts.append((x, y, p[2]))
        return pts
    join("Acc_Chest_Backpack", [
        block("Pack", (0.25, 0.12, 0.33), (0, -0.2, 1.31), top=(0.88, 0.85)),
        block("Flap", (0.235, 0.135, 0.07), (0, -0.2, 1.465), bottom=(1.0, 1.0), top=(0.9, 0.85)),
        block("Pocket", (0.17, 0.04, 0.12), (0, -0.275, 1.23), top=(0.9, 0.8)),
        sweep("StrapL", strap_path(-0.085), 0.035, 0.01),
        sweep("StrapR", strap_path(0.085), 0.035, 0.01),
    ], "Chest")

    # Messenger bag: on the back of the right hip, strap across the chest.
    join("Acc_Pelvis_Bag", [
        block("Bag", (0.2, 0.075, 0.16), (0.11, -0.16, 0.95), top=(1.0, 0.85)),
        block("BagFlap", (0.205, 0.08, 0.06), (0.11, -0.163, 1.01), bottom=(1.0, 1.0), top=(1.0, 0.85)),
    ], "Pelvis")
    diag = [(-0.115, -0.03, 1.588), (-0.1, 0.07, 1.565)]
    for x, z in ((-0.07, 1.5), (-0.01, 1.42), (0.06, 1.32), (0.12, 1.2)):
        diag.append((x, torso_front(x, z, 0.012), z))
    diag += [(0.155, 0.05, 1.08), (0.15, -0.1, 1.05)]
    join("Acc_Chest_Bag", [sweep("Strap", diag, 0.034, 0.01, side=(0.6, 0, 0.8))], "Chest")

    # Scarf: wrap around the neck base and a tail hanging down the front.
    tail = [(-0.05, 0.115, 1.575)]
    for x, z in ((-0.062, 1.49), (-0.07, 1.4), (-0.074, 1.31)):
        tail.append((x, torso_front(x, z, 0.022), z))
    join("Acc_Chest_Scarf", [
        shell("Wrap", [(1.565, 0.16, 0.118, 0.004), (1.61, 0.105, 0.094, 0.006), (1.648, 0.078, 0.074, 0.008)],
              segs=8, t=0.024),
        sweep("Tail", tail, 0.06, 0.016),
    ], "Chest")

    # Jacket collar: popped collar round the back of the neck + two lapels.
    lapel = [(-0.025, 1.385), (-0.04, 1.47), (-0.105, 1.535), (-0.085, 1.57), (-0.05, 1.58)]
    join("Acc_Chest_Collar", [
        shell("Back", [(1.55, 0.135, 0.105, 0.0), (1.645, 0.118, 0.096, -0.01)], 150, 390, segs=6, t=0.014),
        slab("LapelL", on_chest(lapel, 0.012), 0.012, normal=(0, 1, 0.2)),
        slab("LapelR", mirror(on_chest(lapel, 0.012)), 0.012, normal=(0, 1, 0.2)),
    ], "Chest")

    # Tie: knot + blade down the front of the chest.
    blade = [(-0.012, 1.545), (-0.03, 1.33), (0.0, 1.27), (0.03, 1.33), (0.012, 1.545)]
    join("Acc_Chest_Tie", [
        slab("Knot", on_chest([(-0.02, 1.585), (-0.013, 1.548), (0.013, 1.548), (0.02, 1.585)], 0.016), 0.014),
        slab("Blade", on_chest(blade, 0.014), 0.01),
    ], "Chest")

    # Skirt panel: a short flared faceted skirt.
    join("Acc_Pelvis_Skirt", [
        shell("Skirt", [(0.76, 0.24, 0.195, 0.0), (0.9, 0.205, 0.16, 0.0), (1.04, 0.172, 0.125, 0.0)],
              segs=8, t=0.015),
    ], "Pelvis")


def duster():
    """Rhett's long duster (DECISIONS #32): a coat open at the front over the chest and hips, skirt
    panels on each thigh down to mid-shin (they swing with the legs: rigid, on the HipL/R pivots),
    sleeves on the upper arms and forearms, and a tall collar standing up to the ears."""
    gap = (118, 422)  # open front: the arc skips 62..118 deg (90 = straight ahead)
    upper = [(1.17, 0.152, 0.113, 0.0), (1.3, 0.19, 0.128, 0.01), (1.44, 0.25, 0.152, 0.016),
             (1.53, 0.24, 0.132, 0.004), (1.575, 0.15, 0.108, 0.0)]
    join("Acc_Chest_Duster", [shell("Coat", upper, *gap, segs=10, t=0.016)], "Chest")
    lower = [(0.86, 0.205, 0.16, 0.0), (0.98, 0.18, 0.135, 0.0), (1.08, 0.165, 0.12, 0.0), (1.18, 0.153, 0.114, 0.0)]
    join("Acc_Pelvis_Duster", [shell("Coat", lower, *gap, segs=10, t=0.016)], "Pelvis")
    for side, x, arc in (("L", -0.11, (100, 300)), ("R", 0.11, (240, 440))):
        # Skirt panel: front-outer, outer and back of the thigh, flaring toward the hem.
        rings = [(0.3, 0.175, 0.17, -0.01), (0.55, 0.16, 0.155, -0.005), (0.78, 0.15, 0.145, 0.0),
                 (0.96, 0.16, 0.15, 0.0)]
        join(f"Acc_Hip{side}_Duster", [shell("Skirt", rings, *arc, segs=8, t=0.014, x0=x * 1.1)], f"Hip{side}")
        sx = -0.26 if side == "L" else 0.26
        ex = -0.248 if side == "L" else 0.248
        join(f"Acc_Shoulder{side}_Duster", [
            shell("Sleeve", [(1.21, 0.07, 0.07, 0.0), (1.38, 0.075, 0.075, 0.0), (1.53, 0.088, 0.085, 0.0)],
                  segs=7, t=0.012, x0=sx),
        ], f"Shoulder{side}")
        join(f"Acc_Elbow{side}_Duster", [
            shell("Sleeve", [(0.99, 0.068, 0.068, 0.0), (1.12, 0.064, 0.064, 0.0), (1.24, 0.07, 0.07, 0.0)],
                  segs=7, t=0.012, x0=ex),
            shell("Cuff", [(0.985, 0.076, 0.076, 0.0), (1.03, 0.075, 0.075, 0.0)], segs=7, t=0.012, x0=ex),
        ], f"Elbow{side}")
    # Tall collar: stands up round the back and sides of the head, flared lapels below it.
    join("Acc_Chest_TallCollar", [
        shell("Stand", [(1.53, 0.165, 0.128, -0.01), (1.62, 0.16, 0.128, -0.025), (1.695, 0.182, 0.15, -0.04)],
              140, 400, segs=8, t=0.016),
        slab("LapelL", on_chest([(-0.07, 1.42), (-0.09, 1.5), (-0.16, 1.56), (-0.12, 1.6), (-0.06, 1.58)], 0.03),
             0.014, normal=(0, 1, 0.2)),
        slab("LapelR", mirror(on_chest([(-0.07, 1.42), (-0.09, 1.5), (-0.16, 1.56), (-0.12, 1.6), (-0.06, 1.58)], 0.03)),
             0.014, normal=(0, 1, 0.2)),
    ], "Chest")


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "gear.glb"
    clear()
    armour()
    hats()
    accessories()
    duster()
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if o.type == "MESH":
            print(f"{o.name:32s} {len(o.data.polygons):4d} faces")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", out)


main()
