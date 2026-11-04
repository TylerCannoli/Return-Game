"""Builds the Blueprint-style prop library: one GLB per prop + manifest.json.

Run (headless), all props or a subset:
  blender -b --factory-startup --python tools/blender/build_props.py -- assets/models/props [name ...]

Conventions (docs/specs/16-props.md): metres, up +Z, forward +Y (= -Z in Godot),
origin at the base centre (hanging props: at the attachment point). Each GLB holds
  Body   dark faces + glowing feature edges (30 deg) in Godot
  Glow   solid emissive pieces (lantern bodies, screens, LEDs, bulbs)
  Col_N  convex collision pieces (never drawn)
  NoCollision (empty) marks props that should never collide.
Curved shapes use few segments so the 30 deg edge filter finds their facets.
"""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Euler, Matrix, Vector

BODY: list = []
GLOW: list = []
COL: list = []
FLAGS: dict = {}
R = random.Random(7)


# --- Primitives ------------------------------------------------------------------
def _rad(r):
    return [math.radians(a) for a in r]


def _active():
    return bpy.context.view_layer.objects.active


def _fin(o, kind):
    if kind == "b":
        BODY.append(o)
    elif kind == "g":
        GLOW.append(o)
    elif kind == "c":
        COL.append(o)
    return o


def box(size, loc, rot=(0, 0, 0), kind="b"):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=_rad(rot))
    o = _active()
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _fin(o, kind)


def zbox(size, base, rot=(0, 0, 0), kind="b"):
    """Box whose base (bottom centre) sits at `base` (unrotated)."""
    return box(size, (base[0], base[1], base[2] + size[2] / 2), rot, kind)


def cyl(r, depth, loc, rot=(0, 0, 0), verts=8, r2=None, kind="b"):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r if r2 is None else r2, depth=depth,
                                    location=loc, rotation=_rad(rot))
    return _fin(_active(), kind)


def zcyl(r, depth, base, verts=8, r2=None, kind="b", spin=0.0):
    """Upright cylinder/frustum standing on `base`."""
    return cyl(r, depth, (base[0], base[1], base[2] + depth / 2), (0, 0, spin), verts, r2, kind)


def ico(r, loc, jitter=0.0, scale=(1, 1, 1), kind="b", spin=None):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=loc)
    o = _active()
    o.scale = scale
    o.rotation_euler = _rad(spin if spin is not None else (R.uniform(0, 360), R.uniform(0, 360), R.uniform(0, 360)))
    for v in o.data.vertices:
        v.co += Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))) * jitter * r
    return _fin(o, kind)


def rod(a, b, r, verts=6, kind="b"):
    """Cylinder from point a to point b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d.length, location=(a + b) / 2)
    o = _active()
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    return _fin(o, kind)


def bar(a, b, w, h=None, kind="b", up=(0, 0, 1)):
    """Square-section beam from a to b (w across, h in the `up`-ish direction)."""
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(a + b) / 2)
    o = _active()
    o.scale = (w, h if h is not None else w, d.length)
    z = d.normalized()
    upv = Vector(up)
    if abs(z.dot(upv)) > 0.99:
        upv = Vector((0, 1, 0))
    x = upv.cross(z).normalized()
    y = z.cross(x)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Matrix((x, y, z)).transposed().to_quaternion()
    return _fin(o, kind)


def poly(verts, faces, kind="b", name="Poly"):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return _fin(o, kind)


def prism(profile, depth, loc=(0, 0, 0), axis="Y", rot=(0, 0, 0), kind="b"):
    """Extrudes a closed 2D profile. axis Y: profile is (x, z); X: (y, z); Z: (x, y)."""
    n = len(profile)
    vs = []
    for s in (-0.5, 0.5):
        for u, w in profile:
            if axis == "Y":
                vs.append((u, s * depth, w))
            elif axis == "X":
                vs.append((s * depth, u, w))
            else:
                vs.append((u, w, s * depth))
    faces = [list(range(n))[::-1], list(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    o = poly(vs, faces, kind)
    o.location = loc
    o.rotation_euler = _rad(rot)
    return o


def sheet(points, thick, kind="b"):
    """A flat (or folded) polygon given as 3D points, thickened into a slab."""
    if len(points) == 4 and isinstance(points[0], (tuple, list)):
        faces = [(0, 1, 2), (0, 2, 3)]
    else:
        faces = [list(range(len(points)))]
    o = poly(points, faces, kind)
    m = o.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = thick
    m.offset = 0.0
    apply_mods(o)
    return o


def lathe(profile, sides, loc=(0, 0, 0), twist=0.0, jitter=0.0, kind="b", spin=0.0):
    """Surface of revolution from [(radius, z), ...] bottom to top; r == 0 makes an apex.
    twist (0..1) rotates alternate rings by half a step (antiprism facets)."""
    verts, rings = [], []
    for i, (r, z) in enumerate(profile):
        if r <= 1e-6:
            rings.append([len(verts)])
            verts.append(Vector((0, 0, z)))
            continue
        ring = []
        off = math.radians(spin) + (math.pi / sides) * twist * (i % 2)
        for k in range(sides):
            a = off + 2 * math.pi * k / sides
            rr = r * (1 + R.uniform(-jitter, jitter))
            ring.append(len(verts))
            verts.append(Vector((rr * math.cos(a), rr * math.sin(a), z + R.uniform(-jitter, jitter) * r * 0.5)))
        rings.append(ring)
    faces = []
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            faces += [(a[0], b[k], b[(k + 1) % sides]) for k in range(sides)]
        elif len(b) == 1:
            faces += [(a[k], a[(k + 1) % sides], b[0]) for k in range(sides)]
        else:
            for k in range(sides):
                faces += [(a[k], a[(k + 1) % sides], b[(k + 1) % sides]), (a[k], b[(k + 1) % sides], b[k])]
    if len(rings[0]) > 1:
        faces.append(rings[0][::-1])
    if len(rings[-1]) > 1:
        faces.append(rings[-1])
    o = poly([tuple(v) for v in verts], faces, kind)
    o.location = loc
    return o


def apply_mods(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def cut(o, cutter):
    if cutter in BODY:
        BODY.remove(cutter)
    m = o.modifiers.new("Cut", "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.object = cutter
    m.solver = "EXACT"
    apply_mods(o)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return o


def cutter(size, loc, rot=(0, 0, 0)):
    return box(size, loc, rot, kind=None)


def no_collision():
    FLAGS["nocol"] = True


# --- Export ---------------------------------------------------------------------
def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    BODY.clear()
    GLOW.clear()
    COL.clear()
    FLAGS.clear()


def _apply_all(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def _join(name, objs):
    _apply_all(objs)
    bpy.ops.object.join()
    o = _active()
    o.name = name
    o.data.name = name
    for p in o.data.polygons:
        p.use_smooth = False
    return o


def export(name, category, out_dir):
    every = BODY + GLOW + COL
    _apply_all(every)
    body = _join("Body", BODY)
    pts = [v.co.copy() for v in body.data.vertices]
    has_glow = bool(GLOW)
    if GLOW:
        g = _join("Glow", GLOW)
        pts += [v.co.copy() for v in g.data.vertices]
    for i, c in enumerate(COL):
        c.name = f"Col_{i}"
        c.data.name = f"Col_{i}"
    if FLAGS.get("nocol"):
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
        _active().name = "NoCollision"
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    path = os.path.join(out_dir, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE", export_animations=False)
    tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
    return {"name": name, "category": category, "size": [round(hi.x - lo.x, 3), round(hi.y - lo.y, 3), round(hi.z - lo.z, 3)],
            "min_z": round(lo.z, 3), "glow": has_glow, "collision": "none" if FLAGS.get("nocol") else (len(COL) or "aabb"),
            "tris": tris}


# =================================================================================
# Market
# =================================================================================
def hex_lantern(top, scale=1.0, cord=0.25):
    """Elongated hex lantern hanging from `top` (x, y, z)."""
    x, y, z = top
    s = scale
    rod((x, y, z), (x, y, z - cord * s), 0.006 * s, 4)
    zc = z - cord * s
    zcyl(0.05 * s, 0.03 * s, (x, y, zc - 0.03 * s), verts=6)
    lathe([(0.16 * s, zc - 0.48 * s), (0.17 * s, zc - 0.2 * s), (0.07 * s, zc - 0.03 * s), (0.0, zc - 0.03 * s)], 6,
          loc=(x, y, 0), kind="g")
    lathe([(0.0, zc - 0.62 * s), (0.07 * s, zc - 0.62 * s), (0.16 * s, zc - 0.48 * s)], 6, loc=(x, y, 0), kind="g")
    for k in range(6):
        a = 2 * math.pi * k / 6
        p0 = (x + 0.175 * s * math.cos(a), y + 0.175 * s * math.sin(a), zc - 0.48 * s)
        p1 = (x + 0.185 * s * math.cos(a), y + 0.185 * s * math.sin(a), zc - 0.2 * s)
        rod(p0, p1, 0.006 * s, 4)
    zcyl(0.07 * s, 0.03 * s, (x, y, zc - 0.65 * s), verts=6)
    rod((x, y, zc - 0.65 * s), (x, y, zc - 0.8 * s), 0.01 * s, 4)


def build_lantern():
    hex_lantern((0, 0, 0))
    no_collision()


def build_market_stall():
    W, D = 2.8, 1.2
    body = zbox((W, D, 0.92), (0, 0.05, 0.08))
    for sx in (-0.7, 0.7):
        cut(body, cutter((1.2, 0.06, 0.6), (sx, 0.05 + D / 2, 0.55)))
    zbox((W - 0.1, D - 0.1, 0.08), (0, 0.05, 0))  # plinth
    zbox((W + 0.15, D + 0.15, 0.06), (0, 0.05, 1.0))  # counter top
    zbox((W - 0.2, 0.32, 0.32), (0, -0.4, 1.06))  # display step at the back
    # Posts and beams.
    for x in (-1.45, 1.45):
        for y in (-0.72, 0.82):
            zbox((0.08, 0.08, 2.42), (x, y, 0))
    for y in (-0.72, 0.82):
        zbox((3.0, 0.07, 0.1), (0, y, 2.3))
    for x in (-1.45, 1.45):
        zbox((0.07, 1.6, 0.1), (x, 0.05, 2.3))
    # Hip roof: ridge along X.
    e, ridge = (1.75, 1.15), (0.85, 3.05)
    yc = 0.05
    v = [(-e[0], yc - e[1], 2.4), (e[0], yc - e[1], 2.4), (e[0], yc + e[1], 2.4), (-e[0], yc + e[1], 2.4),
         (-ridge[0], yc, ridge[1]), (ridge[0], yc, ridge[1])]
    poly(v, [(0, 1, 2, 3)[::-1], (0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)])
    # Valance along the front eave and ridge cap.
    zbox((2 * e[0] + 0.04, 0.03, 0.16), (0, yc + e[1] + 0.01, 2.26))
    bar((-ridge[0] - 0.05, yc, ridge[1] + 0.02), (ridge[0] + 0.05, yc, ridge[1] + 0.02), 0.05)
    # Hanging lanterns at the front corners.
    for x in (-1.3, 1.3):
        hex_lantern((x, yc + 1.0, 2.4), 0.7, 0.2)
    zbox((W, D + 0.1, 1.06), (0, 0.05, 0), kind="c")


def fruit_layer(x0, y0, z, nx, ny, step, r, scale=(1, 1, 1)):
    for i in range(nx):
        for j in range(ny):
            ico(r, (x0 + i * step + R.uniform(-0.01, 0.01), y0 + j * step + R.uniform(-0.01, 0.01), z),
                jitter=0.12, scale=scale)


def crate(size, base, slats=2):
    w, d, h = size
    c = zbox(size, base)
    cut(c, cutter((w - 0.05, d - 0.05, h), (base[0], base[1], base[2] + h / 2 + 0.04)))
    for k in range(1, slats + 1):
        zz = base[2] + h * k / (slats + 1)
        for sy in (-1, 1):
            cut(c, cutter((w + 0.1, 0.02, 0.012), (base[0], base[1] + sy * d / 2, zz)))
        for sx in (-1, 1):
            cut(c, cutter((0.02, d + 0.1, 0.012), (base[0] + sx * w / 2, base[1], zz)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            zbox((0.04, 0.04, h + 0.01), (base[0] + sx * (w / 2 - 0.01), base[1] + sy * (d / 2 - 0.01), base[2]))
    return c


def build_produce_crate():
    crate((0.6, 0.4, 0.26), (0, 0, 0))
    fruit_layer(-0.21, -0.12, 0.22, 4, 3, 0.14, 0.072)
    fruit_layer(-0.14, -0.05, 0.31, 3, 2, 0.14, 0.07)
    zbox((0.6, 0.4, 0.3), (0, 0, 0), kind="c")


def build_produce_melons():
    crate((0.7, 0.5, 0.3), (0, 0, 0), slats=1)
    for i, (x, y) in enumerate([(-0.17, -0.1), (0.17, -0.1), (-0.17, 0.12), (0.17, 0.12), (0, 0.01)]):
        ico(0.13, (x, y, 0.3 + (0.12 if i == 4 else 0)), jitter=0.08, scale=(1.35, 1, 1), spin=(0, 0, R.uniform(-20, 20)))
    zbox((0.7, 0.5, 0.35), (0, 0, 0), kind="c")


def build_produce_pile():
    # Low stand with a pyramid of oranges and a little price sign.
    zbox((0.9, 0.65, 0.05), (0, 0, 0.55))
    for sx in (-0.4, 0.4):
        for sy in (-0.27, 0.27):
            zbox((0.05, 0.05, 0.55), (sx, sy, 0))
    zbox((0.85, 0.6, 0.03), (0, 0, 0.15))
    lip = zbox((0.9, 0.65, 0.09), (0, 0, 0.6))
    cut(lip, cutter((0.84, 0.59, 0.2), (0, 0, 0.7)))
    step = 0.15
    for layer, (nx, ny) in enumerate([(5, 3), (4, 2), (3, 1)]):
        fruit_layer(-(nx - 1) * step / 2, -(ny - 1) * step / 2, 0.68 + layer * 0.11, nx, ny, step, 0.075)
    rod((0.36, 0.25, 0.65), (0.36, 0.25, 0.95), 0.006, 4)
    zbox((0.18, 0.015, 0.11), (0.36, 0.25, 0.92), kind="g")
    zbox((0.9, 0.65, 0.7), (0, 0, 0), kind="c")


def build_string_lights():
    span, sag, n = 4.0, 0.3, 10
    pts = []
    for k in range(21):
        t = k / 20
        x = -span / 2 + span * t
        pts.append((x, 0, -sag * 4 * t * (1 - t)))
    for a, b in zip(pts, pts[1:]):
        rod(a, b, 0.006, 4)
    for k in range(n):
        t = (k + 0.5) / n
        x = -span / 2 + span * t
        z = -sag * 4 * t * (1 - t)
        rod((x, 0, z), (x, 0, z - 0.07), 0.005, 4)
        zcyl(0.02, 0.025, (x, 0, z - 0.085), verts=6)
        ico(0.045, (x, 0, z - 0.12), jitter=0.0, kind="g")
    no_collision()


def build_torii_gate():
    for x in (-2.6, 2.6):
        zcyl(0.38, 0.35, (x, 0, 0), verts=8)
        zcyl(0.27, 4.9, (x, 0, 0.35), verts=8, r2=0.23)
        zbox((0.6, 0.6, 5.2), (x, 0, 0), kind="c")
    # Nuki (tie beam) passing through the pillars.
    zbox((6.4, 0.28, 0.36), (0, 0, 4.0))
    # Shimaki + kasagi with upturned ends.
    zbox((6.6, 0.5, 0.26), (0, 0, 4.95))
    zbox((4.6, 0.62, 0.32), (0, 0, 5.21))
    for s in (-1, 1):
        box((1.85, 0.62, 0.32), (s * 3.15, 0, 5.43), rot=(0, -s * 9, 0))
        box((0.6, 0.66, 0.1), (s * 4.05, 0, 5.72), rot=(0, -s * 16, 0))
    # Gakuzuka (central strut) with a glowing plaque.
    zbox((0.3, 0.25, 0.6), (0, 0, 4.36))
    zbox((0.9, 0.12, 1.0), (0, 0.15, 4.15))
    zbox((0.7, 0.02, 0.8), (0, 0.215, 4.25), kind="g")


def build_noodle_cart():
    zbox((1.6, 0.8, 0.85), (0, 0, 0.35))
    body = BODY[-1]
    for sx in (-0.4, 0.4):
        cut(body, cutter((0.65, 0.06, 0.5), (sx, 0.4, 0.8)))
    zbox((1.75, 0.95, 0.05), (0, 0, 1.2))
    for sy in (-0.47, 0.47):
        cyl(0.32, 0.06, (0.35, sy, 0.32), rot=(90, 0, 0), verts=10)
        cyl(0.07, 0.1, (0.35, sy, 0.32), rot=(90, 0, 0), verts=6)
    for sy in (-0.3, 0.3):
        zbox((0.06, 0.06, 0.35), (-0.7, sy, 0))
        rod((0.8, sy, 0.95), (1.35, sy, 0.85), 0.022, 6)
    rod((1.35, -0.3, 0.85), (1.35, 0.3, 0.85), 0.022, 6)
    # Pot and lid, bowls.
    zcyl(0.19, 0.24, (-0.45, -0.05, 1.25), verts=8)
    zcyl(0.2, 0.06, (-0.45, -0.05, 1.49), verts=8, r2=0.12)
    zcyl(0.025, 0.04, (-0.45, -0.05, 1.55), verts=6)
    for k in range(3):
        zcyl(0.06, 0.05, (0.2 + k * 0.15, 0.2, 1.25), verts=8, r2=0.08)
    # Roof on four posts.
    for x in (-0.8, 0.8):
        for y in (-0.42, 0.42):
            zbox((0.04, 0.04, 0.95), (x, y, 1.25))
    for s in (-1, 1):
        sheet([(-1.0, 0, 2.38), (1.0, 0, 2.38), (1.0, s * 0.62, 2.12), (-1.0, s * 0.62, 2.12)], 0.035)
    # Noren curtain strips along the front eave.
    for k in range(4):
        x = -0.66 + k * 0.44
        zbox((0.4, 0.012, 0.3), (x, 0.6, 1.8))
    hex_lantern((0.95, 0.62, 2.15), 0.55, 0.12)
    zbox((1.75, 0.95, 1.25), (0, 0, 0), kind="c")


# =================================================================================
# Office
# =================================================================================
def monitor(x, y, z, facing=1, w=0.6, h=0.36):
    zbox((0.22, 0.16, 0.015), (x, y, z))
    zbox((0.04, 0.03, 0.32), (x, y - facing * 0.03, z))
    zbox((w, 0.03, h), (x, y, z + 0.12))
    zbox((w - 0.05, 0.006, h - 0.05), (x, y + facing * 0.017, z + 0.145), kind="g")


def build_office_desk():
    zbox((1.6, 0.8, 0.04), (0, 0, 0.72))
    for x in (-0.77, 0.77):
        zbox((0.04, 0.72, 0.72), (x, 0, 0))
    zbox((1.5, 0.02, 0.38), (0, -0.36, 0.32))
    ped = zbox((0.42, 0.62, 0.64), (0.5, 0.02, 0.06))
    for z in (0.28, 0.48):
        cut(ped, cutter((0.5, 0.05, 0.012), (0.5, 0.33, z)))
    for z in (0.18, 0.38, 0.58):
        zbox((0.16, 0.02, 0.02), (0.5, 0.34, z))
    monitor(-0.15, -0.2, 0.76)
    zbox((0.44, 0.15, 0.02), (-0.15, 0.17, 0.76))
    for r in range(4):
        zbox((0.4, 0.022, 0.008), (-0.15, 0.115 + r * 0.035, 0.78))
    zbox((0.06, 0.1, 0.025), (0.2, 0.18, 0.76))
    zbox((1.6, 0.8, 0.76), (0, 0, 0), kind="c")


def build_office_chair():
    for k in range(5):
        a = math.radians(90 + k * 72)
        p = (0.3 * math.cos(a), 0.3 * math.sin(a))
        bar((0, 0, 0.1), (p[0], p[1], 0.07), 0.045, 0.04)
        zcyl(0.03, 0.05, (p[0], p[1], 0.0), verts=6)
    zcyl(0.05, 0.04, (0, 0, 0.08), verts=6)
    zcyl(0.03, 0.34, (0, 0, 0.12), verts=6)
    zbox((0.5, 0.48, 0.08), (0, 0.02, 0.45))
    zbox((0.46, 0.44, 0.03), (0, 0.02, 0.53))
    bar((0, -0.2, 0.47), (0, -0.27, 0.65), 0.06, 0.03)
    box((0.46, 0.06, 0.55), (0, -0.28, 0.93), rot=(-8, 0, 0))
    for sx in (-0.27, 0.27):
        bar((sx, -0.08, 0.5), (sx, -0.08, 0.7), 0.03)
        zbox((0.06, 0.26, 0.03), (sx, -0.02, 0.7))
    zbox((0.62, 0.62, 1.2), (0, 0, 0), kind="c")


def build_cubicle_partition():
    W, H = 1.6, 1.3
    for x in (-W / 2, W / 2):
        zbox((0.06, 0.07, H), (x, 0, 0))
        zbox((0.06, 0.45, 0.03), (x, 0, 0))
    zbox((W, 0.07, 0.04), (0, 0, H - 0.04))
    zbox((W, 0.065, 0.08), (0, 0, 0))
    p = zbox((W - 0.06, 0.04, H - 0.12), (0, 0, 0.08))
    for y in (-0.02, 0.02):
        cut(p, cutter((W, 0.012, 0.01), (0, y, 0.75)))
    zbox((W + 0.06, 0.07, H), (0, 0, 0), kind="c")


def build_filing_cabinet():
    zbox((0.47, 0.62, 1.32), (0, 0, 0))
    for k in range(4):
        z = 0.06 + k * 0.315
        zbox((0.43, 0.02, 0.29), (0, 0.315, z))
        zbox((0.14, 0.03, 0.025), (0, 0.33, z + 0.2))
        zbox((0.08, 0.025, 0.04), (0, 0.33, z + 0.24))
    zbox((0.47, 0.64, 1.32), (0, 0, 0), kind="c")


def build_water_cooler():
    zbox((0.32, 0.32, 0.95), (0, 0, 0))
    cab = BODY[-1]
    cut(cab, cutter((0.22, 0.08, 0.26), (0, 0.16, 0.78)))
    for x in (-0.05, 0.05):
        zbox((0.03, 0.05, 0.05), (x, 0.13, 0.83))
    zbox((0.2, 0.08, 0.02), (0, 0.13, 0.66))
    zbox((0.02, 0.006, 0.02), (0.1, 0.161, 0.6), kind="g")
    zcyl(0.08, 0.05, (0, 0, 0.95), verts=8)
    zcyl(0.04, 0.06, (0, 0, 0.98), verts=8)
    zcyl(0.08, 0.06, (0, 0, 1.03), verts=8, r2=0.145)
    zcyl(0.145, 0.32, (0, 0, 1.09), verts=8)
    zcyl(0.145, 0.06, (0, 0, 1.41), verts=8, r2=0.1)
    for z in (1.17, 1.3):
        zcyl(0.152, 0.025, (0, 0, z), verts=8)
    zbox((0.34, 0.34, 1.47), (0, 0, 0), kind="c")


def build_printer():
    zbox((0.6, 0.55, 0.55), (0, 0, 0.04))
    for x in (-0.25, 0.25):
        for y in (-0.22, 0.22):
            zcyl(0.025, 0.04, (x, y, 0), verts=6)
    for z in (0.08, 0.32):
        zbox((0.54, 0.02, 0.2), (0, 0.28, z))
        zbox((0.18, 0.03, 0.025), (0, 0.295, z + 0.15))
    top = zbox((0.6, 0.5, 0.3), (0, -0.02, 0.59))
    cut(top, cutter((0.44, 0.3, 0.1), (-0.05, 0.12, 0.79)))
    zbox((0.58, 0.46, 0.05), (0, -0.03, 0.89))
    box((0.18, 0.12, 0.05), (0.2, 0.25, 0.92), rot=(25, 0, 0))
    box((0.12, 0.08, 0.008), (0.2, 0.255, 0.95), rot=(25, 0, 0), kind="g")
    zbox((0.62, 0.58, 0.95), (0, 0, 0), kind="c")


def leaf(base, yaw, tilt, length, width, droop=0.25, thick=0.012, kind="b"):
    """Angular leaf blade: two triangles folded along the midrib."""
    bx, by, bz = base
    m = Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(tilt), 3, "X")
    local = [(0, 0, 0), (width / 2, -width * droop, length * 0.4), (0, 0, length), (-width / 2, -width * droop, length * 0.4)]
    pts = [tuple(Vector(base) + m @ Vector(p)) for p in local]
    return sheet(pts, thick, kind)


def plant(base, n, length, width, tilt=(10, 55), droop=0.3):
    for k in range(n):
        yaw = k * 360 / n + R.uniform(-15, 15)
        leaf(base, yaw, R.uniform(*tilt), length * R.uniform(0.75, 1.1), width * R.uniform(0.85, 1.15), droop)


def build_potted_plant():
    zcyl(0.16, 0.4, (0, 0, 0), verts=8, r2=0.22)
    zcyl(0.235, 0.05, (0, 0, 0.38), verts=8)
    zcyl(0.2, 0.02, (0, 0, 0.41), verts=8)
    plant((0, 0, 0.42), 9, 0.7, 0.16)
    zbox((0.47, 0.47, 0.43), (0, 0, 0), kind="c")


# =================================================================================
# Hotel
# =================================================================================
def couch(width, seats):
    zbox((width, 0.86, 0.24), (0, 0, 0.08))
    for x in (-width / 2 + 0.08, width / 2 - 0.08):
        for y in (-0.36, 0.36):
            zcyl(0.03, 0.08, (x, y, 0), verts=6, r2=0.025)
    zbox((width, 0.22, 0.55), (0, -0.32, 0.32))
    inner = width - 0.4
    cw = inner / seats
    for i in range(seats):
        x = -inner / 2 + cw * (i + 0.5)
        zbox((cw - 0.015, 0.62, 0.15), (x, 0.08, 0.32))
        box((cw - 0.015, 0.16, 0.36), (x, -0.16, 0.66), rot=(-10, 0, 0))
    for s in (-1, 1):
        zbox((0.2, 0.86, 0.3), (s * (width / 2 - 0.1), 0, 0.32))
    zbox((width, 0.86, 0.62), (0, 0, 0), kind="c")


def build_sofa():
    couch(2.2, 3)


def build_armchair():
    couch(0.98, 1)


def build_coffee_table():
    zbox((1.2, 0.65, 0.05), (0, 0, 0.38))
    for x in (-0.55, 0.55):
        for y in (-0.28, 0.28):
            zbox((0.05, 0.05, 0.38), (x, y, 0))
    zbox((1.1, 0.55, 0.03), (0, 0, 0.1))
    box((0.15, 0.15, 0.15), (0.2, 0.05, 0.505), rot=(0, 0, 20), kind="g")
    zbox((0.3, 0.22, 0.04), (-0.3, -0.1, 0.43))
    zbox((0.26, 0.2, 0.03), (-0.3, -0.1, 0.47), rot=(0, 0, 8))
    zbox((1.2, 0.65, 0.43), (0, 0, 0), kind="c")


def build_reception_desk():
    L = 4.0
    prism([(-0.45, 0.0), (0.38, 0.0), (0.5, 1.08), (0.5, 1.14), (-0.05, 1.14), (-0.05, 0.76), (-0.45, 0.76)], L, axis="X")
    zbox((L + 0.06, 0.62, 0.04), (0, 0.2, 1.14))
    for x in (-1.0, 1.0):
        box((0.04, 0.03, 1.0), (x, 0.455, 0.55), rot=(-6.3, 0, 0))
    box((L - 0.2, 0.03, 0.035), (0, 0.4, 0.06), kind="g")
    for x in (-0.8, 0.8):
        monitor(x, -0.1, 0.76, facing=-1, w=0.5, h=0.3)
    zbox((0.4, 0.14, 0.02), (-0.8, -0.32, 0.76))
    zbox((L, 0.95, 1.14), (0, 0.02, 0), kind="c")


def build_pendant_lamp():
    zcyl(0.07, 0.03, (0, 0, -0.03), verts=6)
    rod((0, 0, -0.03), (0, 0, -1.2), 0.005, 4)
    zbox((0.2, 0.2, 0.04), (0, 0, -1.24))
    zbox((0.16, 0.16, 0.5), (0, 0, -1.72), kind="g")
    zbox((0.19, 0.19, 0.03), (0, 0, -1.76))
    no_collision()


def build_planter():
    cyl(0.4, 0.85, (0, 0, 0.425), rot=(0, 0, 45), verts=4, r2=0.5)
    cyl(0.52, 0.05, (0, 0, 0.87), rot=(0, 0, 45), verts=4)
    cyl(0.46, 0.02, (0, 0, 0.9), rot=(0, 0, 45), verts=4)
    plant((0, 0, 0.9), 14, 1.15, 0.12, tilt=(8, 50), droop=0.2)
    zbox((0.72, 0.72, 0.9), (0, 0, 0), kind="c")


# =================================================================================
# Server
# =================================================================================
def build_server_rack():
    W, D, H = 0.6, 1.07, 2.0
    rack = zbox((W, D, H), (0, 0, 0.04))
    cut(rack, cutter((W - 0.08, 0.08, H - 0.18), (0, D / 2, 0.04 + H / 2)))
    for s in (-1, 1):
        cut(rack, cutter((0.02, D - 0.2, 0.012), (s * W / 2, 0, 1.0)))
    for k in range(5):
        cut(rack, cutter((W - 0.16, 0.04, 0.02), (0, -0.35 + k * 0.17, 0.04 + H)))
    for x in (-0.25, 0.25):
        for y in (-0.45, 0.45):
            zcyl(0.03, 0.04, (x, y, 0), verts=6)
    n = 12
    for k in range(n):
        z = 0.18 + k * 0.145
        h = 0.12 if k % 3 else 0.09
        zbox((W - 0.1, 0.03, h), (0, D / 2 - 0.04, z))
        for j in range(R.choice([2, 3, 4])):
            zbox((0.018, 0.006, 0.014), (-0.22 + j * 0.035, D / 2 - 0.022, z + h * 0.5), kind="g")
        zbox((0.12, 0.006, 0.02), (0.16, D / 2 - 0.022, z + h * 0.35))
    zbox((W, D, H + 0.04), (0, 0, 0), kind="c")


def build_cable_tray():
    L, Wt = 3.0, 0.4
    z0 = -0.55
    for y in (-Wt / 2, Wt / 2):
        zbox((L, 0.03, 0.08), (0, y, z0))
    for k in range(11):
        x = -L / 2 + 0.1 + k * (L - 0.2) / 10
        zbox((0.03, Wt, 0.02), (x, 0, z0))
    for x in (-1.2, 1.2):
        zbox((0.04, Wt + 0.12, 0.03), (x, 0, z0 - 0.03))
        for y in (-0.26, 0.26):
            rod((x, y, 0), (x, y, z0 - 0.03), 0.008, 4)
            zbox((0.08, 0.08, 0.01), (x, y, -0.01))
    for k, y in enumerate((-0.1, 0.0, 0.1, -0.05, 0.05)):
        z = z0 + 0.04 + (0.035 if k > 2 else 0)
        rod((-L / 2, y, z), (L / 2, y, z), 0.018, 6)
    no_collision()


# =================================================================================
# Club
# =================================================================================
def driver(o, x, z, r, y_face, depth=0.05):
    cut(o, cyl(r, depth * 2, (x, y_face, z), rot=(90, 0, 0), verts=10, kind=None))
    cyl(r * 0.92, 0.04, (x, y_face - depth + 0.02, z), rot=(-90, 0, 0), verts=10, r2=r * 0.35)
    cyl(r * 0.25, 0.03, (x, y_face - depth + 0.05, z), rot=(90, 0, 0), verts=6)


def build_speaker_stack():
    sub = zbox((1.2, 0.8, 0.9), (0, 0, 0.06))
    for x in (-0.3, 0.3):
        driver(sub, x, 0.51, 0.24, 0.4)
    mid = zbox((1.15, 0.74, 0.62), (0, -0.02, 0.98))
    for x in (-0.38, -0.13, 0.13, 0.38):
        driver(mid, x, 1.29, 0.1, 0.35, 0.035)
    top = zbox((1.1, 0.7, 0.45), (0, -0.04, 1.62))
    cut(top, cyl(0.42, 0.5, (0, 0.31, 1.845), rot=(90, 45, 0), verts=4, r2=0.1, kind=None))
    for x in (-0.55, 0.55):
        for y in (-0.36, 0.36):
            zbox((0.08, 0.08, 0.06), (x, y, 0))
    for z, y in ((0.965, 0.41), (1.605, 0.36)):
        zbox((1.05, 0.02, 0.018), (0, y, z), kind="g")
    zbox((1.2, 0.8, 2.07), (0, 0, 0), kind="c")


def build_dj_booth():
    prism([(-0.45, 0.0), (0.4, 0.0), (0.5, 1.0), (-0.45, 1.0)], 2.4, axis="X")
    zbox((2.5, 1.02, 0.05), (0, 0.02, 1.0))
    ang = -math.degrees(math.atan2(0.1, 1.0))
    for z in (0.3, 0.6):
        box((2.2, 0.02, 0.03), (0, 0.4 + 0.1 * z + 0.012, z), rot=(ang, 0, 0), kind="g")
    for x in (-0.68, 0.68):
        zbox((0.5, 0.38, 0.07), (x, -0.05, 1.05))
        zcyl(0.16, 0.015, (x - 0.03, -0.05, 1.12), verts=10)
        zcyl(0.02, 0.02, (x - 0.03, -0.05, 1.135), verts=6, kind="g")
        bar((x + 0.18, 0.1, 1.15), (x + 0.12, -0.1, 1.15), 0.012)
    zbox((0.36, 0.38, 0.08), (0, -0.05, 1.05))
    for i in range(3):
        for j in range(3):
            zcyl(0.015, 0.02, (-0.1 + i * 0.1, 0.06 - j * 0.07, 1.13), verts=6)
    for i in range(3):
        zbox((0.02, 0.06, 0.015), (-0.1 + i * 0.1, -0.17, 1.13), kind="g")
    zbox((2.5, 1.0, 1.15), (0, 0, 0), kind="c")


def build_bar_counter():
    L = 3.0
    b = zbox((L, 0.55, 1.03), (0, -0.05, 0))
    for k in range(3):
        cut(b, cutter((0.86, 0.05, 0.7), (-1.0 + k, 0.225, 0.55)))
    zbox((L + 0.1, 0.75, 0.06), (0, 0.0, 1.03))
    zbox((L, 0.25, 0.04), (0, -0.45, 0.8))
    rod((-L / 2, 0.38, 0.2), (L / 2, 0.38, 0.2), 0.025, 8)
    for x in (-1.2, 0, 1.2):
        bar((x, 0.22, 0.2), (x, 0.38, 0.2), 0.03)
    zbox((L - 0.05, 0.03, 0.02), (0, 0.34, 1.0), kind="g")
    zbox((L, 0.75, 1.09), (0, 0, 0), kind="c")


def build_bar_stool():
    zcyl(0.22, 0.03, (0, 0, 0), verts=8)
    zcyl(0.03, 0.7, (0, 0, 0.03), verts=6)
    ring = []
    n = 8
    for k in range(n):
        a = 2 * math.pi * k / n
        ring.append((0.17 * math.cos(a), 0.17 * math.sin(a), 0.3))
    for k in range(n):
        rod(ring[k], ring[(k + 1) % n], 0.012, 4)
    for k in (0, 4):
        rod((0, 0, 0.3), ring[k], 0.012, 4)
    zcyl(0.2, 0.06, (0, 0, 0.7), verts=10)
    zcyl(0.18, 0.03, (0, 0, 0.76), verts=10)
    zbox((0.42, 0.42, 0.79), (0, 0, 0), kind="c")


def bottle(x, y, z, kind_):
    if kind_ == 0:  # wine
        zcyl(0.038, 0.2, (x, y, z), verts=8)
        zcyl(0.038, 0.05, (x, y, z + 0.2), verts=8, r2=0.014)
        zcyl(0.014, 0.08, (x, y, z + 0.25), verts=6)
    elif kind_ == 1:  # square whisky
        zbox((0.075, 0.075, 0.19), (x, y, z), rot=(0, 0, R.uniform(-20, 20)))
        zcyl(0.02, 0.06, (x, y, z + 0.19), verts=6)
        zcyl(0.025, 0.03, (x, y, z + 0.25), verts=6)
    else:  # tall slim
        zcyl(0.03, 0.26, (x, y, z), verts=6)
        zcyl(0.03, 0.03, (x, y, z + 0.26), verts=6, r2=0.012)
        zcyl(0.012, 0.05, (x, y, z + 0.29), verts=6)


def build_bottle_shelf():
    W, D, H = 2.0, 0.35, 2.2
    for x in (-W / 2, W / 2):
        zbox((0.04, D, H), (x, 0, 0))
    zbox((W, 0.02, H), (0, -D / 2 + 0.01, 0))
    zbox((W - 0.04, D + 0.05, 0.85), (0, 0.025, 0))
    for x in (-0.48, 0.48):
        zbox((0.92, 0.02, 0.75), (x, D / 2 + 0.06, 0.05))
        zbox((0.02, 0.03, 0.18), (x + (0.4 if x < 0 else -0.4), D / 2 + 0.08, 0.5))
    for z in (0.85, 1.3, 1.75, 2.17):
        zbox((W - 0.04, D - 0.02, 0.03), (0, 0, z))
        if z < 2:
            zbox((W - 0.1, 0.02, 0.015), (0, D / 2 - 0.03, z + 0.43), kind="g")
    for z in (0.88, 1.33, 1.78):
        x = -0.9
        while x < 0.88:
            bottle(x, R.uniform(-0.05, 0.05), z, R.choice([0, 0, 1, 2]))
            x += R.uniform(0.11, 0.16)
    zbox((W, D + 0.1, H), (0, 0, 0), kind="c")


# =================================================================================
# Docks
# =================================================================================
def build_bollard():
    zcyl(0.32, 0.06, (0, 0, 0), verts=8)
    zcyl(0.2, 0.42, (0, 0, 0.06), verts=8, r2=0.16)
    zcyl(0.16, 0.06, (0, 0, 0.48), verts=8, r2=0.26)
    zcyl(0.26, 0.08, (0, 0, 0.54), verts=8, r2=0.2)
    zbox((0.6, 0.6, 0.62), (0, 0, 0), kind="c")


def wood_crate(size, base, yaw=0.0):
    w, d, h = size
    m = Matrix.Translation(base) @ Matrix.Rotation(math.radians(yaw), 4, "Z")

    def p(x, y, z):
        return tuple(m @ Vector((x, y, z)))

    zbox((w - 0.06, d - 0.06, h - 0.06), base, rot=(0, 0, yaw))
    BODY[-1].location.z += 0.03
    t = 0.07
    # Frame battens on all twelve edges.
    for sx in (-1, 1):
        for sy in (-1, 1):
            bar(p(sx * (w / 2 - t / 2), sy * (d / 2 - t / 2), 0), p(sx * (w / 2 - t / 2), sy * (d / 2 - t / 2), h), t)
    for z in (t / 2, h - t / 2):
        for sy in (-1, 1):
            bar(p(-w / 2, sy * (d / 2 - t / 2), z), p(w / 2, sy * (d / 2 - t / 2), z), t)
        for sx in (-1, 1):
            bar(p(sx * (w / 2 - t / 2), -d / 2, z), p(sx * (w / 2 - t / 2), d / 2, z), t)
    # Diagonal braces on the long faces.
    for sy in (-1, 1):
        bar(p(-w / 2 + t, sy * (d / 2 - 0.02), t), p(w / 2 - t, sy * (d / 2 - 0.02), h - t), 0.06, 0.04, up=(0, sy, 0))
    zbox(size, base, rot=(0, 0, yaw), kind="c")


def build_crate_stack():
    wood_crate((1.2, 1.0, 1.0), (-0.6, 0, 0))
    wood_crate((1.0, 1.0, 0.9), (0.55, 0.05, 0), yaw=6)
    wood_crate((1.0, 0.9, 0.8), (-0.4, 0, 1.0), yaw=-8)


def build_shipping_container():
    W, L, H = 2.44, 6.06, 2.59
    zbox((W - 0.08, L - 0.1, H - 0.16), (0, 0, 0.08))
    for sx in (-1, 1):
        for sy in (-1, 1):
            zbox((0.16, 0.16, H), (sx * (W / 2 - 0.08), sy * (L / 2 - 0.08), 0))
            for z in (0, H - 0.12):
                zbox((0.18, 0.18, 0.12), (sx * (W / 2 - 0.08), sy * (L / 2 - 0.08), z))
    for z in (0, H - 0.14):
        for sx in (-1, 1):
            zbox((0.12, L - 0.3, 0.14), (sx * (W / 2 - 0.06), 0, z))
        zbox((W - 0.3, 0.12, 0.14), (0, -L / 2 + 0.06, z))
        zbox((W - 0.3, 0.12, 0.14), (0, L / 2 - 0.06, z))
    # Corrugated sides.
    n = 18
    for k in range(n):
        y = -L / 2 + 0.35 + k * (L - 0.7) / (n - 1)
        for sx in (-1, 1):
            zbox((0.04, 0.13, H - 0.36), (sx * (W / 2 - 0.03), y, 0.18))
    for k in range(5):
        x = -W / 2 + 0.35 + k * (W - 0.7) / 4
        zbox((0.13, 0.04, H - 0.36), (x, -L / 2 + 0.03, 0.18))
    for k in range(9):
        y = -L / 2 + 0.5 + k * (L - 1.0) / 8
        zbox((W - 0.3, 0.12, 0.03), (0, y, H - 0.08))
    # Doors at +Y with four locking bars.
    for sx in (-1, 1):
        zbox((W / 2 - 0.2, 0.04, H - 0.36), (sx * (W / 4 - 0.02), L / 2 - 0.01, 0.18))
    for x in (-0.85, -0.35, 0.35, 0.85):
        rod((x, L / 2 + 0.04, 0.2), (x, L / 2 + 0.04, H - 0.2), 0.022, 6)
        for z in (0.25, H - 0.25):
            zbox((0.07, 0.06, 0.08), (x, L / 2 + 0.03, z - 0.04))
        bar((x, L / 2 + 0.06, 1.1), (x + (0.18 if x < 0 else -0.18), L / 2 + 0.06, 1.1), 0.03)
    zbox((W, L, H), (0, 0, 0), kind="c")


def build_small_boat():
    st = [(-3.0, 0.15, (0.75, 0.38), (1.0, 1.15)), (-1.2, 0.0, (0.9, 0.3), (1.1, 1.15)),
          (0.8, 0.0, (0.82, 0.32), (1.06, 1.15)), (2.2, 0.25, (0.42, 0.55), (0.7, 1.18))]
    verts, rings = [], []
    for y, zk, (cx, cz), (gx, gz) in st:
        ring = []
        for p in [(-gx, y, gz), (-cx, y, cz), (0, y, zk), (cx, y, cz), (gx, y, gz)]:
            ring.append(len(verts))
            verts.append(p)
        rings.append(ring)
    top, low = len(verts), len(verts) + 1
    verts += [(0, 3.15, 1.3), (0, 2.95, 0.7)]
    faces = []
    for a, b in zip(rings, rings[1:]):
        for k in range(4):
            faces.append((a[k], a[k + 1], b[k + 1], b[k]))
    a = rings[-1]
    faces += [(a[0], a[1], low, top), (a[1], a[2], low), (a[2], a[3], low), (a[3], a[4], top, low)]
    faces.append(tuple(rings[0]))
    faces.append(tuple([r[0] for r in rings] + [top] + [r[4] for r in rings][::-1]))
    poly(verts, faces)
    # Rub rail along the gunwale.
    for side in (0, 4):
        pts = [verts[r[side]] for r in rings] + [verts[top]]
        for p0, p1 in zip(pts, pts[1:]):
            rod((p0[0] * 1.02, p0[1], p0[2] - 0.12), (p1[0] * 1.02, p1[1], p1[2] - 0.12), 0.035, 6)
    # Cabin with a sloped windscreen and glowing windows.
    zbox((1.4, 1.7, 0.95), (0, -0.9, 1.15))
    zbox((1.6, 2.0, 0.06), (0, -0.85, 2.1))
    sheet([(-0.7, -0.05, 1.15), (0.7, -0.05, 1.15), (0.66, 0.35, 1.75), (-0.66, 0.35, 1.75)], 0.04)
    sheet([(-0.66, 0.35, 1.75), (0.66, 0.35, 1.75), (0.7, -0.05, 2.1), (-0.7, -0.05, 2.1)], 0.04)
    for sx in (-1, 1):
        zbox((0.01, 1.2, 0.26), (sx * 0.705, -0.95, 1.65), kind="g")
    n = Vector((0, 0.83, -0.55)) * 0.025
    sheet([tuple(Vector(p) + n) for p in [(-0.55, 0.03, 1.27), (0.55, 0.03, 1.27), (0.52, 0.27, 1.63), (-0.52, 0.27, 1.63)]],
          0.01, kind="g")
    # Railing on the foredeck, cleats, fenders, outboard motor.
    rail = [(-0.7, 0.4), (-0.6, 1.4), (-0.35, 2.4), (0.0, 2.9), (0.35, 2.4), (0.6, 1.4), (0.7, 0.4)]
    for x, y in rail:
        rod((x, y, 1.15), (x, y, 1.6), 0.015, 4)
    for (x0, y0), (x1, y1) in zip(rail, rail[1:]):
        rod((x0, y0, 1.6), (x1, y1, 1.6), 0.015, 4)
    for sx in (-1, 1):
        zbox((0.08, 0.25, 0.05), (sx * 0.85, -2.6, 1.15))
        for y in (-1.5, 0.3):
            cyl(0.1, 0.35, (sx * 1.14, y, 0.75), verts=6)
    zbox((0.4, 0.45, 0.55), (0, -3.25, 0.85))
    zbox((0.12, 0.14, 0.75), (0, -3.3, 0.1))
    zbox((0.3, 0.25, 0.05), (0, -3.3, 0.08))
    zbox((2.2, 6.3, 1.2), (0, 0, 0), kind="c")
    zbox((1.4, 1.7, 0.95), (0, -0.9, 1.15), kind="c")


def truss(a, b, h, panels, w=0.3, r=0.05):
    """Flat truss from a to b (horizontal), height h upward."""
    a, b = Vector(a), Vector(b)
    up = Vector((0, 0, h))
    bar(a, b, w)
    bar(a + up, b + up, w)
    for k in range(panels + 1):
        p = a.lerp(b, k / panels)
        bar(p, p + up, w * 0.6)
        if k < panels:
            q = a.lerp(b, (k + 1) / panels)
            rod(p + up if k % 2 else p, q if k % 2 else q + up, r, 6)


def build_gantry_crane():
    span, H = 12.0, 13.5
    for sx in (-1, 1):
        x = sx * span / 2
        zbox((0.7, 5.6, 0.6), (x, 0, 0))
        for sy in (-1, 1):
            zbox((0.9, 1.0, 0.5), (x, sy * 2.3, -0.0))
            cyl(0.25, 0.3, (x, sy * 2.3, 0.25), rot=(0, 90, 0), verts=8)
            bar((x, sy * 2.0, 0.6), (x, sy * 0.7, H), 0.55)
        for z0, z1 in [(1.5, 5.0), (5.0, 8.5), (8.5, 12.0)]:
            ya = 2.0 - 1.3 * (z0 - 0.6) / (H - 0.6)
            yb = 2.0 - 1.3 * (z1 - 0.6) / (H - 0.6)
            bar((x, -ya, z0), (x, ya, z0), 0.3)
            rod((x, -ya, z0), (x, yb, z1), 0.07, 6)
        zbox((0.7, 1.8, 0.6), (x, 0, H - 0.3))
        zbox((0.8, 5.6, H), (x, 0, 0), kind="c")
    # Twin top girders (trusses) and cross ties.
    for y in (-0.8, 0.8):
        truss((-span / 2 - 2.5, y, H), (span / 2 + 2.5, y, H), 1.6, 10)
    for x in (-span / 2 - 2.4, -span / 2, 0, span / 2, span / 2 + 2.4):
        bar((x, -0.8, H + 1.6), (x, 0.8, H + 1.6), 0.25)
        bar((x, -0.8, H), (x, 0.8, H), 0.25)
    # Trolley, hoist cables, hook block.
    zbox((2.2, 2.2, 0.9), (2.0, 0, H + 1.75))
    zbox((1.6, 1.4, 0.5), (2.0, 0, H + 2.65))
    for dx in (-0.25, 0.25):
        rod((2.0 + dx, 0, H + 1.75), (2.0 + dx, 0, 7.6), 0.025, 4)
    zbox((0.8, 0.5, 0.7), (2.0, 0, 6.9))
    bar((2.0, 0, 6.9), (2.0, 0, 6.5), 0.1)
    bar((2.0, 0, 6.5), (2.25, 0, 6.3), 0.08)
    bar((2.25, 0, 6.3), (2.25, 0, 6.55), 0.08)
    # Operator cabin under the girder with glowing windows; beacon on top.
    zbox((1.6, 1.6, 1.8), (-4.5, 0, H - 1.85))
    zbox((1.4, 0.02, 0.5), (-4.5, 0.81, H - 0.9), kind="g")
    zbox((0.02, 1.4, 0.5), (-5.31, 0, H - 0.9), kind="g")
    zcyl(0.12, 0.25, (2.0, 0, H + 3.15), verts=6, kind="g")


# =================================================================================
# Park
# =================================================================================
def build_tree_pine():
    lathe([(0.2, 0), (0.15, 1.2), (0.1, 2.2), (0.0, 2.3)], 6, jitter=0.05)
    for (r, z0, h) in [(1.65, 1.15, 2.3), (1.3, 2.35, 2.0), (0.92, 3.45, 1.75), (0.5, 4.5, 1.4)]:
        lathe([(r * 0.55, z0 - 0.05), (r, z0 + 0.12), (0.0, z0 + h)], 7, jitter=0.08, spin=R.uniform(0, 60))
    zbox((0.4, 0.4, 2.0), (0, 0, 0), kind="c")


def build_tree_round():
    lathe([(0.27, 0), (0.2, 0.9), (0.15, 2.4), (0.12, 3.0), (0.0, 3.1)], 6, jitter=0.05)
    for a, b in [((0, 0, 1.8), (0.9, 0.3, 2.9)), ((0, 0, 2.1), (-0.8, -0.5, 3.1)), ((0, 0, 2.4), (0.1, -0.9, 3.3))]:
        rod(a, b, 0.07, 5)
    for (x, y, z, r) in [(0, 0, 3.75, 1.45), (0.95, 0.35, 3.3, 1.0), (-0.9, -0.45, 3.45, 1.05), (0.15, -0.95, 3.6, 0.95),
                         (-0.2, 0.6, 4.6, 0.9)]:
        ico(r, (x, y, z), jitter=0.14, scale=(1, 1, 0.85))
    zbox((0.5, 0.5, 2.2), (0, 0, 0), kind="c")


def build_tree_poplar():
    lathe([(0.16, 0), (0.12, 1.4), (0.0, 1.6)], 5, jitter=0.05)
    lathe([(0.25, 1.2), (0.8, 2.1), (0.95, 3.3), (0.8, 4.6), (0.45, 5.9), (0.0, 7.0)], 5, twist=1.0, jitter=0.2)
    lathe([(0.15, 2.0), (0.55, 2.7), (0.5, 3.6), (0.0, 4.5)], 5, loc=(0.7, 0.35, 0), twist=1.0, jitter=0.2)
    zbox((0.35, 0.35, 1.6), (0, 0, 0), kind="c")


def build_bench():
    prof = [(0.28, 0.0), (0.22, 0.0), (0.2, 0.38), (-0.17, 0.38), (-0.24, 0.0), (-0.3, 0.0), (-0.22, 0.43),
            (-0.33, 0.86), (-0.27, 0.87), (-0.16, 0.45), (0.28, 0.45)]
    for x in (-0.78, 0.78):
        prism(prof, 0.06, loc=(x, 0, 0), axis="X")  # cast side frame, profile in (y, z)
    for y in (0.19, 0.07, -0.05):
        zbox((1.8, 0.1, 0.035), (0, y, 0.45))
    for z in (0.6, 0.76):
        box((1.8, 0.035, 0.11), (0, -0.21 - (z - 0.45) * 0.24, z), rot=(-14, 0, 0))
    for x in (-0.84, 0.84):
        zbox((0.06, 0.4, 0.04), (x, 0.0, 0.64))
        zbox((0.04, 0.04, 0.2), (x, 0.17, 0.45))
    zbox((1.8, 0.56, 0.48), (0, 0.0, 0), kind="c")
    box((1.8, 0.1, 0.45), (0, -0.25, 0.7), rot=(-14, 0, 0), kind="c")


def build_lamp_post():
    zcyl(0.2, 0.08, (0, 0, 0), verts=8)
    zcyl(0.14, 0.4, (0, 0, 0.08), verts=8, r2=0.09)
    zcyl(0.06, 3.1, (0, 0, 0.48), verts=8, r2=0.045)
    for z in (0.5, 1.4, 3.45):
        zcyl(0.075, 0.05, (0, 0, z), verts=8)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        bar((0, 0, 3.4), (0.16 * math.cos(a), 0.16 * math.sin(a), 3.62), 0.025)
    cyl(0.16, 0.38, (0, 0, 3.81), rot=(0, 0, 45), verts=4, r2=0.24, kind="g")
    cyl(0.34, 0.24, (0, 0, 4.12), rot=(0, 0, 45), verts=4, r2=0.05)
    zcyl(0.03, 0.15, (0, 0, 4.24), verts=6)
    zcyl(0.2, 0.03, (0, 0, 3.6), verts=4, spin=45)
    zbox((0.3, 0.3, 4.2), (0, 0, 0), kind="c")


def build_icecream_cart():
    body = zbox((1.6, 0.8, 0.8), (0, 0, 0.35))
    cut(body, cutter((1.4, 0.06, 0.5), (0, 0.4, 0.75)))
    zbox((0.6, 0.02, 0.28), (0, 0.39, 0.62), kind="g")
    zbox((1.7, 0.9, 0.05), (0, 0, 1.15))
    for x in (-0.38, 0.38):
        zbox((0.68, 0.6, 0.04), (x, -0.02, 1.2))
        zbox((0.2, 0.04, 0.03), (x, 0.24, 1.24))
    for sy in (-0.46, 0.46):
        cyl(0.3, 0.06, (0.45, sy, 0.3), rot=(90, 0, 0), verts=10)
        cyl(0.07, 0.1, (0.45, sy, 0.3), rot=(90, 0, 0), verts=6)
    for sy in (-0.3, 0.3):
        zbox((0.06, 0.06, 0.35), (-0.65, sy, 0))
        rod((0.8, sy, 1.0), (1.25, sy, 1.05), 0.022, 6)
    rod((1.25, -0.3, 1.05), (1.25, 0.3, 1.05), 0.025, 6)
    # Umbrella: pole, octagonal canopy with a scalloped rim, finial.
    rod((-0.1, 0, 1.2), (-0.1, 0, 2.8), 0.025, 6)
    lathe([(0.0, 2.32), (1.2, 2.32), (1.25, 2.36), (0.0, 2.85)], 8, loc=(-0.1, 0, 0), spin=22.5)
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        a2 = math.radians(22.5 + 45 * (k + 1))
        p0 = Vector((-0.1 + 1.2 * math.cos(a), 1.2 * math.sin(a), 2.32))
        p1 = Vector((-0.1 + 1.2 * math.cos(a2), 1.2 * math.sin(a2), 2.32))
        mid = (p0 + p1) / 2
        sheet([tuple(p0), tuple(p1), tuple(mid + Vector((0, 0, -0.16)))], 0.012)
    ico(0.06, (-0.1, 0, 2.9), jitter=0.0)
    # Giant cone sign on the front corner.
    rod((0.7, 0.3, 1.2), (0.7, 0.3, 1.55), 0.015, 4)
    cyl(0.0, 0.28, (0.7, 0.3, 1.69), verts=6, r2=0.11)
    ico(0.13, (0.7, 0.3, 1.88), jitter=0.05, kind="g")
    zbox((1.7, 0.9, 1.25), (0, 0, 0), kind="c")


def build_swing_frame():
    H = 2.6
    for x in (-1.4, 1.4):
        for sy in (-1, 1):
            bar((x, sy * 0.95, 0), (x, sy * 0.04, H), 0.09)
            zbox((0.16, 0.16, 0.03), (x, sy * 0.95, 0))
        bar((x, -0.62, 0.85), (x, 0.62, 0.85), 0.06)
        prism([(-0.95, 0), (0.95, 0), (0.08, H), (-0.08, H)], 0.2, loc=(x, 0, 0), axis="X", kind="c")
    rod((-1.6, 0, H + 0.03), (1.6, 0, H + 0.03), 0.06, 8)
    for x in (-0.25, 0.25):
        zbox((0.05, 0.08, 0.08), (x, 0, H - 0.1))


def build_swing_seat():
    L = 2.05
    for x in (-0.25, 0.25):
        segs = 6
        for k in range(segs):
            z0, z1 = -L * k / segs, -L * (k + 1) / segs + 0.02
            bar((x, 0, z0), (x, 0, z1), 0.016, up=(1, 0, 0) if k % 2 else (0, 1, 0))
            zbox((0.03, 0.03, 0.02), (x, 0, z1 - 0.01))
    zbox((0.3, 0.2, 0.04), (0, 0, -L - 0.04))
    for s in (-1, 1):
        box((0.12, 0.2, 0.04), (s * 0.2, 0, -L - 0.005), rot=(0, s * 18, 0))
    no_collision()


def build_slide():
    pz = 1.8
    for x in (-0.5, 0.5):
        for y in (-1.7, -0.75):
            zbox((0.08, 0.08, 2.6), (x, y, 0))
    zbox((1.08, 1.03, 0.08), (0, -1.225, pz - 0.08))
    for x in (-0.5, 0.5):
        zbox((0.05, 1.0, 0.05), (x, -1.225, 2.35))
        zbox((0.05, 1.0, 0.05), (x, -1.225, 2.0))
    zbox((1.0, 0.05, 0.05), (0, -1.7, 2.55))
    # Ladder at the back.
    for x in (-0.32, 0.32):
        bar((x, -2.45, 0), (x, -1.75, pz), 0.06)
    for k in range(1, 6):
        t = k / 6
        rod((-0.32, -2.45 + 0.7 * t, pz * t), (0.32, -2.45 + 0.7 * t, pz * t), 0.025, 6)
    # Chute: a U channel down the front, then a flat run-out.
    u = [(-0.36, 0), (0.36, 0), (0.36, 0.22), (0.31, 0.22), (0.31, 0.05), (-0.31, 0.05), (-0.31, 0.22), (-0.36, 0.22)]
    dy, dz = 2.6, pz - 0.35
    L = math.hypot(dy, dz)
    ang = -math.degrees(math.atan2(dz, dy))
    prism(u, L, loc=(0, -0.7 + dy / 2, 0.35 + dz / 2 - 0.05), axis="Y", rot=(ang, 0, 0))
    prism(u, 0.7, loc=(0, -0.7 + dy + 0.33, 0.3), axis="Y")
    for x in (-0.3, 0.3):
        zbox((0.06, 0.06, 0.3), (x, 2.15, 0))
    zbox((1.1, 1.8, 2.6), (0, -1.6, 0), kind="c")
    box((0.72, L, 0.25), (0, -0.7 + dy / 2, 0.42 + dz / 2 - 0.05), rot=(ang, 0, 0), kind="c")


def build_sandbox():
    S = 3.0
    for s in (-1, 1):
        zbox((S, 0.2, 0.3), (0, s * (S / 2 - 0.1), 0))
        zbox((0.2, S - 0.4, 0.3), (s * (S / 2 - 0.1), 0, 0))
        zbox((S, 0.2, 0.3), (0, s * (S / 2 - 0.1), 0), kind="c")
        zbox((0.2, S - 0.4, 0.3), (s * (S / 2 - 0.1), 0, 0), kind="c")
    for sx, sy in [(-1, -1), (1, 1)]:
        c = S / 2 - 0.05
        sheet([(sx * c, sy * c, 0.32), (sx * (c - 0.6), sy * c, 0.32), (sx * c, sy * (c - 0.6), 0.32)], 0.04)
    zbox((S - 0.4, S - 0.4, 0.12), (0, 0, 0))
    for x, y, r in [(-0.5, 0.3, 0.55), (0.6, -0.4, 0.4)]:
        lathe([(r, 0.12), (r * 0.5, 0.25), (0.0, 0.32)], 7, loc=(x, y, 0), jitter=0.1)
    zcyl(0.08, 0.16, (0.5, 0.6, 0.12), verts=8, r2=0.11)
    rod((0.39, 0.6, 0.27), (0.61, 0.6, 0.27), 0.008, 4)
    bar((0.0, -0.8, 0.14), (-0.3, -0.6, 0.15), 0.025, 0.01)
    zbox((0.12, 0.08, 0.01), (-0.35, -0.57, 0.12), rot=(0, 0, -30))
    zbox((0.3, 0.3, 0.16), (-0.7, -0.5, 0.12))
    for dx, dy in [(-1, -1), (1, -1), (-1, 1), (1, 1)]:
        zbox((0.07, 0.07, 0.07), (-0.7 + dx * 0.115, -0.5 + dy * 0.115, 0.28))


def build_park_bin():
    zcyl(0.24, 0.04, (0, 0, 0), verts=10)
    zcyl(0.22, 0.75, (0, 0, 0.04), verts=10, r2=0.24)
    for z in (0.2, 0.55):
        zcyl(0.245, 0.04, (0, 0, z), verts=10)
    zcyl(0.27, 0.05, (0, 0, 0.79), verts=10)
    zcyl(0.26, 0.1, (0, 0, 0.84), verts=10, r2=0.13)
    zbox((0.54, 0.54, 0.94), (0, 0, 0), kind="c")


def build_picnic_table():
    for k in range(5):
        zbox((1.8, 0.145, 0.04), (0, -0.3 + k * 0.15, 0.73))
    for sy in (-1, 1):
        for k in range(2):
            zbox((1.8, 0.13, 0.04), (0, sy * (0.56 + k * 0.14), 0.43))
    for x in (-0.65, 0.65):
        for sy in (-1, 1):
            bar((x, sy * 0.78, 0), (x, -sy * 0.12, 0.73), 0.07, 0.05, up=(0, 0, 1))
        zbox((0.07, 1.7, 0.06), (x, 0, 0.37))
        zbox((0.07, 0.75, 0.06), (x, 0, 0.67))
    zbox((1.8, 0.78, 0.77), (0, 0, 0), kind="c")
    for sy in (-1, 1):
        zbox((1.8, 0.3, 0.47), (0, sy * 0.63, 0), kind="c")


# =================================================================================
# Street
# =================================================================================
def build_street_bin():
    b = zbox((0.5, 0.4, 0.82), (0, 0, 0.03))
    cut(b, cutter((0.38, 0.04, 0.5), (0, 0.2, 0.42)))
    zbox((0.46, 0.36, 0.03), (0, 0, 0))
    hood = zbox((0.54, 0.44, 0.14), (0, 0, 0.85))
    cut(hood, cutter((0.34, 0.2, 0.08), (0, 0.22, 0.92)))
    zbox((0.2, 0.15, 0.02), (0.1, -0.08, 0.99))
    zbox((0.54, 0.44, 1.0), (0, 0, 0), kind="c")


def build_hydrant():
    zcyl(0.17, 0.06, (0, 0, 0), verts=8)
    zcyl(0.12, 0.5, (0, 0, 0.06), verts=8, r2=0.11)
    zcyl(0.15, 0.05, (0, 0, 0.56), verts=8)
    zcyl(0.12, 0.14, (0, 0, 0.61), verts=8, r2=0.06)
    zcyl(0.03, 0.05, (0, 0, 0.75), verts=5)
    for sx in (-1, 1):
        cyl(0.045, 0.12, (sx * 0.15, 0, 0.42), rot=(0, 90, 0), verts=6)
        cyl(0.035, 0.03, (sx * 0.22, 0, 0.42), rot=(0, 90, 0), verts=5)
    cyl(0.065, 0.12, (0, 0.15, 0.36), rot=(90, 0, 0), verts=6)
    cyl(0.05, 0.03, (0, 0.22, 0.36), rot=(90, 0, 0), verts=5)
    zbox((0.4, 0.4, 0.8), (0, 0, 0), kind="c")


def build_vending_machine():
    W, D, H = 0.9, 0.8, 1.9
    b = zbox((W, D, H), (0, 0, 0.04))
    cut(b, cutter((0.56, 0.1, 1.15), (-0.1, D / 2, 1.2)))
    cut(b, cutter((0.5, 0.12, 0.16), (-0.1, D / 2, 0.3)))
    zbox((0.55, 0.01, 1.13), (-0.1, D / 2 - 0.045, 0.625), kind="g")
    for k in range(5):
        z = 0.68 + k * 0.215
        zbox((0.54, 0.09, 0.015), (-0.1, D / 2 - 0.03, z))
        for j in range(5):
            x = -0.32 + j * 0.11
            if (k + j) % 3 == 0:
                zbox((0.06, 0.06, 0.14), (x, D / 2 - 0.03, z + 0.015))
            else:
                zcyl(0.03, 0.12, (x, D / 2 - 0.03, z + 0.015), verts=6)
    for i in range(2):
        for j in range(5):
            zbox((0.04, 0.012, 0.03), (0.27 + i * 0.07, D / 2 + 0.006, 1.2 + j * 0.06), kind="g")
    zbox((0.14, 0.012, 0.06), (0.3, D / 2 + 0.006, 1.55), kind="g")
    zbox((0.04, 0.02, 0.1), (0.3, D / 2 + 0.01, 1.0))
    zbox((0.8, 0.012, 0.1), (0, D / 2 + 0.006, 1.83), kind="g")
    for x in (-0.38, 0.38):
        zbox((0.06, D - 0.1, 0.04), (x, 0, 0))
    zbox((W, D, H + 0.04), (0, 0, 0), kind="c")


def build_street_sign():
    zcyl(0.09, 0.05, (0, 0, 0), verts=6)
    zcyl(0.035, 3.0, (0, 0, 0), verts=6)
    zcyl(0.045, 0.05, (0, 0, 3.0), verts=6)
    zbox((0.85, 0.025, 0.17), (0.35, 0, 2.8))
    zbox((0.025, 0.85, 0.17), (0, 0.35, 2.6))
    cyl(0.23, 0.02, (0, 0.04, 2.1), rot=(90, 0, 0), verts=10)
    cyl(0.18, 0.024, (0, 0.04, 2.1), rot=(90, 0, 0), verts=10)
    box((0.36, 0.03, 0.05), (0, 0.055, 2.1), rot=(0, 45, 0))
    zbox((0.1, 0.1, 3.0), (0, 0, 0), kind="c")


def build_bike_rack():
    hoop = [(-0.35, 0.0), (-0.35, 0.6), (-0.25, 0.76), (0.25, 0.76), (0.35, 0.6), (0.35, 0.0)]
    for x in (-0.8, 0.0, 0.8):
        for (y0, z0), (y1, z1) in zip(hoop, hoop[1:]):
            rod((x, y0, z0), (x, y1, z1), 0.025, 6)
        zbox((0.07, 0.76, 0.78), (x, 0, 0), kind="c")
    for y in (-0.35, 0.35):
        zbox((1.8, 0.06, 0.02), (0, y, 0))


def build_traffic_cone():
    zbox((0.38, 0.38, 0.035), (0, 0, 0))
    zcyl(0.14, 0.66, (0, 0, 0.035), verts=8, r2=0.025)

    def rad(z):
        return 0.14 + (0.025 - 0.14) * (z - 0.035) / 0.66

    for z0, z1 in [(0.25, 0.34), (0.44, 0.5)]:
        zcyl(rad(z0) + 0.006, z1 - z0, (0, 0, z0), verts=8, r2=rad(z1) + 0.006, kind="g")
    zbox((0.38, 0.38, 0.7), (0, 0, 0), kind="c")


# =================================================================================
# Alley
# =================================================================================
def _bake(o):
    """Applies an object's transform so its vertices are in world space."""
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o


def stroke(a, b, w, depth, normal, kind="g"):
    """Flat glowing stroke from a to b, w wide in the face plane, depth along `normal`."""
    return bar(a, b, w, depth, kind=kind, up=normal)


GLYPHS = [
    [((-0.4, 0.4), (0.4, 0.4)), ((0.0, 0.4), (0.0, -0.4)), ((-0.3, -0.1), (0.3, -0.1))],
    [((-0.4, 0.4), (-0.4, -0.4)), ((-0.4, 0.4), (0.4, 0.4)), ((0.0, 0.1), (0.4, -0.4))],
    [((-0.4, 0.3), (0.4, 0.3)), ((0.4, 0.3), (-0.2, -0.4)), ((-0.05, 0.0), (0.4, -0.4))],
    [((-0.4, -0.4), (0.0, 0.4)), ((0.0, 0.4), (0.4, -0.4)), ((-0.3, 0.45), (0.3, 0.45))],
    [((-0.4, 0.4), (0.4, 0.4)), ((-0.4, 0.4), (-0.4, -0.4)), ((-0.4, -0.4), (0.4, -0.4)), ((0.1, 0.0), (0.4, 0.0))],
    [((0.0, 0.45), (0.0, -0.45)), ((-0.4, 0.2), (0.4, 0.2)), ((-0.35, -0.3), (0.35, -0.15))],
    [((-0.4, 0.4), (0.4, -0.4)), ((-0.4, -0.1), (-0.1, -0.4)), ((0.1, 0.4), (0.4, 0.1))],
]


def glyph(idx, centre, size, u_axis, v_axis, normal, w=0.03, depth=0.02):
    c, u, v = Vector(centre), Vector(u_axis), Vector(v_axis)
    for (u0, v0), (u1, v1) in GLYPHS[idx % len(GLYPHS)]:
        stroke(c + u * u0 * size + v * v0 * size, c + u * u1 * size + v * v1 * size, w, depth, normal)


def tube_rect(centre, half_u, half_v, u_axis, v_axis, normal, w=0.03, depth=0.025):
    c, u, v = Vector(centre), Vector(u_axis), Vector(v_axis)
    pts = [c - u * half_u - v * half_v, c + u * half_u - v * half_v, c + u * half_u + v * half_v, c - u * half_u + v * half_v]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        stroke(a - (b - a).normalized() * w / 2, b + (b - a).normalized() * w / 2, w, depth, normal)


def build_dumpster():
    L = 1.82
    prism([(-0.48, 0.2), (0.44, 0.2), (0.52, 1.1), (-0.52, 1.16)], L, axis="X")
    zbox((L - 0.1, 0.86, 0.04), (0, -0.02, 0.17))  # floor skid
    # Ribs down the front and back, rim band along the top.
    for x in (-0.6, 0.0, 0.6):
        bar((x, 0.465, 0.22), (x, 0.545, 1.08), 0.07, 0.04, up=(0, 1, 0))
        bar((x, -0.505, 0.22), (x, -0.545, 1.12), 0.07, 0.04, up=(0, 1, 0))
    bar((-L / 2 - 0.02, 0.54, 1.06), (L / 2 + 0.02, 0.54, 1.06), 0.08, 0.05, up=(0, 1, 0))
    bar((-L / 2 - 0.02, -0.54, 1.11), (L / 2 + 0.02, -0.54, 1.11), 0.08, 0.05, up=(0, 1, 0))
    for sx in (-1, 1):
        # Side lifting pockets (sleeves open front to back).
        p = zbox((0.1, 0.62, 0.2), (sx * (L / 2 + 0.05), -0.02, 0.62))
        cut(p, cutter((0.06, 0.8, 0.12), (sx * (L / 2 + 0.05), -0.02, 0.72)))
        zbox((0.05, 0.9, 0.06), (sx * (L / 2 + 0.02), -0.02, 0.95))
        for sy in (-1, 1):
            # Casters.
            x, y = sx * 0.72, sy * 0.33
            zbox((0.1, 0.1, 0.03), (x, y, 0.15))
            for dx in (-0.035, 0.035):
                zbox((0.015, 0.06, 0.09), (x + dx, y, 0.07))
            cyl(0.07, 0.05, (x, y, 0.07), rot=(0, 90, 0), verts=8)
    # Hinge pin and two lids (the right one propped open on a brick of trash).
    rod((-L / 2, -0.55, 1.17), (L / 2, -0.55, 1.17), 0.02, 6)
    slope = -math.degrees(math.atan2(0.06, 1.04))
    for sx, ang in ((-1, slope), (1, 16.0)):
        m = Matrix.Translation((sx * 0.46, -0.53, 1.17)) @ Matrix.Rotation(math.radians(ang), 4, "X")
        box((0.9, 1.08, 0.04), tuple(m @ Vector((0, 0.54, 0.02))), rot=(ang, 0, 0))
        box((0.9, 0.03, 0.09), tuple(m @ Vector((0, 1.08, -0.01))), rot=(ang, 0, 0))
        for t in (0.3, 0.7):
            box((0.84, 0.05, 0.025), tuple(m @ Vector((0, 1.08 * t, 0.05))), rot=(ang, 0, 0))
        box((0.14, 0.04, 0.03), tuple(m @ Vector((0, 1.1, 0.04))), rot=(ang, 0, 0))
    rod((0.55, 0.36, 1.08), (0.5, 0.32, 1.41), 0.018, 6)  # the stick propping the lid
    zbox((1.9, 1.1, 1.2), (0, 0, 0), kind="c")


def _bag(loc, r, scale, knot=True):
    o = _bake(ico(r, loc, jitter=0.16, scale=scale))
    for v in o.data.vertices:
        v.co.z = max(v.co.z, 0.0)
    top = max(v.co.z for v in o.data.vertices)
    if knot:
        x, y = loc[0], loc[1]
        cyl(0.07, 0.1, (x, y, top + 0.02), verts=5, r2=0.025)
        for s in (-1, 1):
            ico(0.045, (x + s * 0.05, y, top + 0.09), jitter=0.1, scale=(1.4, 0.6, 0.8))


def build_trash_bags():
    _bag((-0.3, -0.1, 0.28), 0.36, (1.0, 0.95, 0.8))
    _bag((0.3, -0.12, 0.26), 0.34, (1.05, 0.9, 0.78))
    _bag((0.0, 0.25, 0.22), 0.3, (1.1, 0.85, 0.75))
    _bag((0.05, -0.05, 0.5), 0.27, (0.95, 0.9, 0.85))
    zbox((1.1, 0.85, 0.55), (0, 0, 0), kind="c")


def build_oil_drum():
    R0 = 0.3
    lathe([(R0 - 0.015, 0.0), (R0, 0.02), (R0, 0.88), (R0 - 0.01, 0.9), (R0 - 0.035, 0.9), (R0 - 0.035, 0.12)], 10)
    for z in (0.3, 0.6):
        zcyl(R0 + 0.015, 0.035, (0, 0, z - 0.017), verts=10)
    zcyl(R0 + 0.008, 0.025, (0, 0, 0.86), verts=10)  # top chime
    zcyl(R0 + 0.008, 0.025, (0, 0, 0.015), verts=10)  # bottom chime
    # Charred lip: a dark ring sitting just inside the rim.
    zcyl(R0 - 0.04, 0.03, (0, 0, 0.82), verts=10)
    cut(BODY[-1], cyl(R0 - 0.08, 0.2, (0, 0, 0.83), verts=10, kind=None))
    zcyl(R0, 0.9, (0, 0, 0), verts=8, kind="c")


def build_ac_unit():
    """Origin at the back-bottom centre of the cabinet (wall at -Y); the bracket reaches 0.4 m below."""
    W, D, H = 0.9, 0.6, 0.6
    b = zbox((W, D, H), (0, D / 2, 0))
    fx, fz = -0.15, 0.3
    cut(b, cyl(0.24, 0.12, (fx, D, fz), rot=(90, 0, 0), verts=12, kind=None))
    for z in (0.1, 0.18, 0.26, 0.34, 0.42, 0.5):
        cut(b, cutter((0.2, 0.06, 0.025), (0.3, D, z)))
    for k in range(3):
        a = math.radians(90 + 120 * k)
        box((0.17, 0.01, 0.07), (fx + 0.11 * math.cos(a), D - 0.04, fz + 0.11 * math.sin(a)), rot=(25, -math.degrees(a), 0))
    cyl(0.05, 0.04, (fx, D - 0.035, fz), rot=(90, 0, 0), verts=8)
    for dz in (-0.16, -0.08, 0.0, 0.08, 0.16):
        hw = math.sqrt(0.245 ** 2 - dz ** 2)
        rod((fx - hw, D + 0.005, fz + dz), (fx + hw, D + 0.005, fz + dz), 0.006, 4)
    rod((fx, D + 0.012, fz - 0.24), (fx, D + 0.012, fz + 0.24), 0.008, 4)
    zbox((W + 0.04, D + 0.02, 0.03), (0, D / 2, H))  # lid
    # Pipe stubs on the right side, into the wall.
    for z in (0.15, 0.25):
        cyl(0.02, 0.08, (W / 2 + 0.04, 0.12, z), rot=(0, 90, 0), verts=6)
        rod((W / 2 + 0.08, 0.12, z), (W / 2 + 0.08, 0.02, z), 0.015, 6)
    # Bracket: two angle arms with diagonal braces off wall plates.
    for x in (-0.35, 0.35):
        zbox((0.07, 0.02, 0.45), (x, 0.01, -0.4))
        zbox((0.05, D - 0.02, 0.04), (x, D / 2, -0.04))
        bar((x, 0.03, -0.35), (x, D - 0.1, -0.04), 0.04)
    no_collision()


def build_fire_escape():
    """One storey. Origin at the back-centre of the platform at floor level (wall at -Y).
    Stack copies at z = 3.2 * k: each storey's stair arrives through the opening in the next deck."""
    W, D, ST = 3.0, 1.3, 3.2
    xb, xt = 1.4, -0.9  # stair foot / head (x)
    xo = xt + (xb - xt) * (2.0 / ST)  # end of the deck opening the stair from below comes through
    hx = W / 2 - 0.03
    # Deck frame.
    for y in (0.03, D - 0.03):
        bar((-W / 2, y, -0.04), (W / 2, y, -0.04), 0.06, 0.08)
    for x in (-hx, hx):
        bar((x, 0.0, -0.04), (x, D, -0.04), 0.06, 0.08)
    bar((xt, 0.6, -0.03), (xo, 0.6, -0.03), 0.05, 0.06)
    for x in (xt, xo):
        bar((x, 0.6, -0.03), (x, D - 0.03, -0.03), 0.05, 0.06)
    # Slats (short where the opening is).
    x = -hx + 0.1
    while x < hx - 0.05:
        y1 = 0.6 if xt < x < xo else D - 0.05
        zbox((0.05, y1 - 0.05, 0.025), (x, 0.05 + (y1 - 0.05) / 2, -0.025))
        x += 0.12
    # Railings: front and both ends, plus a guard on the opening's inner edge.
    for px in (-hx, -0.5, 0.5, hx):
        rod((px, D - 0.03, 0), (px, D - 0.03, 1.0), 0.02, 6)
    for x in (-hx, hx):
        rod((x, 0.05, 0), (x, 0.05, 1.0), 0.02, 6)
    for z, r in ((1.0, 0.025), (0.5, 0.012)):
        rod((-hx, D - 0.03, z), (hx, D - 0.03, z), r, 6)
        for x in (-hx, hx):
            rod((x, 0.05, z), (x, D - 0.03, z), r, 6)
    rod((xo, 0.58, 0), (xo, 0.58, 1.0), 0.015, 6)
    rod((xt, 0.58, 1.0), (xo, 0.58, 1.0), 0.015, 6)
    # Stair up to the next storey.
    for y in (0.66, 1.2):
        bar((xb + 0.12, y, -0.08), (xt - 0.05, y, ST + 0.02), 0.2, 0.03, up=(0, 1, 0))
        bar((xb, y, 0.95), (xt, y, ST + 0.95), 0.04, 0.04, up=(0, 1, 0))
        rod((xb, y, 0), (xb, y, 0.95), 0.016, 6)
    n = 12
    for i in range(1, n):
        t = i / n
        box((0.2, 0.5, 0.03), (xb - (xb - xt) * t, 0.93, ST * t - 0.015))
    for i in range(1, 4):
        t = i / 4
        rod((xb - (xb - xt) * t, 1.2, ST * t), (xb - (xb - xt) * t, 1.2, ST * t + 0.95), 0.01, 4)
    # Roof-access ladder stub on the wall side.
    for x in (1.0, 1.36):
        rod((x, 0.14, 0), (x, 0.14, 1.7), 0.018, 6)
    for k in range(1, 6):
        rod((1.0, 0.14, k * 0.3), (1.36, 0.14, k * 0.3), 0.012, 4)
    # Wall brackets: plates and knee braces under the deck.
    for x in (-1.35, 0.0, 1.35):
        zbox((0.12, 0.02, 0.8), (x, 0.01, -0.75))
        bar((x, 0.03, -0.7), (x, D - 0.08, -0.07), 0.05)
        bar((x, 0.0, -0.06), (x, D - 0.05, -0.06), 0.05, 0.05)
    no_collision()


def build_neon_sign_vertical():
    """Blade sign standing out from the wall. Origin at the bracket's wall point at the sign's vertical
    centre (wall at -Y); the blade's faces look along +-X, its outer edge along +Y."""
    H, Wd, T = 2.4, 0.5, 0.15
    y0 = 0.18
    yc = y0 + Wd / 2
    zbox((T, Wd, H), (0, yc, -H / 2))
    for z in (-H / 2 - 0.05, H / 2):
        zbox((T + 0.04, Wd + 0.04, 0.05), (0, yc, z))
    zbox((0.08, 0.03, 2.0), (0, 0.015, -1.0))  # wall rail
    for z in (-0.9, 0.0, 0.9):
        zbox((0.05, y0 - 0.03, 0.05), (0, 0.03 + (y0 - 0.03) / 2, z - 0.025))
        bar((0, 0.03, z - 0.25), (0, y0, z - 0.03), 0.03)
    for s in (-1, 1):
        n = (s, 0, 0)
        fx = s * (T / 2 + 0.012)
        tube_rect((fx, yc, 0), Wd / 2 - 0.05, H / 2 - 0.06, (0, 1, 0), (0, 0, 1), n)
        for k in range(5):
            glyph(k + (0 if s > 0 else 2), (fx, yc, 0.84 - k * 0.42), 0.3, (0, s, 0), (0, 0, 1), n)
    stroke((0, y0 + Wd + 0.012, -H / 2 + 0.08), (0, y0 + Wd + 0.012, H / 2 - 0.08), 0.04, 0.025, (0, 1, 0))
    no_collision()


def build_neon_sign_box():
    """Flush wall box sign. Origin at the centre of its back face (wall at -Y)."""
    W, D, H = 2.4, 0.25, 0.7
    b = zbox((W, D, H), (0, D / 2, -H / 2))
    cut(b, cutter((W - 0.12, 0.08, H - 0.12), (0, D, 0)))
    n = (0, 1, 0)
    yf = D - 0.03
    tube_rect((0, yf, 0), W / 2 - 0.1, H / 2 - 0.1, (1, 0, 0), (0, 0, 1), n, w=0.03)
    for k in range(5):
        glyph((k * 3) % len(GLYPHS), (-0.88 + k * 0.44, yf, 0.0), 0.36, (1, 0, 0), (0, 0, 1), n)
    for x in (-1.0, 1.0):
        zbox((0.1, 0.04, 0.04), (x, 0.02, H / 2))  # top fixing lugs
    no_collision()


def build_wall_lamp():
    """Caged bulb on a bracket. Origin at the wall point (wall at -Y)."""
    zbox((0.12, 0.02, 0.2), (0, 0.01, -0.06))
    zbox((0.05, 0.03, 0.05), (0, 0.035, 0.02))
    bar((0, 0.05, 0.045), (0, 0.22, 0.17), 0.03)
    bar((0, 0.2, 0.17), (0, 0.3, 0.17), 0.03)
    rod((0, 0.3, 0.17), (0, 0.3, 0.1), 0.01, 6)
    zcyl(0.15, 0.08, (0, 0.3, 0.02), verts=8, r2=0.05)
    zcyl(0.03, 0.04, (0, 0.3, -0.02), verts=6)
    ico(0.055, (0, 0.3, -0.08), jitter=0.0, kind="g", spin=(0, 0, 0))
    n = 6
    pts_top, pts_bot = [], []
    for k in range(n):
        a = 2 * math.pi * k / n
        pts_top.append((0.12 * math.cos(a), 0.3 + 0.12 * math.sin(a), 0.02))
        pts_bot.append((0.05 * math.cos(a), 0.3 + 0.05 * math.sin(a), -0.17))
    for k in range(n):
        mid = (0.1 * math.cos(2 * math.pi * k / n), 0.3 + 0.1 * math.sin(2 * math.pi * k / n), -0.1)
        rod(pts_top[k], mid, 0.006, 4)
        rod(mid, pts_bot[k], 0.006, 4)
    for k in range(n):
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        rod((0.1 * math.cos(a), 0.3 + 0.1 * math.sin(a), -0.1), (0.1 * math.cos(b), 0.3 + 0.1 * math.sin(b), -0.1), 0.006, 4)
    zcyl(0.055, 0.015, (0, 0.3, -0.18), verts=6)
    no_collision()


def build_pipe_cluster():
    """Three pipes up a wall. Origin at the base centre against the wall (wall at -Y)."""
    pipes = [(-0.17, 0.11, 0.055, 0.0, 6.0), (0.0, 0.16, 0.075, 0.35, 5.7), (0.17, 0.11, 0.045, 0.7, 5.9)]
    for x, y, r, z0, z1 in pipes:
        rod((x, y, z0), (x, y, z1), r, 8)
        for z in (z0, z1):
            if z <= 0.01 or z >= 5.99:
                continue
            ico(r * 1.15, (x, y, z), jitter=0.0, spin=(0, 0, 22.5))
            rod((x, y, z), (x, 0.0, z), r, 8)
            cyl(r + 0.02, 0.025, (x, 0.02, z), rot=(90, 0, 0), verts=8)
        for z in (z0 + 1.6, z0 + 3.5):
            if z < z1 - 0.3:
                zcyl(r + 0.015, 0.05, (x, y, z), verts=8)  # flanges
    for z in (1.4, 3.0, 4.6):
        zbox((0.52, 0.03, 0.06), (0, 0.015, z))
        zbox((0.5, 0.025, 0.05), (0, 0.24, z))
        for x in (-0.25, 0.25):
            zbox((0.03, 0.23, 0.05), (x, 0.13, z))
    no_collision()


def build_cardboard_boxes():
    def cbox(size, base, yaw, flaps=False):
        w, d, h = size
        zbox(size, base, rot=(0, 0, yaw))
        m = Matrix.Translation(base) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
        zbox((0.06, d + 0.006, 0.004), tuple(m @ Vector((0, 0, h))), rot=(0, 0, yaw))  # tape
        zbox(size, base, rot=(0, 0, yaw), kind="c")
        if flaps:
            for s in (-1, 1):
                hm = m @ Matrix.Translation((0, s * d / 2, h)) @ Matrix.Rotation(math.radians(-s * 110), 4, "X")
                box((w - 0.01, d / 2, 0.006), tuple(hm @ Vector((0, s * d / 4, 0))),
                    rot=tuple(math.degrees(a) for a in hm.to_euler()))
    cbox((0.55, 0.48, 0.42), (-0.2, -0.05, 0), 4)
    cbox((0.42, 0.4, 0.36), (0.28, 0.12, 0), -12)
    cbox((0.45, 0.36, 0.34), (-0.12, -0.02, 0.42), 14, flaps=True)


def build_pallet():
    for y in (-0.45, 0.0, 0.45):
        zbox((1.2, 0.1, 0.022), (0, y, 0))
        for x in (-0.55, 0.0, 0.55):
            zbox((0.1, 0.12, 0.085), (x, y, 0.022))
    for x in (-0.55, 0.0, 0.55):
        zbox((0.1, 1.0, 0.022), (x, 0, 0.107))
    for k in range(7):
        zbox((1.2, 0.1, 0.022), (0, -0.45 + k * 0.15, 0.129))
    zbox((1.2, 1.0, 0.15), (0, 0, 0), kind="c")


def _clip(p, d, lo, hi):
    """Clips the infinite line p + t*d (2D) to the box lo..hi; returns two points or None."""
    t0, t1 = -1e9, 1e9
    for i in range(2):
        if abs(d[i]) < 1e-9:
            if not lo[i] <= p[i] <= hi[i]:
                return None
            continue
        a, b = (lo[i] - p[i]) / d[i], (hi[i] - p[i]) / d[i]
        t0, t1 = max(t0, min(a, b)), min(t1, max(a, b))
    if t1 - t0 < 0.05:
        return None
    return (p[0] + d[0] * t0, p[1] + d[1] * t0), (p[0] + d[0] * t1, p[1] + d[1] * t1)


def build_chainlink_fence():
    W, H = 3.0, 2.3
    hx = W / 2
    for x in (-hx, hx):
        zcyl(0.08, 0.05, (x, 0, 0), verts=6)
        zcyl(0.035, H + 0.05, (x, 0, 0), verts=8)
        zcyl(0.045, 0.06, (x, 0, H + 0.02), verts=8)
        # Barbed-wire arm angled out over +Y.
        bar((x, 0, H + 0.04), (x, 0.32, H + 0.36), 0.04, 0.03)
    rod((-hx, 0, H - 0.03), (hx, 0, H - 0.03), 0.025, 8)
    rod((-hx, 0, 0.1), (hx, 0, 0.1), 0.008, 4)  # tension wire
    lo, hi = (-hx + 0.04, 0.12), (hx - 0.04, H - 0.06)
    step = 0.34
    for s in (1, -1):
        for k in range(-12, 14):
            seg = _clip((k * step, 0.0), (1.0, s * 1.0), lo, hi)
            if seg:
                (x0, z0), (x1, z1) = seg
                rod((x0, 0.0, z0), (x1, 0.0, z1), 0.005, 4)
    for t in (0.33, 0.66, 1.0):
        y, z = 0.32 * t, H + 0.04 + 0.32 * t
        rod((-hx, y, z), (hx, y, z), 0.005, 4)
        for k in range(8):
            x = -hx + 0.2 + k * (W - 0.4) / 7 + (0.06 if t < 0.5 else 0.0)
            bar((x - 0.03, y, z - 0.03), (x + 0.03, y, z + 0.03), 0.008)
            bar((x - 0.03, y, z + 0.03), (x + 0.03, y, z - 0.03), 0.008)
    zbox((W, 0.1, H + 0.3), (0, 0, 0), kind="c")


def build_jersey_barrier():
    prof = [(-0.3, 0.0), (0.3, 0.0), (0.3, 0.08), (0.18, 0.33), (0.08, 0.9), (-0.08, 0.9), (-0.18, 0.33), (-0.3, 0.08)]
    b = prism(prof, 2.2, axis="X")
    for x in (-0.6, 0.6):
        cut(b, cutter((0.3, 0.8, 0.16), (x, 0, 0.0)))
    for x in (-0.95, 0.95):
        cut(b, cutter((0.06, 0.04, 0.04), (x, 0, 0.9)))  # lifting holes
    prism(prof, 2.2, axis="X", kind="c")


def build_traffic_light():
    zcyl(0.22, 0.08, (0, 0, 0), verts=8)
    zcyl(0.12, 5.42, (0, 0, 0.08), verts=8, r2=0.085)
    zcyl(0.1, 0.06, (0, 0, 5.5), verts=8, r2=0.05)
    zbox((0.24, 0.16, 0.36), (0, 0.13, 1.0))  # push-button / control box
    zbox((0.08, 0.02, 0.08), (0, 0.22, 1.18), kind="g")
    # Arm along +X with a brace.
    zcyl(0.11, 0.18, (0, 0, 5.15), verts=8)
    rod((0, 0, 5.25), (3.0, 0, 5.3), 0.06, 8)
    zcyl(0.065, 0.02, (3.0, 0, 5.29), verts=8)
    rod((0.05, 0, 4.6), (1.3, 0, 5.24), 0.03, 6)
    # Signal head hanging under the arm end, lamps facing +Y.
    hx = 2.65
    rod((hx, 0, 5.3), (hx, 0, 5.14), 0.025, 6)
    zbox((0.36, 0.28, 0.96), (hx, 0, 4.18))
    zbox((0.58, 0.03, 1.16), (hx, -0.15, 4.08))
    for i, z in enumerate((4.98, 4.66, 4.34)):
        cyl(0.11, 0.03, (hx, 0.15, z), rot=(90, 0, 0), verts=10, kind="g" if i == 1 else "b")
        box((0.3, 0.2, 0.02), (hx, 0.24, z + 0.14), rot=(-12, 0, 0))
        for sx in (-1, 1):
            box((0.02, 0.18, 0.14), (hx + sx * 0.14, 0.23, z + 0.07))
    zcyl(0.1, 5.5, (0, 0, 0), verts=8, kind="c")


def build_utility_box():
    W, D, H = 0.8, 0.4, 1.1
    zbox((W - 0.08, D - 0.06, 0.08), (0, 0, 0))
    zbox((W, D, H), (0, 0, 0.08))
    zbox((W + 0.06, D + 0.06, 0.04), (0, 0, 0.08 + H))
    zbox((W - 0.04, D - 0.02, 0.03), (0, 0, 0.12 + H))
    for sx in (-1, 1):
        x = sx * 0.195
        zbox((0.37, 0.015, 1.0), (x, D / 2 + 0.007, 0.13))
        for z0 in (0.2, 0.85):
            for k in range(4):
                box((0.26, 0.012, 0.025), (x, D / 2 + 0.02, z0 + k * 0.045), rot=(35, 0, 0))
        zbox((0.025, 0.035, 0.12), (sx * 0.04, D / 2 + 0.02, 0.6))
    prism([(-0.06, -0.05), (0.06, -0.05), (0.0, 0.055)], 0.01, loc=(-0.2, D / 2 + 0.02, 0.65))
    zbox((0.03, 0.012, 0.03), (0.3, D / 2 + 0.02, 1.08), kind="g")
    zbox((0.03, 0.012, 0.03), (0.24, D / 2 + 0.02, 1.08))
    zbox((W, D, 1.22), (0, 0, 0), kind="c")


def build_steam_vent():
    g = zbox((0.8, 0.8, 0.05), (0, 0, 0))
    for k in range(6):
        cut(g, cutter((0.6, 0.055, 0.08), (0, -0.25 + k * 0.1, 0.05)))
    zbox((0.04, 0.6, 0.03), (0, 0, 0.0))
    no_collision()


def build_laundry_line():
    """Sagging line between two walls. Origin at the line's centre: the midpoint of its two
    attachment points (walls at +-X); everything hangs below."""
    span, sag = 6.0, 0.4

    def zf(x):
        t = (x + span / 2) / span
        return -sag * 4 * t * (1 - t)

    pts = [(-span / 2 + span * k / 16, 0, zf(-span / 2 + span * k / 16)) for k in range(17)]
    for a, b in zip(pts, pts[1:]):
        rod(a, b, 0.008, 4)
    for s in (-1, 1):
        zbox((0.02, 0.08, 0.1), (s * (span / 2 - 0.01), 0, -0.05))
        rod((s * (span / 2 - 0.02), 0, 0), (s * (span / 2 - 0.08), 0, 0), 0.01, 4)
    shirt = [(-0.1, 0), (-0.25, -0.03), (-0.34, -0.18), (-0.25, -0.25), (-0.19, -0.18), (-0.2, -0.62),
             (0.2, -0.62), (0.19, -0.18), (0.25, -0.25), (0.34, -0.18), (0.25, -0.03), (0.1, 0), (0, -0.07)]
    towel = [(-0.24, 0), (0.24, 0), (0.25, -0.72), (-0.23, -0.7)]
    pants = [(-0.18, 0), (0.18, 0), (0.21, -0.78), (0.05, -0.78), (0.0, -0.22), (-0.05, -0.78), (-0.21, -0.78)]
    small = [(-0.16, 0), (0.16, 0), (0.15, -0.36), (-0.16, -0.35)]
    hang = [(-2.2, shirt), (-1.35, towel), (-0.5, pants), (0.35, shirt), (1.15, small), (1.95, shirt)]
    for i, (x, shape) in enumerate(hang):
        z = zf(x)
        slope = (zf(x + 0.01) - zf(x - 0.01)) / 0.02
        m = (Matrix.Translation((x, 0.012 * (1 if i % 2 else -1), z - 0.005))
             @ Matrix.Rotation(math.radians(R.uniform(-6, 6)), 4, "Z")
             @ Matrix.Rotation(-math.atan(slope), 4, "Y"))
        flat = [tuple(m @ Vector((u, 0, v))) for u, v in shape]
        sheet(flat, 0.012)
        hw = max(u for u, _ in shape) * 0.8
        for u in (-hw, hw):
            p = m @ Vector((u, 0, 0.0))
            box((0.015, 0.03, 0.06), tuple(p))
    no_collision()


def build_manhole():
    zcyl(0.4, 0.03, (0, 0, 0), verts=12)
    ring = zcyl(0.34, 0.012, (0, 0, 0.03), verts=12)
    cut(ring, zcyl(0.31, 0.05, (0, 0, 0.01), verts=12, kind=None))
    for k in range(-2, 3):
        c = k * 0.1
        hw = math.sqrt(0.27 ** 2 - c ** 2)
        zbox((2 * hw, 0.022, 0.01), (0, c, 0.03))
        zbox((0.022, 2 * hw, 0.01), (c, 0, 0.03), rot=(0, 0, 0))
    zcyl(0.05, 0.014, (0, 0, 0.03), verts=6)
    no_collision()


def build_tunnel_light():
    """Ceiling strip light. Origin at the top centre (mounting point); it hangs down -Z."""
    for x in (-0.6, 0.6):
        zbox((0.1, 0.1, 0.008), (x, 0, -0.008))
        rod((x, 0, -0.008), (x, 0, -0.03), 0.008, 4)
    zbox((1.6, 0.15, 0.05), (0, 0, -0.08))
    for s in (-1, 1):
        zbox((0.03, 0.15, 0.07), (s * 0.785, 0, -0.1))
        zbox((1.54, 0.015, 0.02), (0, s * 0.065, -0.1))
    cyl(0.025, 1.5, (0, 0, -0.085), rot=(0, 90, 0), verts=6, kind="g")
    no_collision()


def build_van():
    W, L = 1.96, 5.0
    prof = [(-2.5, 0.38), (2.45, 0.38), (2.5, 0.92), (2.35, 1.12), (1.75, 1.28), (1.2, 2.28), (1.0, 2.4), (-2.5, 2.4)]
    body = prism(prof, W, axis="X")
    for y in (-1.6, 1.7):
        cut(body, cyl(0.46, W + 0.2, (0, y, 0.4), rot=(0, 90, 0), verts=10, kind=None))
    # Wheels.
    for y in (-1.6, 1.7):
        for sx in (-1, 1):
            x = sx * (W / 2 - 0.13)
            cyl(0.38, 0.24, (x, y, 0.38), rot=(0, 90, 0), verts=10)
            cyl(0.2, 0.04, (x + sx * 0.12, y, 0.38), rot=(0, 90, 0), verts=8)
    # Bumpers, grille, headlights, tail lights.
    zbox((W + 0.04, 0.16, 0.24), (0, 2.5, 0.32))
    zbox((W + 0.04, 0.16, 0.22), (0, -2.52, 0.32))
    zbox((1.0, 0.03, 0.22), (0, 2.49, 0.66))
    for k in range(3):
        zbox((0.96, 0.02, 0.02), (0, 2.51, 0.69 + k * 0.06))
    for sx in (-1, 1):
        zbox((0.32, 0.03, 0.14), (sx * 0.72, 2.49, 0.72), kind="g")
        zbox((0.1, 0.03, 0.45), (sx * 0.9, -2.515, 0.75), kind="g")
        # Mirrors.
        bar((sx * W / 2, 1.55, 1.55), (sx * (W / 2 + 0.18), 1.6, 1.55), 0.03)
        zbox((0.05, 0.12, 0.24), (sx * (W / 2 + 0.2), 1.6, 1.43))
        # Cab side windows (proud panels so their outline reads).
        sheet([(sx * (W / 2 + 0.004), 1.0, 1.42), (sx * (W / 2 + 0.004), 1.68, 1.42),
               (sx * (W / 2 + 0.004), 1.28, 2.1), (sx * (W / 2 + 0.004), 1.0, 2.2)], 0.012)
        zbox((0.01, 0.03, 1.0), (sx * (W / 2 + 0.005), 0.95, 1.0))
    # Windscreen panel and roof rails.
    d = Vector((0, 1.2 - 1.75, 2.28 - 1.28)).normalized()
    nrm = Vector((0, -d.z, d.y)) * -1
    a, b = Vector((0, 1.73, 1.33)) + nrm * 0.01, Vector((0, 1.23, 2.24)) + nrm * 0.01
    sheet([tuple(a + Vector((-0.86, 0, 0))), tuple(a + Vector((0.86, 0, 0))),
           tuple(b + Vector((0.82, 0, 0))), tuple(b + Vector((-0.82, 0, 0)))], 0.012)
    for sx in (-0.7, 0.7):
        zbox((0.04, 3.3, 0.04), (sx, -0.8, 2.4))
    # Rear doors with handles and a split.
    for sx in (-1, 1):
        zbox((W / 2 - 0.07, 0.02, 1.8), (sx * (W / 4 + 0.005), -2.505, 0.5))
        zbox((0.03, 0.04, 0.16), (sx * 0.08, -2.53, 1.25))
        zbox((0.5, 0.012, 0.35), (sx * (W / 4 + 0.005), -2.517, 1.8))  # rear windows
    # Sliding side door on the right (+X), its rail and handle.
    zbox((0.02, 1.3, 1.82), (W / 2 + 0.006, 0.1, 0.52))
    zbox((0.02, 2.4, 0.03), (W / 2 + 0.01, -0.4, 1.55))
    zbox((0.04, 0.16, 0.04), (W / 2 + 0.025, 0.65, 1.25))
    zbox((0.02, 0.2, 0.06), (-W / 2 - 0.006, 1.0, 1.25))
    # Side marker strip.
    for sx in (-1, 1):
        zbox((0.01, 0.12, 0.04), (sx * (W / 2 + 0.006), -2.35, 0.95), kind="g")
    zbox((2.0, 3.8, 2.4), (0, -0.6, 0), kind="c")
    zbox((2.0, 1.2, 1.25), (0, 1.9, 0), kind="c")


# =================================================================================
# Shanty
# =================================================================================
def corr(w, h, ridges, loc, rot=(0, 0, 0), axis="Z", amp=None, thick=0.015, kind="b"):
    """Corrugated sheet `w` wide with `ridges` trapezoid ridges running `h` long, centred on `loc`.
    axis Z: upright sheet, ridges vertical, bulging toward +Y; axis Y: flat sheet, ridges along Y,
    bulging up. Rotate with `rot` for other facings. The flanks are steep enough (> 40 deg) for
    the edge filter to outline every ridge."""
    p = w / ridges
    a = amp if amp is not None else max(0.035, 0.11 * p)
    outer = []
    for k in range(ridges):
        x0 = -w / 2 + k * p
        for f, t in ((0.0, 0.0), (0.3, 0.0), (0.42, 1.0), (0.88, 1.0)):
            outer.append((x0 + f * p, t * a))
    outer.append((w / 2, 0.0))
    prof = outer + [(u, t - thick) for u, t in reversed(outer)]
    return prism(prof, h, loc=loc, axis=axis, rot=rot, kind=kind)


def framed_window(x, y, z, w, h, glow=True, face=1):
    """Window on a +Y (face=1) or -Y wall at plane y: frame bars, a cross mullion, a pane."""
    zbox((w - 0.04, 0.02, h - 0.04), (x, y + face * 0.01, z + 0.02), kind="g" if glow else "b")
    yy = y + face * 0.035
    for zz in (z, z + h):
        bar((x - w / 2 - 0.03, yy, zz), (x + w / 2 + 0.03, yy, zz), 0.05, 0.05, up=(0, 1, 0))
    for xx in (x - w / 2, x + w / 2):
        bar((xx, yy, z), (xx, yy, z + h), 0.05, 0.05, up=(0, 1, 0))
    bar((x, yy, z), (x, yy, z + h), 0.025, 0.04, up=(0, 1, 0))
    bar((x - w / 2, yy, z + h / 2), (x + w / 2, yy, z + h / 2), 0.025, 0.04, up=(0, 1, 0))


def plank_door(x, y, z, w=0.8, h=1.95):
    """Z-braced door on a +Y wall at plane y."""
    zbox((w, 0.04, h), (x, y + 0.02, z))
    for zz in (z + 0.25, z + h - 0.25):
        bar((x - w / 2 + 0.05, y + 0.05, zz), (x + w / 2 - 0.05, y + 0.05, zz), 0.1, 0.03, up=(0, 1, 0))
    bar((x - w / 2 + 0.08, y + 0.05, z + 0.3), (x + w / 2 - 0.08, y + 0.05, z + h - 0.3), 0.08, 0.03, up=(0, 1, 0))
    zbox((0.04, 0.04, 0.14), (x + w / 2 - 0.1, y + 0.07, z + 0.95))
    for xx in (x - w / 2 - 0.04, x + w / 2 + 0.04):
        zbox((0.07, 0.07, h + 0.05), (xx, y + 0.02, z))
    zbox((w + 0.15, 0.07, 0.07), (x, y + 0.02, z + h + 0.05))


def ladder(a, b, n, width=0.42, r=0.025):
    """Two rails from a to b (bottom to top points of the ladder's centre line), n rungs."""
    a, b = Vector(a), Vector(b)
    side = Vector((width / 2, 0, 0))
    for s in (-1, 1):
        bar(a + side * s, b + side * s, 0.05, 0.035, up=(0, 1, 0))
    for k in range(n):
        p = a.lerp(b, (k + 0.6) / (n + 0.2))
        rod(p - side, p + side, r, 4)


def build_shanty_shack():
    """One-room shack. Front (door, window) faces +Y; the roof slopes down to the back."""
    W, D, HF, HB = 2.9, 2.4, 2.45, 2.15
    prism([(-D / 2, 0), (D / 2, 0), (D / 2, HF), (-D / 2, HB)], W, axis="X")
    fy = D / 2 + 0.005
    # Front: corrugated sheet right of the door, plain strips left of and over it.
    corr(1.8, 2.3, 4, (0.55, fy, 0.08 + 1.15))
    zbox((0.3, 0.02, 2.3), (-1.3, fy + 0.01, 0.08))
    zbox((0.8, 0.02, 0.3), (-0.75, fy + 0.01, 2.08))
    plank_door(-0.75, fy, 0.06)
    framed_window(0.62, fy + 0.07, 1.22, 0.56, 0.42)
    zbox((0.75, 0.3, 0.03), (0.62, fy + 0.15, 1.78), rot=(-12, 0, 0))  # tin hood over the window
    # Sides and back.
    for s in (-1, 1):
        corr(2.3, 2.0, 5, (s * (W / 2 + 0.005), 0, 0.08 + 1.0), rot=(0, 0, -90 * s))
    corr(2.8, 2.0, 6, (0, -D / 2 - 0.005, 0.08 + 1.0), rot=(0, 0, 180))
    # Mono-pitch corrugated roof with overhang, held down by a tyre and a block.
    pitch = math.degrees(math.atan2(HF - HB, D))
    corr(3.2, 2.85, 7, (0, 0, (HF + HB) / 2 + 0.035), rot=(pitch, 0, 0), axis="Y", thick=0.02)
    zcyl(0.28, 0.12, (-0.8, -0.3, 2.31), verts=8, spin=11)
    zbox((0.4, 0.2, 0.18), (0.3, 0.6, 2.4), rot=(6.6, 0, 18))
    # Stovepipe with a cone hat.
    zcyl(0.07, 0.5, (0.95, -0.45, 2.2), verts=6)
    zcyl(0.1, 0.06, (0.95, -0.45, 2.28), verts=6)
    for k in range(3):
        a = 2 * math.pi * k / 3
        rod((0.95 + 0.06 * math.cos(a), -0.45 + 0.06 * math.sin(a), 2.7),
            (0.95 + 0.06 * math.cos(a), -0.45 + 0.06 * math.sin(a), 2.76), 0.008, 4)
    zcyl(0.16, 0.1, (0.95, -0.45, 2.76), verts=6, r2=0.02)
    # Pallet step at the door.
    zbox((0.95, 0.45, 0.04), (-0.75, fy + 0.3, 0.0))
    zbox((0.95, 0.45, 0.04), (-0.75, fy + 0.3, 0.1))
    for xx in (-1.15, -0.35):
        zbox((0.08, 0.45, 0.06), (xx, fy + 0.3, 0.04))
    zbox((W, D, HF), (0, 0, 0), kind="c")


def build_shack_stack():
    """Three mismatched shacks stacked up. Front (doors, balcony, ladder) faces +Y."""
    # Ground floor.
    zbox((4.0, 2.6, 2.6), (0, -0.3, 0))
    corr(2.5, 2.4, 3, (2.005, -0.3, 0.1 + 1.2), rot=(0, 0, -90))
    plank_door(-0.9, 1.0, 0.05)
    framed_window(0.9, 1.07, 1.2, 0.7, 0.5)
    # Deck over the ground floor: floor of the middle shack plus a balcony to the front.
    zbox((4.4, 3.0, 0.15), (0, 0.3, 2.6))
    for y in (1.3, 1.52, 1.74):
        zbox((4.35, 0.18, 0.03), (0, y, 2.75))
    bar((-2.2, 1.72, 2.52), (2.2, 1.72, 2.52), 0.12, 0.14, up=(0, 1, 0))
    for x in (-2.1, 0.0, 2.1):
        zbox((0.1, 0.1, 2.45), (x, 1.72, 0))
    # Rail (open at the left end where the ladder arrives).
    for x in (-1.6, -0.2, 1.0, 2.15):
        zbox((0.06, 0.06, 1.0), (x, 1.78, 2.75))
    for z in (3.25, 3.75):
        bar((-1.6, 1.78, z), (2.15, 1.78, z), 0.06, 0.05, up=(0, 1, 0))
    bar((2.15, 1.78, 3.75), (2.15, 1.25, 3.75), 0.06, 0.05)
    ladder((-1.95, 1.98, 0.0), (-1.95, 1.84, 3.6), 8)
    # Middle shack, set back right and overhanging the ground floor's right side.
    zbox((3.2, 2.4, 2.3), (0.5, 0.0, 2.75))
    corr(3.2, 2.2, 5, (0.5, 1.205, 2.8 + 1.1))
    plank_door(-0.45, 1.27, 2.78, h=1.9)
    framed_window(1.25, 1.33, 3.7, 0.6, 0.45)
    corr(3.5, 2.7, 5, (0.5, 0.0, 5.12), rot=(4, 0, 0), axis="Y", thick=0.02)
    ladder((1.85, 1.62, 2.78), (1.85, 1.42, 5.6), 5, width=0.36)
    # Top shack, shifted left and overhanging the back on struts.
    zbox((2.6, 2.4, 0.12), (-0.8, -0.6, 5.2))
    for x in (-1.9, 0.3):
        bar((x, -1.6, 5.2), (x, -1.15, 4.6), 0.07)
    zbox((2.4, 2.2, 2.1), (-0.8, -0.6, 5.32))
    zbox((1.0, 0.03, 1.6), (-0.2, 0.515, 5.4))  # patch panel
    framed_window(-1.35, 0.57, 6.1, 0.5, 0.4)
    corr(2.7, 2.5, 4, (-0.8, -0.6, 7.5), rot=(-5, 0, 0), axis="Y", thick=0.02)
    zcyl(0.06, 0.55, (-1.6, -1.2, 7.4), verts=6)
    zcyl(0.13, 0.06, (-1.6, -1.2, 7.95), verts=6, r2=0.02)
    # Collision: ground shack, deck, middle shack, top shack.
    zbox((4.0, 2.6, 2.6), (0, -0.3, 0), kind="c")
    zbox((4.4, 3.0, 0.18), (0, 0.3, 2.6), kind="c")
    zbox((3.2, 2.4, 2.4), (0.5, 0.0, 2.75), kind="c")
    zbox((2.6, 2.4, 2.35), (-0.8, -0.6, 5.2), kind="c")


def build_water_tank():
    """Rooftop water tank on a four-leg steel stand; the inlet pipe runs down the +X side."""
    for sx in (-1, 1):
        for sy in (-1, 1):
            bar((sx * 0.52, sy * 0.52, 0.0), (sx * 0.46, sy * 0.46, 1.0), 0.06)
            zbox((0.16, 0.16, 0.02), (sx * 0.52, sy * 0.52, 0.0))
    for z in (0.35, 0.98):
        k = 0.5 if z < 0.5 else 0.46
        for s in (-1, 1):
            bar((-k, s * k, z), (k, s * k, z), 0.05)
            bar((s * k, -k, z), (s * k, k, z), 0.05)
    for s in (-1, 1):
        bar((-0.49, s * 0.49, 0.38), (0.47, s * 0.47, 0.95), 0.03)
        bar((s * 0.49, 0.49, 0.38), (s * 0.47, -0.47, 0.95), 0.03)
    zbox((1.1, 1.1, 0.04), (0, 0, 1.0))
    lathe([(0.62, 1.04), (0.68, 1.12), (0.68, 1.45), (0.71, 1.5), (0.68, 1.55), (0.68, 1.85), (0.71, 1.9),
           (0.68, 1.95), (0.68, 2.1), (0.5, 2.2), (0.0, 2.24)], 10, spin=18)
    zcyl(0.2, 0.06, (0, 0, 2.21), verts=8)
    # Inlet over the shoulder and down the side; outlet and valve underneath.
    rod((0.3, 0.0, 2.2), (0.8, 0.0, 2.2), 0.035, 6)
    rod((0.8, 0.0, 2.2), (0.8, 0.0, 0.05), 0.035, 6)
    zcyl(0.05, 0.08, (0.8, 0.0, 2.16), verts=6)
    zbox((0.08, 0.08, 0.06), (0.8, 0.0, 0.0))
    for z in (0.5, 1.4):
        bar((0.5, 0.0, z), (0.8, 0.0, z), 0.03)
    rod((0.0, 0.0, 1.04), (0.0, 0.0, 0.7), 0.035, 6)
    rod((0.0, 0.0, 0.7), (0.0, 0.5, 0.7), 0.035, 6)
    zbox((0.1, 0.08, 0.1), (0.0, 0.3, 0.65))
    zbox((0.18, 0.02, 0.02), (0.0, 0.3, 0.76))
    zbox((1.2, 1.2, 2.25), (0, 0, 0), kind="c")


def build_satellite_dish():
    """Small dish on a stub mast; it looks toward +Y, tilted 30 deg up. Base plate at z 0."""
    zbox((0.3, 0.3, 0.02), (0, -0.1, 0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            zcyl(0.015, 0.02, (sx * 0.11, -0.1 + sy * 0.11, 0.02), verts=6)
    zcyl(0.03, 0.82, (0, -0.1, 0.02), verts=6)
    tilt = Matrix.Translation((0, -0.05, 0.86)) @ Matrix.Rotation(math.radians(-60), 4, "X")
    dish = lathe([(0.0, 0.0), (0.2, 0.02), (0.42, 0.11), (0.4, 0.125), (0.0, 0.025)], 8, spin=22.5)
    dish.matrix_world = tilt
    rod((0, -0.1, 0.84), tuple(tilt @ Vector((0, 0, 0.0))), 0.025, 6)
    zbox((0.1, 0.08, 0.1), (0, -0.1, 0.78))
    # Feed arm from the lower rim to the LNB at the focus.
    rim = tilt @ Vector((0, -0.4, 0.12))
    focus = tilt @ Vector((0, 0, 0.36))
    rod(tuple(rim), tuple(focus), 0.012, 4)
    box((0.06, 0.06, 0.1), tuple(focus), rot=(-60, 0, 0))
    cyl(0.035, 0.05, tuple(tilt @ Vector((0, 0, 0.3))), rot=(-60, 0, 0), verts=6, r2=0.025)
    no_collision()


def build_tarp_awning():
    """Market awning: four poles and a sagging tarp sloping down to the front (+Y), with a
    string of bulbs under the front edge."""
    X, Y, ZF, ZB = 1.7, 1.15, 2.1, 2.6
    for sx in (-1, 1):
        for sy, h in ((1, ZF), (-1, ZB)):
            rod((sx * X, sy * Y, 0.0), (sx * X, sy * Y, h + 0.04), 0.03, 6)
            zbox((0.14, 0.14, 0.03), (sx * X, sy * Y, 0.0))
    # Tarp: a 6 x 4 grid over x +-1.8, y +-1.3, sagging in the middle.
    nx, ny = 6, 4
    vs = []
    for j in range(ny + 1):
        v = j / ny
        for i in range(nx + 1):
            u = i / nx
            y = -1.3 + 2.6 * v
            z = ZB + (ZF - ZB) * v - 0.16 * math.sin(math.pi * u) * math.sin(math.pi * v) * (0.7 + 0.3 * (i % 2))
            vs.append((-1.8 + 3.6 * u, y, z + 0.02))
    faces = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i)
             for j in range(ny) for i in range(nx)]
    t = poly(vs, faces, name="Tarp")
    m = t.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = 0.02
    m.offset = 0.0
    apply_mods(t)
    # Front valance flap.
    sheet([(-1.8, 1.31, ZF + 0.02), (1.8, 1.31, ZF + 0.02), (1.8, 1.33, ZF - 0.2), (-1.8, 1.33, ZF - 0.2)], 0.015)
    # Ridge pole under the tarp, guy ropes at the back.
    rod((-X, -Y, ZB), (X, -Y, ZB), 0.02, 6)
    rod((-X, Y, ZF), (X, Y, ZF), 0.02, 6)
    for sx in (-1, 1):
        rod((sx * X, -Y, ZB - 0.05), (sx * (X + 0.05), -Y - 0.25, 0.0), 0.006, 4)
        zbox((0.05, 0.05, 0.08), (sx * (X + 0.05), -Y - 0.25, 0.0))
    # Bulb string sagging between the front poles.
    n = 5
    pts = []
    for k in range(n * 2 + 1):
        u = k / (n * 2)
        pts.append((-X + 2 * X * u, Y + 0.02, ZF - 0.12 - 0.18 * 4 * u * (1 - u)))
    for a, b in zip(pts, pts[1:]):
        rod(a, b, 0.006, 4)
    for k in range(n):
        x, y, z = pts[2 * k + 1]
        rod((x, y, z), (x, y, z - 0.06), 0.006, 4)
        zcyl(0.02, 0.03, (x, y, z - 0.09), verts=6)
        ico(0.05, (x, y, z - 0.14), scale=(1, 1, 1.25), kind="g", spin=(0, 0, 0))
    no_collision()


def build_corrugated_wall():
    """A run of mismatched, overlapping corrugated sheets nailed to posts behind (-Y).
    The ridged face is the front (+Y)."""
    for x, w, h, z0, y, tilt, r in ((-1.25, 1.5, 2.2, 0.05, 0.0, -1.5, 4), (0.05, 1.4, 2.35, 0.0, 0.03, 1.0, 4),
                                   (1.3, 1.5, 2.25, 0.1, 0.0, -0.8, 4)):
        corr(w, h, r, (x, y, z0 + h / 2), rot=(0, tilt, 0))
    for x in (-1.9, -0.6, 0.65, 1.95):
        zbox((0.08, 0.08, 2.4), (x, -0.06, 0.0))
    for z in (0.35, 1.95):
        bar((-1.95, -0.06, z), (1.98, -0.06, z), 0.05, 0.08, up=(0, 1, 0))
    zbox((4.0, 0.2, 2.4), (0, -0.02, 0), kind="c")



# =================================================================================
# Complex 2 (the prologue rework, spec 09): lobby, security, server hall, executive level
# =================================================================================
def build_grand_desk():
    """The lobby's hero reception counter: a 7 m faceted arc (visitors on the convex +Y
    side), a raised transaction ledge with a glow band, a glowing seal panel in front,
    staff work surface and monitors behind."""
    n, R0, R1, span = 7, 6.0, 6.85, 64.0
    segs = []
    for k in range(n):
        a0 = math.radians(-span / 2 + span * k / n)
        a1 = math.radians(-span / 2 + span * (k + 1) / n)
        segs.append((a0, a1))
    cy = -R0  # arc centre behind the desk, so the arc bulges toward +Y
    for a0, a1 in segs:
        def pt(r, a):
            return (r * math.sin(a), cy + r * math.cos(a))
        o0, o1, i0, i1 = pt(R1, a0), pt(R1, a1), pt(R0, a0), pt(R0, a1)
        # Body: front face leans out slightly at the top (a counter).
        vs = [(o0[0], o0[1], 0.0), (o1[0], o1[1], 0.0), (i1[0], i1[1], 0.0), (i0[0], i0[1], 0.0)]
        top = [(o0[0] * 1.012, o0[1] + 0.06, 1.05), (o1[0] * 1.012, o1[1] + 0.06, 1.05), (i1[0], i1[1], 1.05),
               (i0[0], i0[1], 1.05)]
        poly(vs + top, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        # Ledge on top and its glow band, a kick plinth glow.
        lo0, lo1 = pt(R1 + 0.12, a0), pt(R1 + 0.12, a1)
        li0, li1 = pt(R0 + 0.25, a0), pt(R0 + 0.25, a1)
        ledge = [(lo0[0], lo0[1], 1.05), (lo1[0], lo1[1], 1.05), (li1[0], li1[1], 1.05), (li0[0], li0[1], 1.05)]
        ledge_t = [(x, y, 1.13) for x, y, _ in ledge]
        poly(ledge + ledge_t, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        g0, g1 = pt(R1 + 0.08, a0), pt(R1 + 0.08, a1)
        bar((g0[0], g0[1] + 0.02, 0.98), (g1[0], g1[1] + 0.02, 0.98), 0.03, 0.03, kind="g")
        k0, k1 = pt(R1 - 0.02, a0), pt(R1 - 0.02, a1)
        bar((k0[0], k0[1] + 0.03, 0.05), (k1[0], k1[1] + 0.03, 0.05), 0.025, 0.025, kind="g")
        # Vertical fins on the front face at each segment joint.
        f0 = pt(R1 + 0.03, a0)
        bar((f0[0], f0[1], 0.1), (f0[0] * 1.012, f0[1] + 0.06, 0.95), 0.05, 0.04)
    f1 = pt(R1 + 0.03, segs[-1][1])
    bar((f1[0], f1[1], 0.1), (f1[0] * 1.012, f1[1] + 0.06, 0.95), 0.05, 0.04)
    # Seal panel on the front centre: a diamond in a ring of glowing blades.
    yc = cy + R1 + 0.08
    box((0.36, 0.02, 0.36), (0, yc + 0.03, 0.55), rot=(0, 45, 0), kind="g")
    for k in range(8):
        a = math.radians(k * 45)
        box((0.26, 0.015, 0.03), (0.42 * math.cos(a), yc + 0.03, 0.55 + 0.42 * math.sin(a)),
            rot=(0, -(k * 45 + 90 + 22.5), 0), kind="g")
    # Staff side: work surface, monitors facing -Y, a phone, the alarm button housing.
    for a0, a1 in segs[1:-1]:
        am = (a0 + a1) / 2
        x, y = R0 * math.sin(am) * 0.985, cy + R0 * math.cos(am) - 0.4
        zbox((1.1, 0.7, 0.04), (x, y, 0.74), rot=(0, 0, -math.degrees(am)))
    for am in (-0.32, -0.1, 0.12, 0.3):
        x, y = (R0 - 0.5) * math.sin(am), cy + (R0 - 0.5) * math.cos(am)
        zbox((0.2, 0.14, 0.012), (x, y, 0.78))
        zbox((0.04, 0.03, 0.26), (x, y + 0.02, 0.78))
        box((0.56, 0.03, 0.34), (x, y - 0.01, 1.12), rot=(-8, 0, -math.degrees(am)))
        box((0.51, 0.008, 0.29), (x, y - 0.03, 1.12), rot=(-8, 0, -math.degrees(am)), kind="g")
    zbox((0.22, 0.16, 0.06), (0.9, cy + R0 - 0.25, 0.78))
    zbox((0.1, 0.1, 0.03), (-0.5, cy + R0 - 0.2, 1.05))  # the alarm button box under the ledge
    for a0, a1 in segs:  # one collision slab per segment, following the arc
        am = (a0 + a1) / 2
        rm = (R0 + R1 + 0.12) / 2
        chord = 2 * (R1 + 0.12) * math.sin((a1 - a0) / 2) + 0.05
        zbox((chord, R1 + 0.12 - R0, 1.13), (rm * math.sin(am), cy + rm * math.cos(am), 0),
             rot=(0, 0, -math.degrees(am)), kind="c")


def build_security_scanner():
    """Walk-through body scanner: two posts with glowing sensor strips, a lit header."""
    W, H = 1.0, 2.25
    for sx in (-1, 1):
        x = sx * (W / 2 + 0.12)
        zbox((0.22, 0.7, H), (x, 0, 0))
        zbox((0.02, 0.5, H - 0.4), (x - sx * 0.115, 0, 0.2), kind="g")
        zbox((0.26, 0.74, 0.06), (x, 0, 0))
    zbox((W + 0.5, 0.74, 0.3), (0, 0, H))
    zbox((W, 0.02, 0.08), (0, 0.38, H + 0.1), kind="g")
    zbox((0.3, 0.05, 0.12), (0.45, 0.38, H + 0.09))
    for sx in (-1, 1):
        zbox((0.24, 0.72, H + 0.3), (sx * (W / 2 + 0.12), 0, 0), kind="c")


def build_turnstile():
    """Waist-high speed gate: a cabinet with a glowing top strip and a glass flap."""
    zbox((0.24, 1.4, 1.0), (0, 0, 0))
    zbox((0.26, 1.42, 0.04), (0, 0, 1.0))
    zbox((0.03, 1.2, 0.02), (0, 0, 1.04), kind="g")
    zbox((0.12, 0.12, 0.02), (0, 0.6, 1.04), kind="g")
    box((0.5, 0.02, 0.55), (0.37, 0.0, 0.62))
    for z in (0.3, 0.7):
        zbox((0.25, 0.01, 0.02), (0, 0.711, z))
    zbox((0.26, 1.42, 1.04), (0, 0, 0), kind="c")


def build_monitor_wall():
    """A 3 x 2 bank of security screens on a frame (stands on the floor, faces +Y)."""
    W, H = 0.9, 0.52
    for c in range(3):
        for r in range(2):
            x = (c - 1) * (W + 0.04)
            z = 1.0 + r * (H + 0.04)
            zbox((W, 0.06, H), (x, 0, z))
            zbox((W - 0.05, 0.01, H - 0.05), (x, 0.033, z + 0.025), kind="g")
    for x in (-1.4, 1.4):
        zbox((0.06, 0.12, 2.15), (x, -0.02, 0))
    zbox((2.9, 0.12, 0.06), (0, -0.02, 0.96))
    zbox((2.9, 0.12, 0.06), (0, -0.02, 2.12))
    zbox((2.9, 0.15, 2.2), (0, -0.02, 0), kind="c")


def build_linear_pendant():
    """A long suspended light bar on two cables (hangs from its origin)."""
    L, drop = 2.4, 0.9
    for x in (-0.9, 0.9):
        zbox((0.1, 0.1, 0.02), (x, 0, -0.02))
        rod((x, 0, -0.02), (x, 0, -drop), 0.004, 4)
    zbox((L, 0.12, 0.07), (0, 0, -drop - 0.07))
    zbox((L - 0.06, 0.08, 0.012), (0, 0, -drop - 0.082), kind="g")
    zbox((L - 0.2, 0.02, 0.01), (0, 0, -drop + 0.0), kind="g")
    no_collision()


def build_exec_desk():
    """The target's desk: a heavy slab top on a modesty block, gold trim glow, leather pad,
    a lamp, a monitor and a desk phone (the visitor side is +Y)."""
    zbox((2.6, 1.1, 0.07), (0, 0, 0.72))
    zbox((2.66, 1.16, 0.015), (0, 0, 0.705))
    zbox((2.4, 0.08, 0.66), (0, 0.42, 0.04))
    for sx in (-1, 1):
        zbox((0.5, 0.95, 0.68), (sx * 1.0, 0.0, 0.04))
        for z in (0.2, 0.42):
            zbox((0.4, 0.015, 0.012), (sx * 1.0, -0.48, z))
    zbox((2.5, 0.02, 0.025), (0, 0.565, 0.7), kind="g")
    zbox((2.5, 0.02, 0.02), (0, 0.48, 0.06), kind="g")
    zbox((0.8, 0.5, 0.008), (0, -0.15, 0.79))
    zcyl(0.08, 0.02, (-1.05, -0.25, 0.79), verts=8)
    rod((-1.05, -0.25, 0.81), (-0.95, -0.2, 1.15), 0.01, 4)
    cyl(0.12, 0.12, (-0.93, -0.18, 1.12), verts=8, r2=0.05, kind="g")
    monitor(0.75, -0.3, 0.79, facing=-1, w=0.62, h=0.38)
    zbox((0.2, 0.16, 0.05), (0.35, 0.15, 0.79))
    zbox((2.6, 1.1, 0.8), (0, 0, 0), kind="c")


def build_exec_chair():
    """High-backed executive chair (sits facing +Y)."""
    for k in range(5):
        a = math.radians(90 + k * 72)
        p = (0.33 * math.cos(a), 0.33 * math.sin(a))
        bar((0, 0, 0.1), (p[0], p[1], 0.07), 0.05, 0.04)
        zcyl(0.03, 0.05, (p[0], p[1], 0.0), verts=6)
    zcyl(0.035, 0.36, (0, 0, 0.1), verts=6)
    zbox((0.6, 0.56, 0.12), (0, 0.02, 0.45))
    box((0.6, 0.12, 0.95), (0, -0.3, 1.02), rot=(-10, 0, 0))
    box((0.5, 0.13, 0.18), (0, -0.37, 1.5), rot=(-10, 0, 0))
    for sx in (-0.33, 0.33):
        zbox((0.08, 0.5, 0.06), (sx, 0.0, 0.68))
        bar((sx, 0.05, 0.5), (sx, 0.05, 0.68), 0.04)
    zbox((0.7, 0.7, 1.55), (0, 0, 0), kind="c")


def build_bookshelf():
    """2.4 m shelving: five shelves of books in uneven runs, a few objects and a lit strip."""
    W, D, H = 2.4, 0.4, 2.6
    for x in (-W / 2, 0, W / 2):
        zbox((0.04, D, H), (x, 0, 0))
    zbox((W + 0.04, 0.02, H), (0, -D / 2, 0))
    for k in range(6):
        zbox((W, D, 0.03), (0, 0, 0.04 + k * 0.5))
    for k in range(5):
        z = 0.07 + k * 0.5
        for half in (-1, 1):
            x = half * 0.02 + (-W / 2 + 0.04 if half < 0 else 0.04)
            end = x + W / 2 - 0.08
            while x < end - 0.05:
                w = R.uniform(0.025, 0.05)
                h = R.uniform(0.26, 0.4)
                if R.random() < 0.12:
                    x += 0.12
                    continue
                lean = R.uniform(-4, 4) if R.random() < 0.15 else 0
                zbox((w, D - 0.1, h), (x + w / 2, 0.02, z), rot=(0, lean, 0))
                x += w + 0.004
        zbox((W - 0.1, 0.01, 0.01), (0, D / 2 - 0.02, z + 0.42), kind="g")
    zbox((W + 0.04, D, H), (0, 0, 0), kind="c")


def build_lobby_sculpture():
    """An abstract civic sculpture: a twisted faceted column on a plinth with a glowing core."""
    zcyl(1.0, 0.35, (0, 0, 0), verts=8, spin=22.5)
    zcyl(0.9, 0.06, (0, 0, 0.35), verts=8, spin=22.5, kind="g")
    lathe([(0.55, 0.4), (0.42, 1.4), (0.5, 2.4), (0.3, 3.5), (0.42, 4.3), (0.0, 5.0)], 5, twist=1.0)
    for k in range(5):
        a = math.radians(k * 72 + 36)
        rod((0.62 * math.cos(a), 0.62 * math.sin(a), 0.45), (0.2 * math.cos(a + 1.2), 0.2 * math.sin(a + 1.2), 4.6),
            0.012, 4, kind="g")
    zcyl(1.0, 0.45, (0, 0, 0), verts=8, kind="c")


def build_crac_unit():
    """Server-hall cooling unit (CRAC): a tall cabinet with grilles, a status panel."""
    zbox((1.8, 0.9, 2.1), (0, 0, 0))
    for k in range(3):
        x = -0.6 + k * 0.6
        for z in range(10):
            zbox((0.5, 0.02, 0.02), (x, 0.455, 0.25 + z * 0.16))
    zbox((0.3, 0.02, 0.16), (0.65, 0.46, 1.85), kind="g")
    zbox((1.84, 0.94, 0.06), (0, 0, 2.1))
    zbox((1.8, 0.9, 2.16), (0, 0, 0), kind="c")


def build_conference_table():
    """A long boat-shaped conference table with a glowing inlay and cable ports."""
    L, W = 4.8, 1.4
    pts = []
    for k in range(12):
        a = math.radians(k * 30)
        pts.append((L / 2 * math.cos(a) * (1 if abs(math.cos(a)) > 0.5 else 1), W / 2 * math.sin(a) * 0.9))
    prism([(x, y) for x, y in pts], 0.06, loc=(0, 0, 0.72), axis="Z")
    for x in (-1.3, 1.3):
        zbox((0.5, 0.5, 0.7), (x, 0, 0.02))
        zbox((0.7, 0.7, 0.02), (x, 0, 0))
    zbox((L - 1.2, 0.04, 0.008), (0, 0, 0.75), kind="g")
    for x in (-1.2, 0.0, 1.2):
        zbox((0.14, 0.08, 0.01), (x, 0.0, 0.752))
    zbox((L, W, 0.78), (0, 0, 0), kind="c")


def build_wall_display():
    """A big flat display (2.4 x 1.35) on a wall bracket; the screen glows. Faces +Y."""
    zbox((2.4, 0.06, 1.35), (0, 0, 0))
    zbox((2.3, 0.01, 1.25), (0, 0.033, 0.05), kind="g")
    zbox((0.4, 0.05, 0.3), (0, -0.05, 0.5))
    no_collision()


def build_kiosk():
    """Visitor info kiosk: a slanted screen on a tapered pedestal."""
    prism([(-0.25, 0.0), (0.25, 0.0), (0.18, 1.0), (-0.18, 1.0)], 0.35, axis="Y")
    box((0.55, 0.06, 0.42), (0, 0.05, 1.15), rot=(-35, 0, 0))
    box((0.48, 0.01, 0.35), (0, 0.09, 1.17), rot=(-35, 0, 0), kind="g")
    zbox((0.55, 0.5, 1.35), (0, 0, 0), kind="c")


def build_stanchion():
    """Queue post with a retractable belt toward +X (1.6 m)."""
    zcyl(0.17, 0.03, (0, 0, 0), verts=8)
    zcyl(0.03, 0.95, (0, 0, 0.03), verts=6)
    zcyl(0.04, 0.05, (0, 0, 0.98), verts=6)
    zbox((1.6, 0.01, 0.05), (0.8, 0, 0.88))
    zcyl(0.17, 1.0, (0, 0, 0), verts=8, kind="c")

def build_server_rack_lite():
    """A cheaper server rack for halls with a hundred of them (spec 09): the same outline as
    server_rack, but six blade units with two LEDs each and no side vents (about a third of
    the edge lines)."""
    W, D, H = 0.6, 1.07, 2.0
    rack = zbox((W, D, H), (0, 0, 0.04))
    cut(rack, cutter((W - 0.08, 0.08, H - 0.18), (0, D / 2, 0.04 + H / 2)))
    for x in (-0.25, 0.25):
        for y in (-0.45, 0.45):
            zcyl(0.03, 0.04, (x, y, 0), verts=4)
    for k in range(6):
        z = 0.2 + k * 0.29
        zbox((W - 0.1, 0.03, 0.24), (0, D / 2 - 0.04, z))
        for j in range(2):
            zbox((0.03, 0.006, 0.02), (-0.2 + j * 0.06, D / 2 - 0.022, z + 0.12), kind="g")
    zbox((W, D, H + 0.04), (0, 0, 0), kind="c")



# =================================================================================
# Plaza (spec 23 / 23a): the formal square in front of the Zenith
# =================================================================================
def build_limo():
    """A stretch limousine, 7.2 m, facing +Y: long low body, six doors, chrome trims."""
    W, L = 1.92, 7.2
    h = L / 2
    prof = [(-h, 0.3), (h - 0.05, 0.3), (h, 0.62), (h - 0.2, 0.78), (h - 1.25, 0.86), (h - 1.85, 1.36),
            (-h + 1.15, 1.38), (-h + 0.55, 0.98), (-h, 0.86)]
    body = prism(prof, W, axis="X")
    for y in (h - 1.15, -h + 1.1):
        cut(body, cyl(0.42, W + 0.2, (0, y, 0.36), rot=(0, 90, 0), verts=10, kind=None))
    for y in (h - 1.15, -h + 1.1):
        for sx in (-1, 1):
            x = sx * (W / 2 - 0.12)
            cyl(0.35, 0.22, (x, y, 0.35), rot=(0, 90, 0), verts=10)
            cyl(0.2, 0.03, (x + sx * 0.11, y, 0.35), rot=(0, 90, 0), verts=8)
    for sx in (-1, 1):
        # Side windows: a long dark strip of glass panels (proud, so they outline) with door pillars.
        for k in range(5):
            y0 = h - 2.0 - k * 1.02
            sheet([(sx * (W / 2 + 0.004), y0, 0.98), (sx * (W / 2 + 0.004), y0 - 0.9, 0.98),
                   (sx * (W / 2 + 0.004), y0 - 0.9, 1.3), (sx * (W / 2 + 0.004), y0, 1.3)], 0.01)
        zbox((0.02, L - 1.0, 0.03), (sx * (W / 2 + 0.01), -0.1, 0.9))       # chrome waist line
        zbox((0.015, L - 0.8, 0.02), (sx * (W / 2 + 0.012), 0.0, 0.48), kind="g")  # accent strip
        for k in range(5):
            zbox((0.02, 0.02, 0.5), (sx * (W / 2 + 0.008), h - 1.95 - k * 1.02, 0.4))  # door seams
        zbox((0.3, 0.03, 0.12), (sx * 0.68, h - 0.01, 0.62), kind="g")       # headlights
        zbox((0.3, 0.03, 0.1), (sx * 0.7, -h + 0.01, 0.72), kind="g")        # tail lights
        bar((sx * W / 2, h - 1.75, 1.0), (sx * (W / 2 + 0.16), h - 1.7, 1.0), 0.03)
        zbox((0.05, 0.1, 0.12), (sx * (W / 2 + 0.17), h - 1.7, 0.95))
    zbox((W + 0.04, 0.12, 0.2), (0, h + 0.02, 0.28))
    zbox((W + 0.04, 0.12, 0.2), (0, -h - 0.02, 0.28))
    zbox((0.9, 0.03, 0.22), (0, h + 0.005, 0.4))                             # grille
    for k in range(4):
        zbox((0.86, 0.02, 0.015), (0, h + 0.02, 0.43 + k * 0.05))
    zcyl(0.05, 0.08, (0, h - 0.35, 0.78), verts=6)                            # hood ornament
    zbox((1.2, 2.6, 0.03), (0, -0.3, 1.38))                                   # roof panel seam
    zbox((W, L - 1.0, 1.1), (0, 0, 0.3), kind="c")


def build_statue():
    """THE FOUNDER: a figure in a long coat on a stepped plinth, one arm out toward the city."""
    zbox((2.4, 2.4, 0.3), (0, 0, 0))
    zbox((2.0, 2.0, 1.5), (0, 0, 0.3))
    zbox((2.2, 2.2, 0.18), (0, 0, 1.8))
    zbox((1.2, 0.03, 0.34), (0, 1.01, 0.95), kind="g")                        # plaque
    zbox((2.02, 2.02, 0.03), (0, 0, 0.55), kind="g")                          # light band
    base = 1.98
    for sx in (-1, 1):
        zbox((0.24, 0.3, 0.12), (sx * 0.17, 0.05, base))                      # feet
        prism([(-0.13, 0.0), (0.13, 0.0), (0.11, 1.0), (-0.11, 1.0)], 0.24, loc=(sx * 0.17, 0, base + 0.1), axis="X")
    prism([(-0.62, 0.0), (0.62, 0.0), (0.36, 1.6), (-0.36, 1.6)], 0.5, loc=(0, 0, base + 0.55), axis="Y")  # coat
    prism([(-0.38, 0.0), (0.38, 0.0), (0.42, 0.5), (0.24, 0.62), (-0.24, 0.62), (-0.42, 0.5)], 0.42,
          loc=(0, 0, base + 2.05), axis="Y")                                  # shoulders
    zcyl(0.08, 0.14, (0, 0, base + 2.67), verts=6)
    ico(0.17, (0, 0.02, base + 2.95), scale=(1, 1.1, 1.25), spin=(0, 0, 0))
    bar((-0.4, 0, base + 2.5), (-0.5, 0.05, base + 1.7), 0.15)                # left arm down
    bar((0.4, 0, base + 2.55), (0.75, 0.75, base + 2.95), 0.14)               # right arm out
    ico(0.1, (0.82, 0.86, base + 3.0), spin=(0, 0, 0))
    zbox((2.4, 2.4, base + 3.2), (0, 0, 0), kind="c")


def build_fountain_tiers():
    """The fountain's centre piece: three tiered bowls on a column; glowing water sheets."""
    lathe([(2.4, 0.0), (2.4, 0.5), (2.2, 0.55), (0.0, 0.55)], 8, spin=22.5)
    lathe([(0.55, 0.55), (0.42, 1.2), (0.5, 1.5), (0.3, 1.6)], 8, spin=22.5)
    lathe([(0.3, 1.55), (1.5, 1.85), (1.55, 2.0), (0.0, 2.0)], 8, spin=22.5)
    lathe([(0.25, 2.0), (0.18, 2.7), (0.22, 2.85)], 8, spin=22.5)
    lathe([(0.2, 2.8), (0.85, 3.05), (0.88, 3.15), (0.0, 3.15)], 8, spin=22.5)
    lathe([(0.12, 3.15), (0.08, 3.75), (0.0, 4.1)], 6)
    # Water sheets falling off each bowl and the jets (solid light).
    lathe([(1.58, 1.98), (1.75, 1.2), (1.9, 0.6)], 8, spin=22.5, kind="g")
    lathe([(0.9, 3.13), (1.0, 2.6), (1.1, 2.05)], 8, spin=22.5, kind="g")
    zcyl(2.15, 0.02, (0, 0, 0.52), verts=8, kind="g")
    for k in range(8):
        a = math.radians(k * 45 + 22.5)
        rod((2.0 * math.cos(a), 2.0 * math.sin(a), 0.55), (1.2 * math.cos(a), 1.2 * math.sin(a), 1.4), 0.025, 4, kind="g")
    zcyl(2.4, 2.0, (0, 0, 0), verts=8, kind="c")


def build_news_kiosk():
    """A newsstand: a cabin with a front hatch, an awning, racks of glowing magazines, a roof sign."""
    W, D, H = 2.4, 1.7, 2.4
    cab = zbox((W, D, H), (0, 0, 0))
    cut(cab, cutter((W - 0.4, 0.5, 1.1), (0, D / 2, 1.45)))
    zbox((W + 0.1, D + 0.1, 0.12), (0, 0, H))
    box((W + 0.2, 0.9, 0.05), (0, D / 2 + 0.4, H - 0.15), rot=(-16, 0, 0))   # awning
    zbox((W - 0.3, 0.45, 0.06), (0, D / 2 + 0.05, 0.9))                       # counter
    for k in range(3):                                                        # racks on the sides
        for sx in (-1, 1):
            zbox((0.04, 1.2, 0.03), (sx * (W / 2 + 0.07), 0.0, 0.5 + k * 0.42))
            for j in range(4):
                box((0.02, 0.22, 0.3), (sx * (W / 2 + 0.06), -0.45 + j * 0.3, 0.68 + k * 0.42), rot=(0, sx * 12, 0),
                    kind="g" if (j + k) % 2 == 0 else "b")
    zbox((W - 0.2, 0.08, 0.5), (0, 0, H + 0.12))                              # roof sign
    zbox((W - 0.4, 0.1, 0.32), (0, 0, H + 0.21), kind="g")
    zbox((W, D, H + 0.6), (0, 0, 0), kind="c")


def build_guard_booth():
    """A checkpoint booth: a small cabin, glass on all sides above a kick panel, a roof light bar."""
    W, H = 1.8, 2.5
    zbox((W, W, 1.0), (0, 0, 0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            zbox((0.08, 0.08, H - 1.0), (sx * (W / 2 - 0.04), sy * (W / 2 - 0.04), 1.0))
    for k in range(4):                                                        # glass panes (proud sheets)
        a = math.radians(k * 90)
        nx, ny = math.cos(a), math.sin(a)
        tx, ty = -ny, nx
        c = (nx * (W / 2 - 0.02), ny * (W / 2 - 0.02))
        sheet([(c[0] - tx * 0.82, c[1] - ty * 0.82, 1.05), (c[0] + tx * 0.82, c[1] + ty * 0.82, 1.05),
               (c[0] + tx * 0.82, c[1] + ty * 0.82, H - 0.08), (c[0] - tx * 0.82, c[1] - ty * 0.82, H - 0.08)], 0.01)
    zbox((W + 0.6, W + 0.6, 0.16), (0, 0, H))
    zbox((W + 0.62, 0.04, 0.05), (0, W / 2 + 0.31, H + 0.06), kind="g")
    zbox((W + 0.62, 0.04, 0.05), (0, -W / 2 - 0.31, H + 0.06), kind="g")
    zbox((0.6, 0.3, 0.12), (0, 0, H + 0.16), kind="g")                       # beacon
    zbox((1.2, 0.4, 0.05), (0, W / 2 - 0.25, 1.0))                           # desk
    zbox((0.5, 0.03, 0.3), (0.2, W / 2 - 0.42, 1.05), rot=(0, 0, 0), kind="g")  # monitor
    zbox((W, W, H + 0.2), (0, 0, 0), kind="c")


def build_boom_barrier():
    """A two-post boom barrier (4.6 m): a striped arm resting on a fork post, warning lights."""
    zbox((0.5, 0.5, 1.15), (-2.3, 0, 0))
    zbox((0.56, 0.56, 0.06), (-2.3, 0, 1.15))
    zbox((0.2, 0.06, 0.12), (-2.3, 0.28, 0.9), kind="g")
    zcyl(0.06, 0.95, (2.3, 0, 0), verts=6)
    for sx in (-1, 1):
        bar((2.3, 0, 0.9), (2.3 + sx * 0.12, 0, 1.08), 0.03)
    arm_z = 1.02
    zbox((4.5, 0.08, 0.1), (0.0, 0, arm_z - 0.05))
    for k in range(5):
        zbox((0.4, 0.09, 0.08), (-1.8 + k * 0.9, 0, arm_z - 0.04), kind="g")
    zcyl(0.05, 0.06, (-2.3, 0, 1.21), verts=6, kind="g")
    zbox((4.9, 0.5, 1.15), (0, 0, 0), kind="c")


def build_bollard_light():
    """A low lit bollard: octagonal post, a glowing band under the cap."""
    zcyl(0.13, 0.75, (0, 0, 0), verts=8, r2=0.11)
    zcyl(0.115, 0.1, (0, 0, 0.75), verts=8, kind="g")
    zcyl(0.14, 0.06, (0, 0, 0.85), verts=8)
    zcyl(0.13, 0.91, (0, 0, 0), verts=8, kind="c")


def build_banner_pole():
    """A tall pole with a pair of vertical banners (one each side), glowing trims."""
    zcyl(0.22, 0.12, (0, 0, 0), verts=8)
    zcyl(0.08, 8.0, (0, 0, 0.12), verts=8, r2=0.06)
    zcyl(0.1, 0.12, (0, 0, 8.1), verts=8)
    for sx in (-1, 1):
        bar((0, 0, 7.6), (sx * 1.25, 0, 7.6), 0.05)
        bar((0, 0, 3.3), (sx * 1.25, 0, 3.3), 0.04)
        zbox((1.0, 0.03, 4.2), (sx * 0.7, 0, 3.35))
        zbox((1.0, 0.04, 0.05), (sx * 0.7, 0.0, 7.53), kind="g")
        zbox((0.04, 0.04, 4.1), (sx * 1.18, 0.0, 3.4), kind="g")
        zbox((0.5, 0.04, 0.5), (sx * 0.7, 0.0, 5.7), rot=(0, 45, 0), kind="g")  # emblem
    zbox((0.4, 0.4, 8.2), (0, 0, 0), kind="c")


def build_hedge_planter():
    """A long formal stone planter (3 x 0.9 m) with a clipped hedge."""
    zbox((3.0, 0.9, 0.55), (0, 0, 0))
    zbox((3.1, 1.0, 0.08), (0, 0, 0.55))
    zbox((2.85, 0.75, 0.45), (0, 0, 0.6))
    zbox((2.7, 0.62, 0.12), (0, 0, 1.05))
    zbox((2.92, 0.02, 0.03), (0, 0.5, 0.5), kind="g")
    zbox((2.92, 0.02, 0.03), (0, -0.5, 0.5), kind="g")
    zbox((3.1, 1.0, 1.17), (0, 0, 0), kind="c")


def build_revolving_door():
    """A hotel revolving door: a glass drum with a canopy disc, four wings, a glowing ring."""
    r = 1.35
    zcyl(r + 0.1, 0.05, (0, 0, 0), verts=12)
    zcyl(r + 0.15, 0.35, (0, 0, 2.6), verts=12)
    zcyl(r + 0.16, 0.04, (0, 0, 2.62), verts=12, kind="g")
    zcyl(0.08, 2.6, (0, 0, 0.05), verts=6)
    for k in range(4):
        a = math.radians(k * 90 + 20)
        zbox((0.04, r - 0.1, 2.45), (math.cos(a) * (r / 2), math.sin(a) * (r / 2), 0.08), rot=(0, 0, k * 90 + 20 + 90))
    for k in range(12):
        if k in (2, 3, 8, 9):  # the open quarters front and back
            continue
        a = math.radians(k * 30 + 15)
        zbox((0.05, 0.05, 2.55), (math.cos(a) * r, math.sin(a) * r, 0.05))
    zcyl(r + 0.15, 2.95, (0, 0, 0), verts=8, kind="c")


def build_valet_stand():
    """A valet podium with a lamp and a key board."""
    prism([(-0.3, 0.0), (0.3, 0.0), (0.24, 1.1), (-0.24, 1.1)], 0.45, axis="Y")
    box((0.62, 0.5, 0.05), (0, 0.04, 1.14), rot=(-12, 0, 0))
    zbox((0.4, 0.02, 0.3), (0, 0.23, 0.6), kind="g")
    zcyl(0.015, 0.35, (0.24, -0.1, 1.14), verts=4)
    box((0.14, 0.14, 0.08), (0.24, -0.02, 1.5), kind="g")
    zbox((0.62, 0.5, 1.2), (0, 0, 0), kind="c")


def build_street_clock():
    """A plaza clock on a fluted pole: four glowing faces."""
    zcyl(0.3, 0.3, (0, 0, 0), verts=8, r2=0.22)
    zcyl(0.1, 3.0, (0, 0, 0.3), verts=8, r2=0.08)
    zcyl(0.16, 0.1, (0, 0, 3.3), verts=8)
    zbox((0.75, 0.75, 0.75), (0, 0, 3.4))
    for k in range(4):
        a = math.radians(k * 90)
        nx, ny = math.cos(a), math.sin(a)
        zbox((0.6 if ny else 0.02, 0.02 if ny else 0.6, 0.6), (nx * 0.38, ny * 0.38, 3.475), kind="g")
        bar((nx * 0.39, ny * 0.39, 3.775), (nx * 0.395 + (-ny) * 0.0, ny * 0.395 + nx * 0.0, 3.98), 0.03)
    zcyl(0.42, 0.12, (0, 0, 4.15), verts=4, spin=45, r2=0.05)
    zcyl(0.3, 4.3, (0, 0, 0), verts=6, kind="c")

# =================================================================================
# Hotel 2 (the Zenith Hotel + Garett's penthouse, spec 23 / 23b)
# =================================================================================
def build_chandelier():
    """A tiered crystal chandelier (hangs from its origin): a canopy, a drop rod, three
    octagonal rings of glowing crystal drops getting smaller toward the bottom, a finial."""
    zcyl(0.22, 0.06, (0, 0, -0.06), verts=8, spin=22.5)
    rod((0, 0, -0.06), (0, 0, -0.75), 0.02, 6)
    for ring, (r, z, n) in enumerate(((1.15, -1.05, 16), (0.8, -1.35, 12), (0.45, -1.62, 8))):
        pts = []
        for k in range(8):
            a = math.radians(k * 45 + 22.5)
            pts.append((r * math.cos(a), r * math.sin(a), z))
        for a_, b_ in zip(pts, pts[1:] + pts[:1]):
            bar(a_, b_, 0.035, 0.05)
        for k in range(8):
            a = math.radians(k * 45 + 22.5)
            bar((0, 0, z + 0.32 + ring * 0.05), (r * 0.98 * math.cos(a), r * 0.98 * math.sin(a), z + 0.02), 0.018)
        for k in range(n):
            a = math.radians(k * 360 / n)
            x, y = r * math.cos(a), r * math.sin(a)
            box((0.045, 0.045, 0.2 + 0.08 * (k % 2)), (x, y, z - 0.14 - 0.04 * (k % 2)), rot=(0, 0, 45), kind="g")
        zcyl(r * 0.18, 0.04, (0, 0, z - 0.02), verts=8, kind="g")
    lathe([(0.0, -1.95), (0.1, -1.8), (0.14, -1.7), (0.0, -1.62)], 6)
    no_collision()


def build_round_table():
    """A banquet table dressed for a gala: a draped cloth (faceted frustum), six plates with
    glasses, a low centrepiece with a glowing candle."""
    lathe([(0.9, 0.0), (0.86, 0.05), (0.84, 0.74), (0.86, 0.76), (0.0, 0.76)], 10)
    for k in range(6):
        a = math.radians(k * 60 + 30)
        x, y = 0.62 * math.cos(a), 0.62 * math.sin(a)
        zcyl(0.13, 0.015, (x, y, 0.76), verts=8)
        zcyl(0.03, 0.12, (x * 0.8 + 0.12 * math.cos(a + 1.2), y * 0.8 + 0.12 * math.sin(a + 1.2), 0.76), verts=5,
             r2=0.04)
    zcyl(0.18, 0.05, (0, 0, 0.76), verts=8)
    lathe([(0.0, 0.81), (0.14, 0.86), (0.2, 0.98), (0.0, 1.0)], 6, spin=15)
    zcyl(0.025, 0.14, (0, 0, 0.98), verts=5, kind="g")
    zcyl(0.9, 0.77, (0, 0, 0), verts=10, kind="c")


def build_dining_chair():
    """A banquet chair (sits facing +Y): slim legs, a padded seat, a tall rounded back."""
    for x in (-0.2, 0.2):
        for y in (-0.2, 0.2):
            bar((x, y, 0.0), (x * 1.05, y * 1.05, 0.46), 0.035)
    zbox((0.48, 0.48, 0.07), (0, 0, 0.46))
    for x in (-0.2, 0.2):
        bar((x, -0.22, 0.5), (x * 0.95, -0.27, 1.02), 0.035)
    box((0.46, 0.06, 0.4), (0, -0.25, 0.8), rot=(-8, 0, 0))
    box((0.38, 0.05, 0.08), (0, -0.28, 1.04), rot=(-8, 0, 0))
    zbox((0.5, 0.5, 1.05), (0, 0, 0), kind="c")


def build_grand_piano():
    """A grand piano (keyboard toward +Y): curved case from a profile, the lid propped open on
    its stick, three legs, the keyboard and music desk, pedals."""
    prof = [(-0.75, 0.75), (0.75, 0.75), (0.75, -0.2), (0.6, -0.8), (0.3, -1.25), (0.0, -1.45), (-0.4, -1.5),
            (-0.7, -1.2), (-0.75, -0.6)]
    case = [(x, y) for x, y in prof]
    prism(case, 0.32, loc=(0, 0, 0.74), axis="Z")
    # The lid, hinged on the straight bass side (x = -0.75) and propped open 32 degrees.
    th = math.radians(32)
    sheet([(-0.75 + (x + 0.75) * math.cos(th), y, 0.9 + (x + 0.75) * math.sin(th)) for x, y in prof], 0.025)
    bar((0.55, -0.4, 0.9), (0.5, -0.4, 1.68), 0.02)
    zbox((1.5, 0.25, 0.1), (0, 0.85, 0.66))
    for k in range(13):
        zbox((0.1, 0.18, 0.025), (-0.66 + k * 0.11, 0.86, 0.76))
    for k in range(9):
        zbox((0.05, 0.1, 0.03), (-0.6 + k * 0.155, 0.82, 0.785))
    box((0.9, 0.03, 0.28), (0, 0.6, 1.05), rot=(-15, 0, 0))
    for x, y in ((-0.6, 0.6), (0.6, 0.6), (-0.1, -1.2)):
        zcyl(0.06, 0.66, (x, y, 0.08), verts=6, r2=0.05)
        zcyl(0.05, 0.08, (x, y, 0.0), verts=6)
    zbox((0.3, 0.08, 0.4), (0, 0.45, 0.25))
    for x in (-0.06, 0.0, 0.06):
        zbox((0.03, 0.12, 0.02), (x, 0.52, 0.06), kind="g")
    zbox((1.55, 2.3, 1.0), (0, -0.37, 0), kind="c")


def build_hotel_bed():
    """A king bed (foot toward +Y): base, mattress, a folded duvet, four pillows, a tall
    upholstered headboard with a glowing reading strip."""
    zbox((2.0, 2.15, 0.3), (0, 0, 0.05))
    for x in (-0.95, 0.95):
        for y in (-1.0, 1.0):
            zbox((0.06, 0.06, 0.05), (x, y, 0))
    zbox((1.94, 2.05, 0.25), (0, 0.02, 0.35))
    zbox((1.98, 1.4, 0.07), (0, 0.38, 0.58))
    box((1.98, 0.3, 0.1), (0, -0.3, 0.62), rot=(10, 0, 0))
    for x in (-0.6, -0.2, 0.2, 0.6):
        box((0.38, 0.22, 0.14), (x, -0.85, 0.68), rot=(-20, 0, 0))
    zbox((2.3, 0.12, 1.35), (0, -1.13, 0.0))
    for k in range(5):
        zbox((0.42, 0.04, 1.1), (-0.92 + k * 0.46, -1.06, 0.15))
    zbox((2.2, 0.03, 0.03), (0, -1.05, 1.32), kind="g")
    zbox((2.3, 2.35, 0.75), (0, -0.05, 0), kind="c")


def build_nightstand():
    """Bedside table with a drawer and a lamp (glowing shade)."""
    zbox((0.55, 0.45, 0.55), (0, 0, 0.0))
    zbox((0.47, 0.02, 0.18), (0, 0.23, 0.3))
    zbox((0.12, 0.02, 0.02), (0, 0.245, 0.38))
    zcyl(0.08, 0.03, (0.05, -0.02, 0.55), verts=6)
    zcyl(0.015, 0.3, (0.05, -0.02, 0.58), verts=4)
    zcyl(0.16, 0.2, (0.05, -0.02, 0.82), verts=6, r2=0.11, kind="g")
    zbox((0.55, 0.45, 0.6), (0, 0, 0), kind="c")


def build_floor_lamp():
    """A tall arc floor lamp: weighted base, a bent stem, a hanging glowing shade."""
    zcyl(0.22, 0.05, (0, 0, 0), verts=8)
    pts = [(0, 0, 0.05), (0, 0.0, 1.2), (0, 0.15, 1.8), (0, 0.5, 2.05), (0, 0.9, 2.0)]
    for a, b in zip(pts, pts[1:]):
        bar(a, b, 0.03)
    cyl(0.2, 0.22, (0, 0.9, 1.84), verts=8, r2=0.08, kind="g")
    zcyl(0.06, 2.0, (0, 0, 0), verts=6, kind="c")


def build_luggage_cart():
    """A brass bellhop cart: a carpeted deck on four castors, a hanging rail arch, two
    suitcases and a garment bag."""
    zbox((1.1, 0.65, 0.06), (0, 0, 0.2))
    for x in (-0.48, 0.48):
        for y in (-0.26, 0.26):
            zcyl(0.06, 0.08, (x, y, 0.0), verts=6)
            bar((x, y, 0.08), (x, y, 0.2), 0.03)
    for x in (-0.53, 0.53):
        bar((x, 0, 0.26), (x, 0, 1.8), 0.035)
    bar((-0.53, 0, 1.8), (0.53, 0, 1.8), 0.035)
    bar((-0.53, 0, 1.55), (0.53, 0, 1.55), 0.02)
    zbox((0.6, 0.25, 0.42), (-0.2, 0.1, 0.26), rot=(0, 0, 4))
    zbox((0.45, 0.2, 0.34), (0.25, -0.12, 0.26), rot=(0, 0, -8))
    zbox((0.1, 0.03, 0.03), (-0.2, 0.1, 0.7))
    box((0.4, 0.06, 1.0), (0.2, 0.0, 1.0), rot=(0, 0, 0))
    zbox((1.15, 0.7, 1.85), (0, 0, 0), kind="c")


def build_housekeeping_cart():
    """A housekeeping trolley: three shelves of folded towels and supplies, a linen bag on a
    frame at one end, a bin bag at the other."""
    for z in (0.15, 0.55, 0.95):
        zbox((1.2, 0.5, 0.03), (0, 0, z))
    for x in (-0.58, 0.58):
        for y in (-0.23, 0.23):
            bar((x, y, 0.08), (x, y, 1.0), 0.03)
            zcyl(0.05, 0.04, (x, y, 0.0), verts=6)
    for k in range(4):
        zbox((0.24, 0.32, 0.18), (-0.42 + k * 0.28, 0.0, 0.58))
        zbox((0.24, 0.32, 0.12), (-0.42 + k * 0.28, 0.0, 0.18))
    for k in range(3):
        zcyl(0.04, 0.16, (-0.3 + k * 0.12, 0.08, 0.98), verts=5)
    bar((0.62, -0.25, 1.0), (0.95, -0.25, 1.0), 0.025)
    bar((0.62, 0.25, 1.0), (0.95, 0.25, 1.0), 0.025)
    bar((0.95, -0.25, 1.0), (0.95, 0.25, 1.0), 0.025)
    zbox((0.3, 0.45, 0.75), (0.8, 0, 0.2), rot=(0, 0, 0))
    ico(0.24, (-0.78, 0.0, 0.32), jitter=0.15, scale=(1, 1, 1.2))
    zbox((1.6, 0.55, 1.05), (0.12, 0, 0), kind="c")


def build_lobby_fountain():
    """The Zenith's lobby fountain: an octagonal basin with a lip, a faceted pedestal rising
    through two tiers of bowls, glowing water sheets in each and a crown of jets."""
    lathe([(3.0, 0.0), (3.0, 0.55), (2.75, 0.62), (2.7, 0.15), (0.0, 0.15)], 8, spin=22.5)
    zcyl(2.68, 0.02, (0, 0, 0.42), verts=8, spin=22.5, kind="g")
    lathe([(0.6, 0.15), (0.45, 1.1), (0.32, 2.2), (0.24, 3.1), (0.0, 3.3)], 8, twist=1.0, spin=22.5)
    lathe([(0.35, 1.2), (1.6, 1.45), (1.75, 1.62), (1.5, 1.66), (0.38, 1.5)], 8, spin=22.5)
    zcyl(1.5, 0.02, (0, 0, 1.62), verts=8, spin=22.5, kind="g")
    lathe([(0.26, 2.3), (0.95, 2.48), (1.05, 2.6), (0.9, 2.63), (0.28, 2.5)], 8, spin=22.5)
    zcyl(0.88, 0.02, (0, 0, 2.6), verts=8, spin=22.5, kind="g")
    for k in range(8):
        a = math.radians(k * 45 + 22.5)
        bar((1.62 * math.cos(a), 1.62 * math.sin(a), 1.6), (2.3 * math.cos(a), 2.3 * math.sin(a), 0.45), 0.015,
            kind="g")
        bar((0.95 * math.cos(a), 0.95 * math.sin(a), 2.58), (1.5 * math.cos(a), 1.5 * math.sin(a), 1.66), 0.012,
            kind="g")
    for k in range(6):
        a = math.radians(k * 60)
        bar((0.1 * math.cos(a), 0.1 * math.sin(a), 3.2), (0.45 * math.cos(a), 0.45 * math.sin(a), 3.75), 0.012,
            kind="g")
    zcyl(3.0, 0.62, (0, 0, 0), verts=8, kind="c")


def build_sectional_sofa():
    """Garett's L-shaped sectional (the long side faces +Y): a low plinth, deep seat cushions,
    a back rail along the rear and the left return, loose cushions."""
    W, D = 3.4, 1.0
    zbox((W, D, 0.12), (0, 0, 0.0))
    zbox((1.0, 1.4, 0.12), (-W / 2 + 0.5, 1.2, 0.0))
    for k in range(3):
        zbox((W / 3 - 0.03, D - 0.25, 0.16), (-W / 2 + (k + 0.5) * W / 3, 0.1, 0.12))
    zbox((0.97, 1.37, 0.16), (-W / 2 + 0.5, 1.2, 0.12))
    zbox((W, 0.24, 0.5), (0, -D / 2 + 0.12, 0.12))
    zbox((0.24, 2.4, 0.5), (-W / 2 + 0.12, 0.7, 0.12))
    zbox((0.2, D, 0.42), (W / 2 - 0.1, 0, 0.12))
    for x, rz in ((-0.9, 8), (0.1, -6), (0.95, 12)):
        box((0.48, 0.16, 0.42), (x, -0.27, 0.48), rot=(-14, 0, rz))
    zbox((W, D, 0.62), (0, 0, 0), kind="c")
    zbox((1.0, 1.4, 0.62), (-W / 2 + 0.5, 1.2, 0), kind="c")


def build_locker_bank():
    """Five staff lockers (doors toward +Y) with vents, handles and a bench step."""
    W, D, H = 2.0, 0.5, 1.9
    zbox((W, D, H), (0, 0, 0))
    for k in range(5):
        x = -W / 2 + 0.2 + k * 0.4
        zbox((0.37, 0.02, 1.75), (x, D / 2, 0.08))
        for z in (1.45, 1.52, 1.59):
            zbox((0.2, 0.02, 0.015), (x, D / 2 + 0.012, z))
        zbox((0.03, 0.03, 0.12), (x + 0.12, D / 2 + 0.02, 0.95))
        zbox((0.06, 0.012, 0.025), (x, D / 2 + 0.018, 1.7), kind="g")
    zbox((W, D, H), (0, 0, 0), kind="c")


def build_security_console():
    """A curved security console (operators sit on the +Y side): three desk segments, a row of
    three screens on arms, keyboards and a glowing status strip."""
    for k in (-1, 0, 1):
        a = math.radians(k * 25)
        cx, cy = 1.2 * math.sin(a), 1.2 * (math.cos(a) - 1) * -1 - 0.0
        zbox((1.0, 0.7, 0.05), (cx, -cy, 0.74), rot=(0, 0, -k * 25))
        zbox((0.95, 0.06, 0.7), (cx - 0.33 * math.sin(a), -cy - 0.33 * math.cos(a) + 0.0, 0.04), rot=(0, 0, -k * 25))
        sx, sy = cx - 0.25 * math.sin(a), -cy - 0.25 * math.cos(a)
        bar((sx, sy, 0.79), (sx, sy, 1.05), 0.04)
        box((0.8, 0.04, 0.48), (sx, sy, 1.25), rot=(-8, 0, -k * 25))
        box((0.74, 0.01, 0.42), (sx + 0.02 * math.sin(a), sy + 0.03 * math.cos(a), 1.25), rot=(-8, 0, -k * 25), kind="g")
        zbox((0.45, 0.16, 0.02), (cx + 0.1 * math.sin(a), -cy + 0.15 * math.cos(a), 0.79), rot=(0, 0, -k * 25))
    zbox((2.8, 0.02, 0.02), (0, 0.36, 0.72), kind="g")
    zbox((2.9, 0.9, 1.5), (0, -0.05, 0), kind="c")


def build_ice_machine():
    """Corridor ice and vending alcove unit: a cabinet with a lit front panel and a tray."""
    zbox((0.8, 0.7, 1.8), (0, 0, 0))
    zbox((0.6, 0.02, 0.5), (0, 0.35, 1.1), kind="g")
    zbox((0.5, 0.15, 0.04), (0, 0.38, 0.75))
    zbox((0.3, 0.05, 0.2), (0, 0.36, 0.85))
    for z in (0.15, 0.25, 0.35):
        zbox((0.6, 0.02, 0.02), (0, 0.36, z))
    zbox((0.82, 0.72, 1.82), (0, 0, 0), kind="c")


def build_concierge_podium():
    """A concierge / maitre d' podium: a tapered lectern with a sloped top, a small brass lamp
    and a reservation book."""
    prism([(-0.35, 0.0), (0.35, 0.0), (0.3, 1.05), (-0.3, 1.05)], 0.45, axis="Y")
    box((0.7, 0.55, 0.04), (0, 0.02, 1.1), rot=(-12, 0, 0))
    zbox((0.3, 0.22, 0.03), (-0.08, 0.05, 1.12), rot=(-12, 0, 0))
    rod((0.25, -0.15, 1.1), (0.22, -0.05, 1.4), 0.01, 4)
    cyl(0.07, 0.08, (0.2, -0.0, 1.38), rot=(70, 0, 0), verts=6, r2=0.03, kind="g")
    zbox((0.6, 0.02, 0.03), (0, 0.24, 0.12), kind="g")
    zbox((0.72, 0.6, 1.15), (0, 0, 0), kind="c")

# Club 2 (spec 23c: the sky bridge, PRISM and its roof)
# =================================================================================
def build_moving_head():
    """A stage moving-head light standing on its base (mount it upside down on a truss)."""
    zbox((0.42, 0.32, 0.12), (0, 0, 0))
    zbox((0.3, 0.22, 0.05), (0, 0, 0.12))
    for x in (-0.19, 0.19):
        zbox((0.05, 0.12, 0.36), (x, 0, 0.17))
    zcyl(0.04, 0.03, (0, 0, 0.14), verts=6)
    head = cyl(0.13, 0.36, (0, 0, 0.4), rot=(90, 0, 0), verts=8, r2=0.16)
    cut(head, cyl(0.11, 0.06, (0, 0.18, 0.4), rot=(90, 0, 0), verts=8, kind=None))
    cyl(0.1, 0.02, (0, 0.165, 0.4), rot=(90, 0, 0), verts=8, kind="g")
    for x in (-0.15, 0.15):
        cyl(0.04, 0.03, (x, 0, 0.4), rot=(0, 90, 0), verts=6)
    zbox((0.08, 0.01, 0.03), (0, 0.162, 0.05), kind="g")
    zbox((0.42, 0.36, 0.56), (0, 0, 0), kind="c")


def build_laser_projector():
    """A show laser on a bracket: finned body, aperture window on the front (+Y)."""
    zbox((0.3, 0.24, 0.04), (0, 0, 0))
    for x in (-0.13, 0.13):
        zbox((0.03, 0.08, 0.2), (x, 0, 0.04))
    body = zbox((0.4, 0.32, 0.18), (0, 0, 0.16))
    cut(body, cutter((0.22, 0.06, 0.06), (0, 0.16, 0.25)))
    zbox((0.2, 0.01, 0.04), (0, 0.15, 0.23), kind="g")
    for k in range(5):
        zbox((0.4, 0.015, 0.03), (0, -0.12 + k * 0.05, 0.34))
    zbox((0.06, 0.01, 0.02), (0.13, 0.161, 0.19), kind="g")
    zbox((0.4, 0.32, 0.37), (0, 0, 0), kind="c")


def build_truss_segment():
    """A 3 m square box truss lying along X (0.4 m section): square chords, end frames, zig-zag
    diagonals on the two sides (kept lean: a hall rig uses dozens of these)."""
    L, W = 3.0, 0.4
    r = 0.025
    pts = [(-W / 2 + r, r), (W / 2 - r, r), (W / 2 - r, W - r), (-W / 2 + r, W - r)]
    for y, z in pts:
        bar((-L / 2, y, z), (L / 2, y, z), 2 * r)
    n = 4
    for k in range(n + 1):
        x = -L / 2 + L * k / n
        for i in range(4):
            a, b = pts[i], pts[(i + 1) % 4]
            bar((x, a[0], a[1]), (x, b[0], b[1]), r)
    for k in range(n):
        x0, x1 = -L / 2 + L * k / n, -L / 2 + L * (k + 1) / n
        for y in (pts[0][0], pts[1][0]):
            z0, z1 = (r, W - r) if k % 2 == 0 else (W - r, r)
            bar((x0, y, z0), (x1, y, z1), r * 0.9)
    for x in (-L / 2, L / 2):
        zbox((0.06, W + 0.04, W + 0.02), (x, 0, 0))
    zbox((L, W, W), (0, 0, 0), kind="c")


def build_vip_booth():
    """A U-shaped VIP booth (angular), deep cushions, an LED strip under the seat."""
    segs = [((-1.0, -0.55), (1.0, -0.55)), ((-1.0, -0.55), (-1.35, 0.45)), ((1.0, -0.55), (1.35, 0.45))]
    for (x0, y0), (x1, y1) in segs:
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        ang = math.degrees(math.atan2(dy, dx))
        nx, ny = -dy / ln, dx / ln
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        box((ln + 0.3, 0.62, 0.36), (cx + nx * 0.25, cy + ny * 0.25, 0.18), rot=(0, 0, ang))
        box((ln + 0.3, 0.55, 0.12), (cx + nx * 0.27, cy + ny * 0.27, 0.42), rot=(0, 0, ang))
        box((ln + 0.3, 0.2, 0.72), (cx - nx * 0.04, cy - ny * 0.04, 0.72), rot=(0, 0, ang))
        box((ln + 0.3, 0.26, 0.06), (cx - nx * 0.04, cy - ny * 0.04, 1.1), rot=(0, 0, ang))
        box((ln, 0.02, 0.03), (cx + nx * 0.56, cy + ny * 0.56, 0.05), rot=(0, 0, ang), kind="g")
    zcyl(0.5, 0.04, (0, 0.05, 0.62), verts=10)
    zcyl(0.08, 0.6, (0, 0.05, 0.02), verts=6)
    zcyl(0.3, 0.02, (0, 0.05, 0.0), verts=8)
    zcyl(0.46, 0.012, (0, 0.05, 0.6), verts=10, kind="g")
    zbox((2.9, 1.3, 1.14), (0, -0.05, 0), kind="c")


def build_cocktail_table():
    """A high-top bar table with a glowing ring under the top."""
    zcyl(0.3, 0.03, (0, 0, 0), verts=8)
    zcyl(0.04, 1.0, (0, 0, 0.03), verts=6)
    zcyl(0.36, 0.04, (0, 0, 1.03), verts=10)
    zcyl(0.3, 0.012, (0, 0, 1.01), verts=10, kind="g")
    zcyl(0.04, 0.12, (0.1, 0.05, 1.07), verts=6)
    zcyl(0.035, 0.08, (-0.12, -0.04, 1.07), verts=6, r2=0.05)
    zcyl(0.36, 1.07, (0, 0, 0), verts=8, kind="c")


def build_ice_bucket():
    """A champagne bucket on a stand with two bottles in the ice."""
    for k in range(3):
        a = 2 * math.pi * k / 3
        rod((0.2 * math.cos(a), 0.2 * math.sin(a), 0), (0.1 * math.cos(a), 0.1 * math.sin(a), 0.6), 0.012, 4)
    zcyl(0.11, 0.02, (0, 0, 0.6), verts=8)
    zcyl(0.12, 0.25, (0, 0, 0.62), verts=8, r2=0.15)
    for x, t in ((-0.04, 12), (0.05, -15)):
        cyl(0.035, 0.32, (x, 0, 0.88), rot=(0, t, 0), verts=6)
    zcyl(0.13, 0.015, (0, 0, 0.84), verts=8, kind="g")
    zcyl(0.22, 0.9, (0, 0, 0), verts=6, kind="c")


def build_pool_lounger():
    """A sun lounger with a raised back rest (head end toward -Y)."""
    for x in (-0.3, 0.3):
        bar((x, -0.95, 0.3), (x, 0.95, 0.3), 0.04, 0.06)
        for y in (-0.85, 0.85):
            zbox((0.05, 0.05, 0.3), (x, y, 0))
    zbox((0.62, 1.1, 0.06), (0, 0.38, 0.33))
    for k in range(5):
        zbox((0.6, 0.012, 0.012), (0, 0.0 + k * 0.2, 0.395))
    box((0.62, 0.8, 0.06), (0, -0.55, 0.55), rot=(-38, 0, 0))
    box((0.5, 0.25, 0.1), (0, -0.82, 0.8), rot=(-38, 0, 0))
    zbox((0.68, 1.95, 0.9), (0, 0, 0), kind="c")


def build_parasol():
    """An open octagonal parasol on a weighted base."""
    zcyl(0.35, 0.08, (0, 0, 0), verts=8)
    zcyl(0.025, 2.45, (0, 0, 0.08), verts=6)
    lathe([(1.45, 2.05), (0.75, 2.38), (0.0, 2.5)], 8, kind="b")
    lathe([(1.45, 1.98), (1.47, 2.05)], 8)
    for k in range(8):
        a = 2 * math.pi * k / 8
        rod((0, 0, 1.75), (1.0 * math.cos(a), 1.0 * math.sin(a), 2.12), 0.008, 4)
    zcyl(0.06, 0.1, (0, 0, 2.5), verts=6)
    zcyl(0.06, 2.6, (0, 0, 0), verts=6, kind="c")


def build_rooftop_fan():
    """A rooftop exhaust fan: a curb box with an octagonal hood and a mesh guard."""
    zbox((1.3, 1.3, 0.42), (0, 0, 0))
    zbox((1.4, 1.4, 0.05), (0, 0, 0.42))
    zcyl(0.5, 0.35, (0, 0, 0.47), verts=8)
    lathe([(0.62, 0.82), (0.55, 1.05), (0.15, 1.18), (0.0, 1.2)], 8)
    for k in range(8):
        a = 2 * math.pi * k / 8 + math.pi / 8
        rod((0.5 * math.cos(a), 0.5 * math.sin(a), 0.82), (0.5 * math.cos(a), 0.5 * math.sin(a), 0.47), 0.012, 4)
    zbox((0.5, 0.02, 0.03), (0, -0.66, 0.25), kind="g")
    zbox((1.4, 1.4, 1.2), (0, 0, 0), kind="c")


def build_gogo_podium():
    """A round dancer podium with glowing rings and a pole up to the ceiling rig (3.4 m)."""
    zcyl(0.75, 0.1, (0, 0, 0), verts=12)
    zcyl(0.7, 0.62, (0, 0, 0.1), verts=12)
    zcyl(0.8, 0.08, (0, 0, 0.72), verts=12)
    for z in (0.18, 0.5):
        zcyl(0.715, 0.03, (0, 0, z), verts=12, kind="g")
    zcyl(0.04, 2.6, (0, 0, 0.8), verts=6)
    zcyl(0.1, 0.05, (0, 0, 3.4), verts=6)
    zcyl(0.8, 0.8, (0, 0, 0), verts=8, kind="c")


def build_windsock():
    """A helipad windsock: braced pole on a base plate, a striped cone sock blowing to +X."""
    zbox((1.2, 1.2, 0.05), (0, 0, 0))
    zcyl(0.05, 3.4, (0, 0, 0.05), verts=6)
    for k in range(4):
        a = 2 * math.pi * k / 4 + math.pi / 4
        rod((0.5 * math.cos(a), 0.5 * math.sin(a), 0.05), (0, 0, 1.0), 0.015, 4)
    rod((0, 0, 3.3), (0.15, 0, 3.3), 0.02, 4)
    zcyl(0.04, 0.06, (0, 0, 3.45), verts=6, kind="g")
    for k in range(4):
        x0, x1 = 0.15 + k * 0.3, 0.15 + (k + 1) * 0.3
        r0, r1 = 0.22 - k * 0.035, 0.22 - (k + 1) * 0.035
        cyl(r0, 0.3, ((x0 + x1) / 2, 0, 3.3 - k * 0.04), rot=(0, 90, 0), verts=8, r2=r1, kind="g" if k % 2 else "b")
    zcyl(0.3, 3.5, (0, 0, 0), verts=6, kind="c")


def build_beacon_mast():
    """An aviation obstruction mast: a triangular lattice with a red beacon on top."""
    H = 3.2
    pts = [(0.22 * math.cos(2 * math.pi * k / 3), 0.22 * math.sin(2 * math.pi * k / 3)) for k in range(3)]
    zbox((0.7, 0.7, 0.06), (0, 0, 0))
    for x, y in pts:
        rod((x, y, 0.06), (x * 0.5, y * 0.5, H), 0.02, 4)
    for k in range(5):
        z0, z1 = 0.06 + (H - 0.06) * k / 5, 0.06 + (H - 0.06) * (k + 1) / 5
        f0, f1 = 1 - 0.5 * (z0 - 0.06) / (H - 0.06), 1 - 0.5 * (z1 - 0.06) / (H - 0.06)
        for i in range(3):
            a, b = pts[i], pts[(i + 1) % 3]
            rod((a[0] * f0, a[1] * f0, z0), (b[0] * f1, b[1] * f1, z1), 0.008, 4)
    zcyl(0.14, 0.05, (0, 0, H), verts=8)
    zcyl(0.09, 0.16, (0, 0, H + 0.05), verts=8, kind="g")
    zcyl(0.1, 0.03, (0, 0, H + 0.21), verts=8)
    zcyl(0.35, H + 0.24, (0, 0, 0), verts=6, kind="c")


def build_keg_rack():
    """Back-of-house: a two-shelf steel rack of beer kegs."""
    W, D = 1.9, 0.62
    for x in (-W / 2, W / 2):
        for y in (-D / 2, D / 2):
            zbox((0.04, 0.04, 1.5), (x, y, 0))
    for z in (0.08, 0.78, 1.46):
        zbox((W + 0.04, D + 0.04, 0.04), (0, 0, z))
    for z in (0.12, 0.82):
        for k in range(3):
            x = -0.6 + k * 0.6
            zcyl(0.21, 0.55, (x, 0, z), verts=10)
            zcyl(0.19, 0.04, (x, 0, z + 0.55), verts=10)
            zcyl(0.04, 0.05, (x + 0.08, 0, z + 0.59), verts=6)
    zbox((W + 0.06, D + 0.06, 1.5), (0, 0, 0), kind="c")


def build_roll_cage():
    """A wheeled roll cage (linen / stock trolley) with a few boxes in it."""
    W, D, H = 0.8, 0.7, 1.6
    zbox((W, D, 0.04), (0, 0, 0.12))
    for x in (-W / 2 + 0.06, W / 2 - 0.06):
        for y in (-D / 2 + 0.06, D / 2 - 0.06):
            cyl(0.05, 0.03, (x, y, 0.06), rot=(0, 90, 0), verts=8)
    for x in (-W / 2, W / 2):
        for y in (-D / 2, D / 2):
            zcyl(0.015, H - 0.16, (x, y, 0.16), verts=4)
    for z in (0.5, 0.9, 1.3, H):
        rod((-W / 2, -D / 2, z), (W / 2, -D / 2, z), 0.01, 4)
        rod((-W / 2, D / 2, z), (W / 2, D / 2, z), 0.01, 4)
        rod((-W / 2, -D / 2, z), (-W / 2, D / 2, z), 0.01, 4)
        rod((W / 2, -D / 2, z), (W / 2, D / 2, z), 0.01, 4)
    zbox((0.6, 0.5, 0.35), (0, 0, 0.16), rot=(0, 0, 4))
    zbox((0.45, 0.4, 0.3), (0.05, 0, 0.51), rot=(0, 0, -6))
    zbox((W, D, H), (0, 0, 0), kind="c")


def build_fire_table():
    """A rooftop gas fire table: a long low stone basin with glass wind guards."""
    zbox((1.8, 0.8, 0.42), (0, 0, 0))
    top = zbox((1.9, 0.9, 0.04), (0, 0, 0.42))
    cut(top, cutter((1.3, 0.35, 0.1), (0, 0, 0.45)))
    zbox((1.25, 0.3, 0.02), (0, 0, 0.42), kind="g")
    for y in (-0.22, 0.22):
        zbox((1.35, 0.012, 0.22), (0, y, 0.46))
    zbox((1.9, 0.9, 0.48), (0, 0, 0), kind="c")

# =================================================================================
PROPS = [
    ("market", ["market_stall", "produce_crate", "produce_pile", "produce_melons", "lantern", "string_lights",
                "torii_gate", "noodle_cart"]),
    ("office", ["office_desk", "office_chair", "cubicle_partition", "filing_cabinet", "water_cooler", "printer",
                "potted_plant"]),
    ("hotel", ["sofa", "armchair", "coffee_table", "reception_desk", "pendant_lamp", "planter"]),
    ("server", ["server_rack", "cable_tray"]),
    ("club", ["speaker_stack", "dj_booth", "bar_counter", "bar_stool", "bottle_shelf"]),
    ("docks", ["bollard", "crate_stack", "shipping_container", "small_boat", "gantry_crane"]),
    ("park", ["tree_pine", "tree_round", "tree_poplar", "bench", "lamp_post", "icecream_cart", "swing_frame",
              "swing_seat", "slide", "sandbox", "park_bin", "picnic_table"]),
    ("street", ["street_bin", "hydrant", "vending_machine", "street_sign", "bike_rack", "traffic_cone"]),
    ("alley", ["dumpster", "trash_bags", "oil_drum", "ac_unit", "fire_escape", "neon_sign_vertical", "neon_sign_box",
               "wall_lamp", "pipe_cluster", "cardboard_boxes", "pallet", "chainlink_fence", "jersey_barrier",
               "traffic_light", "utility_box", "steam_vent", "laundry_line", "manhole", "tunnel_light", "van"]),
    ("shanty", ["shanty_shack", "shack_stack", "water_tank", "satellite_dish", "tarp_awning", "corrugated_wall"]),
    ("complex2", ["grand_desk", "security_scanner", "turnstile", "monitor_wall", "linear_pendant", "exec_desk",
                  "exec_chair", "bookshelf", "lobby_sculpture", "crac_unit", "conference_table", "wall_display",
                  "kiosk", "stanchion", "server_rack_lite"]),
    ("hotel2", ["chandelier", "round_table", "dining_chair", "grand_piano", "hotel_bed", "nightstand", "floor_lamp",
                "luggage_cart", "housekeeping_cart", "lobby_fountain", "sectional_sofa", "locker_bank",
                "security_console", "ice_machine", "concierge_podium"]),
    ("plaza", ["limo", "statue", "fountain_tiers", "news_kiosk", "guard_booth", "boom_barrier", "bollard_light",
               "banner_pole", "hedge_planter", "revolving_door", "valet_stand", "street_clock"]),
    ("club2", ["moving_head", "laser_projector", "truss_segment", "vip_booth", "cocktail_table", "ice_bucket",
               "pool_lounger", "parasol", "rooftop_fan", "gogo_podium", "windsock", "beacon_mast", "keg_rack",
               "roll_cage", "fire_table"]),
]


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out_dir = os.path.abspath(args[0] if args else "assets/models/props")
    only = set(args[1:])
    os.makedirs(out_dir, exist_ok=True)
    man_path = os.path.join(out_dir, "manifest.json")
    manifest = {}
    if only and os.path.exists(man_path):
        manifest = {p["name"]: p for p in json.load(open(man_path))["props"]}
    for category, names in PROPS:
        for name in names:
            if only and name not in only:
                continue
            clear_scene()
            R.seed(sum(ord(c) * (i + 1) for i, c in enumerate(name)))
            globals()["build_" + name]()
            info = export(name, category, out_dir)
            manifest[name] = info
            print(f"prop {name}: {info['size']} tris={info['tris']} glow={info['glow']} col={info['collision']}")
    order = [n for _, ns in PROPS for n in ns if n in manifest]
    with open(man_path, "w") as f:
        json.dump({"props": [manifest[n] for n in order]}, f, indent=1)
    print("manifest ->", man_path, len(order), "props")


main()
