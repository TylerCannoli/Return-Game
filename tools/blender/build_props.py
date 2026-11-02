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
