"""Builds every vehicle for the park / chase / wake scenes (spec 15) and exports GLBs.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_vehicles.py -- assets/models/vehicles [name ...]

Names: family_car, family_car_wrecked, suv, motorcycle, helicopter, armored_truck
(default: all). Axes: forward +Y in Blender (= -Z in Godot), up +Z, metres,
origin on the ground at the vehicle centre (the helicopter's origin is the
cabin centre, as it always flies). Low poly, flat shaded, bevelled so the
edge-line builder (feature edges > 30 deg) has clean detail to trace.

Naming (read by scripts/props/vehicle_model.gd):
  Glow_*   solid emissive lights   Glass_*  faint glass, no lines
  Int_*    interior, thin lines    Frame*   body colour, thin lines (near the camera)
  Wheel_*  wheels (child of Pivot_* empties; spin about local X)
  anything else: body colour, exterior lines.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

# --- Primitive helpers -------------------------------------------------------


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def _activate(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def box(name, size, loc, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o


def cyl(name, radius, depth, loc, rot=(0, 90, 0), verts=8, radius2=None):
    """Cylinder; the default rotation lays its axis along X (wheels, knobs)."""
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc,
                                            rotation=[math.radians(a) for a in rot])
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth,
                                        location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    o.name = name
    return o


def beam(name, p0, p1, sx, sz, ref=(1, 0, 0)):
    """Box from p0 to p1 (length axis), sx wide along the reference axis, sz thick."""
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0)
    length = d.length
    d.normalize()
    r = Vector(ref)
    if abs(r.dot(d)) > 0.95:
        r = Vector((0, 0, 1))
    ax = (r - d * r.dot(d)).normalized()
    az = ax.cross(d)
    m = Matrix(((ax.x, d.x, az.x), (ax.y, d.y, az.y), (ax.z, d.z, az.z))).to_4x4()
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    o = bpy.context.active_object
    o.name = name
    o.matrix_world = Matrix.Translation((p0 + p1) * 0.5) @ m @ Matrix.Diagonal((sx, length, sz, 1.0))
    _activate(o)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return o


def mesh_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    _activate(o)
    # Make normals point outward whatever the winding.
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    return o


def extrude_x(name, profile, x0, x1):
    """Side profile [(y, z), ...] extruded across X from x0 to x1."""
    n = len(profile)
    verts = [(x0, y, z) for y, z in profile] + [(x1, y, z) for y, z in profile]
    faces = [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j, n + i])
    return mesh_obj(name, verts, faces)


def ring(wb, wt, zb, zt, chamfer=0.0):
    """Cross-section ring (x, z): a trapezoid, optionally with chamfered lower corners."""
    if chamfer <= 0:
        return [(-wb, zb), (wb, zb), (wt, zt), (-wt, zt)]
    c = chamfer
    return [(-wb + c, zb), (wb - c, zb), (wb, zb + c), (wt, zt), (-wt, zt), (-wb, zb + c)]


def loft(name, sections):
    """Lofts rings [(y, [(x, z), ...]), ...] (same point count) along Y, capped."""
    k = len(sections[0][1])
    verts = []
    for y, pts in sections:
        verts += [(x, y, z) for x, z in pts]
    faces = [list(range(k))[::-1], [len(verts) - k + i for i in range(k)]]
    for s in range(len(sections) - 1):
        a, b = s * k, (s + 1) * k
        for i in range(k):
            j = (i + 1) % k
            faces.append([a + i, a + j, b + j, b + i])
    return mesh_obj(name, verts, faces)


def apply_mods(o):
    _activate(o)
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def bevel(o, width, segments=1, angle=40):
    m = o.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    apply_mods(o)
    return o


def cut(o, cutter, op="DIFFERENCE"):
    m = o.modifiers.new("Cut", "BOOLEAN")
    m.operation = op
    m.object = cutter
    m.solver = "EXACT"
    apply_mods(o)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return o


def join(name, objs):
    objs = [o for o in objs if o is not None]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name
    o.data.name = name
    for p in o.data.polygons:
        p.use_smooth = False
    return o


def empty(name, loc, parent=None):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.1
    o.location = loc
    bpy.context.collection.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def set_origin(o, point):
    """Moves the object's origin to [point] without moving its geometry."""
    p = Vector(point)
    o.data.transform(Matrix.Translation(-p))
    o.location = p


def mirror_x(objs):
    """Returns mirrored copies (x -> -x) of objects (for symmetric details)."""
    out = []
    for o in objs:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.collection.objects.link(c)
        c.data.transform(Matrix.Diagonal((-1, 1, 1, 1)))
        c.data.flip_normals()
        out.append(c)
    return out


# --- Shared parts ------------------------------------------------------------


def wheel(name, radius, width, side, spokes=5, verts=16, rim=0.66):
    """Tyre + recessed rim with spokes, axle along X, outer face toward [side] (+1/-1).
    Built at the origin (the pivot)."""
    tyre = cyl(name, radius, width, (0, 0, 0), verts=verts)
    bevel(tyre, radius * 0.08, angle=50)
    cut(tyre, cyl("Recess", radius * rim, width * 0.5, (side * width * 0.5, 0, 0), verts=verts))
    parts = [tyre]
    hub = cyl("Hub", radius * 0.16, width * 0.5, (side * width * 0.12, 0, 0), verts=8)
    parts.append(hub)
    for i in range(spokes):
        a = i * math.tau / spokes
        d = Vector((0, math.cos(a), math.sin(a)))
        p0 = Vector((side * width * 0.12, 0, 0)) + d * radius * 0.12
        p1 = Vector((side * width * 0.08, 0, 0)) + d * radius * rim * 1.02
        parts.append(beam("Spoke", p0, p1, radius * 0.13, width * 0.16, ref=(0, -math.sin(a), math.cos(a))))
    return join(name, parts)


def place_wheel(suffix, pos, radius, width, **kw):
    side = 1 if pos[0] > 0 else -1
    pivot = empty("Pivot_" + suffix, pos)
    w = wheel("Wheel_" + suffix, radius, width, side, **kw)
    w.parent = pivot
    return pivot, w


def grooves(o, cutters):
    for c in cutters:
        cut(o, c)
    return o


# --- Family car --------------------------------------------------------------
# Godot markers (must not move; wake_story/park_story use these offsets):
#   DriverEye (-0.42, 1.28, 0)  BackSeat (0.42, 0.75, 0.85)  DoorPoint (-1.5, 0, -0.1)
# In Blender (x, y, z) = (gx, -gz, gy).

CAR_BELT = 0.95
CAR_ROOF = 1.52
WHEEL_R = 0.33


def car_tub(wrecked=False):
    prof = [(2.12, 0.2), (2.22, 0.3), (2.24, 0.56), (2.16, 0.78), (1.65, 0.86), (1.04, 0.93),
            (-1.6, CAR_BELT + 0.01), (-2.13, 0.93), (-2.2, 0.62), (-2.17, 0.26), (-2.06, 0.2)]
    tub = extrude_x("Tub", prof, -0.92, 0.92)
    bevel(tub, 0.035, angle=30)
    # Plan-view chamfers at the four corners.
    for sy in (1, -1):
        for sx in (1, -1):
            cut(tub, box("Corner", (0.5, 0.5, 2.0), (sx * 1.02, sy * 2.3, 0.6), rot=(0, 0, 45)))
    # The cabin: open-topped, walls 0.14 thick.
    cut(tub, box("Cabin", (1.56, 3.0, 1.2), (0, -0.45, 0.32 + 0.6)))
    # Wheel arches (the tyre tucks under; the inner wall stays).
    for y in (1.35, -1.35):
        for sx in (1, -1):
            cut(tub, cyl("Arch", 0.41, 0.32, (sx * 0.98, y, WHEEL_R), verts=14))
    # Door shut lines, sill line, bonnet and hatch lines, grille, light recesses.
    cs = []
    for sx in (1, -1):
        for y in (1.03, -0.38, -1.27):
            cs.append(box("Seam", (0.03, 0.012, 0.62), (sx * 0.92, y, 0.6)))
        cs.append(box("Sill", (0.03, 3.1, 0.012), (sx * 0.92, -0.12, 0.34)))
        cs.append(box("Handle", (0.03, 0.14, 0.035), (sx * 0.925, 0.55, 0.85)))
        cs.append(box("Handle", (0.03, 0.14, 0.035), (sx * 0.925, -0.8, 0.85)))
        cs.append(box("HeadRecess", (0.42, 0.2, 0.12), (sx * 0.6, 2.2, 0.68), rot=(0, 0, -sx * 8)))
    cs.append(beam("BonnetLine", (-0.9, 1.25, 0.95), (0.9, 1.25, 0.95), 0.012, 0.05, ref=(0, 1, 0)))
    for z in (0.44, 0.5):
        cs.append(box("Grille", (0.62, 0.2, 0.018), (0, 2.25, z)))
    cs.append(box("PlateRecess", (0.5, 0.2, 0.12), (0, -2.26, 0.5)))
    grooves(tub, cs)
    if wrecked:
        # The passenger rear door is gone: torn off (and the way she was taken out).
        cut(tub, box("TornDoor", (0.4, 0.86, 0.62), (0.95, -0.83, 0.66)))
    return tub


def car_greenhouse():
    """Pillars, roof, header, rails: the windscreen frame the driver looks through."""
    parts = []
    for sx in (1, -1):
        parts.append(beam("PillarA", (sx * 0.85, 1.03, CAR_BELT - 0.02), (sx * 0.75, 0.3, CAR_ROOF), 0.075, 0.07))
        parts.append(beam("PillarB", (sx * 0.89, -0.38, CAR_BELT - 0.02), (sx * 0.77, -0.38, CAR_ROOF), 0.06, 0.11,
                          ref=(0, 1, 0)))
        parts.append(beam("PillarC", (sx * 0.9, -1.27, CAR_BELT - 0.02), (sx * 0.77, -1.33, CAR_ROOF), 0.06, 0.08,
                          ref=(0, 1, 0)))
        parts.append(beam("PillarD", (sx * 0.88, -2.1, CAR_BELT - 0.02), (sx * 0.76, -1.86, CAR_ROOF), 0.07, 0.16,
                          ref=(0, 1, 0)))
        # Window sill cap along the beltline.
        parts.append(box("SillCap", (0.08, 3.1, 0.03), (sx * 0.86, -0.53, CAR_BELT + 0.01)))
        # Roof rails (an estate's friendly detail).
        parts.append(beam("RailLeg", (sx * 0.62, 0.0, CAR_ROOF + 0.04), (sx * 0.62, 0.0, CAR_ROOF + 0.09), 0.04, 0.06))
        parts.append(beam("RailLeg", (sx * 0.62, -1.7, CAR_ROOF + 0.04), (sx * 0.62, -1.7, CAR_ROOF + 0.09), 0.04, 0.06))
        parts.append(beam("Rail", (sx * 0.62, 0.05, CAR_ROOF + 0.11), (sx * 0.62, -1.75, CAR_ROOF + 0.11), 0.035, 0.035))
    roof = box("Roof", (1.56, 2.2, 0.06), (0, -0.78, CAR_ROOF + 0.01))
    bevel(roof, 0.025)
    parts.append(roof)
    parts.append(beam("Header", (-0.76, 0.31, CAR_ROOF - 0.03), (0.76, 0.31, CAR_ROOF - 0.03), 0.08, 0.06, ref=(0, 1, 0)))
    parts.append(beam("HatchTop", (-0.76, -1.86, CAR_ROOF - 0.03), (0.76, -1.86, CAR_ROOF - 0.03), 0.08, 0.06,
                      ref=(0, 1, 0)))
    parts.append(box("Spoiler", (1.4, 0.18, 0.04), (0, -1.93, CAR_ROOF + 0.0), rot=(-8, 0, 0)))
    return parts


def car_exterior_details():
    parts = []
    for y, z in ((2.2, 0.33), (-2.16, 0.33)):
        b = box("Bumper", (1.86, 0.16, 0.2), (0, y, z))
        bevel(b, 0.04, angle=30)
        parts.append(b)
    parts.append(box("PlateF", (0.46, 0.02, 0.11), (0, 2.29, 0.33)))
    for sx in (1, -1):
        parts.append(beam("MirrorArm", (sx * 0.88, 0.98, 1.0), (sx * 1.02, 0.94, 1.02), 0.04, 0.03, ref=(0, 1, 0)))
        m = box("Mirror", (0.1, 0.07, 0.11), (sx * 1.03, 0.94, 1.04))
        bevel(m, 0.015)
        parts.append(m)
        parts.append(box("DoorHandle", (0.025, 0.13, 0.025), (sx * 0.935, 0.55, 0.85)))
        parts.append(box("DoorHandle", (0.025, 0.13, 0.025), (sx * 0.935, -0.8, 0.85)))
    parts.append(box("Antenna", (0.015, 0.015, 0.22), (0.3, -1.6, CAR_ROOF + 0.12), rot=(-25, 0, 0)))
    return parts


def car_lights():
    head = []
    tail = []
    for sx in (1, -1):
        head.append(box("HeadL", (0.38, 0.05, 0.09), (sx * 0.6, 2.18, 0.68), rot=(0, 0, -sx * 8)))
        head.append(box("Fog", (0.12, 0.03, 0.04), (sx * 0.62, 2.29, 0.33)))
        tail.append(box("TailV", (0.12, 0.04, 0.3), (sx * 0.78, -2.165, 0.75), rot=(-13.6, 0, 0)))
    tail.append(box("TailBar", (1.1, 0.035, 0.035), (0, -2.135, 0.9), rot=(-13.6, 0, 0)))
    return join("Glow_Head", head), join("Glow_Tail", tail)


def car_glass():
    g = [beam("Glass_Windscreen", (0, 1.0, CAR_BELT), (0, 0.33, CAR_ROOF - 0.02), 1.58, 0.008)]
    for sx in (1, -1):
        g.append(box("Glass_Side", (0.008, 3.0, 0.5), (sx * 0.83, -0.55, 1.22)))
    g.append(beam("Glass_Rear", (0, -2.08, CAR_BELT + 0.02), (0, -1.86, CAR_ROOF - 0.04), 1.5, 0.008))
    return join("Glass_Windows", g)


def seat(x, y, width=0.5, high_back=True):
    """Front seat: cushion, reclined back with bolsters, headrest on posts."""
    parts = []
    cush = extrude_x("Cushion", [(y + 0.27, 0.4), (y + 0.27, 0.53), (y + 0.18, 0.55), (y - 0.26, 0.5),
                                 (y - 0.3, 0.4)], x - width / 2, x + width / 2)
    bevel(cush, 0.025, angle=30)
    parts.append(cush)
    base = Vector((x, y - 0.3, 0.5))
    tilt = math.radians(14)
    up = Vector((0, -math.sin(tilt), math.cos(tilt)))
    top = base + up * 0.62
    back = beam("Back", base, top, width, 0.12, ref=(1, 0, 0))
    bevel(back, 0.025)
    parts.append(back)
    for sx in (1, -1):
        parts.append(beam("Bolster", base + Vector((sx * (width / 2 - 0.03), 0.04, 0.05)),
                          base + Vector((sx * (width / 2 - 0.03), 0.04, 0.05)) + up * 0.42, 0.06, 0.1, ref=(1, 0, 0)))
    for sx in (1, -1):
        parts.append(beam("Post", top + Vector((sx * 0.07, 0, 0)), top + Vector((sx * 0.07, 0, 0)) + up * 0.08,
                          0.015, 0.015, ref=(1, 0, 0)))
    hr = beam("Headrest", top + up * 0.07, top + up * 0.24, 0.26, 0.1, ref=(1, 0, 0))
    bevel(hr, 0.025)
    parts.append(hr)
    parts.append(box("Rail", (0.04, 0.5, 0.06), (x - 0.18, y, 0.35)))
    parts.append(box("Rail", (0.04, 0.5, 0.06), (x + 0.18, y, 0.35)))
    return parts


def car_interior(wrecked=False):
    parts = []
    # Dashboard: one sloped slab across the car, knee panel below.
    dash = extrude_x("Dash", [(1.1, 0.55), (1.1, 0.95), (0.78, 0.97), (0.6, 0.9), (0.56, 0.78), (0.62, 0.55)],
                     -0.79, 0.79)
    bevel(dash, 0.02, angle=30)
    cs = [box("Glovebox", (0.5, 0.2, 0.012), (0.42, 0.6, 0.7), rot=(-24, 0, 0)),
          box("GloveSeam", (0.012, 0.2, 0.18), (0.17, 0.6, 0.68), rot=(-24, 0, 0)),
          box("GloveSeam", (0.012, 0.2, 0.18), (0.67, 0.6, 0.68), rot=(-24, 0, 0))]
    # Air vents: slotted recesses at each end and in the middle.
    for vx in (-0.68, 0.68, -0.08, 0.08):
        cs.append(box("Vent", (0.1, 0.12, 0.06), (vx, 0.58, 0.84)))
    grooves(dash, cs)
    parts.append(dash)
    for vx in (-0.68, 0.68, -0.08, 0.08):
        for k in range(3):
            parts.append(box("VentSlat", (0.1, 0.06, 0.008), (vx, 0.6, 0.82 + k * 0.02)))
    # Binnacle hood over the gauges.
    hood = extrude_x("Binnacle", [(0.74, 0.92), (0.74, 1.0), (0.55, 1.0), (0.52, 0.95)], -0.67, -0.17)
    bevel(hood, 0.015, angle=30)
    parts.append(hood)
    parts.append(box("GaugeFace", (0.48, 0.02, 0.12), (-0.42, 0.6, 0.865), rot=(-22, 0, 0)))
    # Centre stack + console.
    stack = extrude_x("Stack", [(0.82, 0.38), (0.82, 0.9), (0.6, 0.89), (0.5, 0.4)], -0.17, 0.17)
    bevel(stack, 0.015, angle=30)
    parts.append(stack)
    for kx in (-0.08, 0.0, 0.08):
        parts.append(cyl("Knob", 0.022, 0.04, (kx, 0.53, 0.6), rot=(90 - 12, 0, 0), verts=8))
    cons = box("Console", (0.26, 0.86, 0.24), (0, 0.12, 0.42))
    bevel(cons, 0.02)
    parts.append(cons)
    lid = box("Armrest", (0.24, 0.34, 0.07), (0, -0.22, 0.575))
    bevel(lid, 0.02)
    parts.append(lid)
    parts.append(box("GearGate", (0.1, 0.18, 0.01), (0, 0.3, 0.545)))
    parts.append(beam("Gear", (0, 0.3, 0.54), (0, 0.27, 0.68), 0.02, 0.02))
    parts.append(box("GearKnob", (0.05, 0.05, 0.05), (0, 0.27, 0.7)))
    parts.append(box("Handbrake", (0.04, 0.22, 0.03), (0.06, 0.05, 0.56), rot=(10, 0, 0)))
    # Pedals.
    for px in (-0.55, -0.42, -0.3):
        parts.append(box("Pedal", (0.07 if px != -0.55 else 0.09, 0.02, 0.09), (px, 0.82, 0.42), rot=(-30, 0, 0)))
    # Door panels: armrest, pull handle, speaker, window switch.
    for sx in (1, -1):
        for y0, y1 in ((-0.36, 1.0), (-1.25, -0.4)):
            if wrecked and sx == 1 and y0 < -1.0:
                continue
            mid = (y0 + y1) / 2
            p = box("DoorPanel", (0.04, y1 - y0 - 0.04, 0.58), (sx * 0.76, mid, 0.64))
            cut(p, box("Speaker", (0.03, 0.18, 0.18), (sx * 0.74, mid + 0.1, 0.48)))
            parts.append(p)
            parts.append(cyl("Cone", 0.07, 0.02, (sx * 0.745, mid + 0.1, 0.48), verts=10))
            arm = box("DoorArm", (0.08, (y1 - y0) * 0.55, 0.05), (sx * 0.71, mid - 0.05, 0.72))
            bevel(arm, 0.015)
            parts.append(arm)
            parts.append(box("Pull", (0.03, 0.14, 0.03), (sx * 0.72, mid + 0.25, 0.85)))
            parts.append(box("Switch", (0.03, 0.06, 0.015), (sx * 0.69, mid - 0.15, 0.75)))
    # Front seats and rear bench.
    parts += seat(-0.42, 0.0)
    parts += seat(0.42, 0.0)
    bench = extrude_x("Bench", [(-0.66, 0.4), (-0.66, 0.53), (-0.72, 0.56), (-1.18, 0.52), (-1.2, 0.36)], -0.74, 0.74)
    bevel(bench, 0.025, angle=30)
    parts.append(bench)
    tilt = math.radians(16)
    up = Vector((0, -math.sin(tilt), math.cos(tilt)))
    base = Vector((0, -1.22, 0.52))
    bb = beam("BenchBack", base, base + up * 0.6, 1.48, 0.12)
    cut(bb, beam("Split", base + Vector((-0.24, 0.1, 0)), base + Vector((-0.24, 0.1, 0)) + up * 0.7, 0.012, 0.06))
    parts.append(bb)
    for hx in (-0.42, 0.0):
        top = base + up * 0.6 + Vector((hx, 0, 0))
        parts.append(beam("Post", top, top + up * 0.07, 0.015, 0.015))
        hr = beam("Headrest", top + up * 0.06, top + up * 0.2, 0.24 if hx else 0.18, 0.09)
        bevel(hr, 0.02)
        parts.append(hr)
    parts.append(box("Parcel", (1.5, 0.55, 0.02), (0, -1.66, 0.95)))
    # Roof lining: visors, mirror, grab handles, dome light.
    for sx in (1, -1):
        v = box("Visor", (0.36, 0.18, 0.02), (sx * 0.42, 0.18, CAR_ROOF - 0.035), rot=(-4, 0, 0))
        bevel(v, 0.008)
        parts.append(v)
        parts.append(box("VisorClip", (0.03, 0.03, 0.02), (sx * 0.12, 0.25, CAR_ROOF - 0.03)))
        parts.append(box("Grab", (0.03, 0.16, 0.02), (sx * 0.72, -0.1, CAR_ROOF - 0.07)))
    parts.append(beam("MirrorStem", (0, 0.4, CAR_ROOF - 0.06), (-0.01, 0.44, CAR_ROOF - 0.13), 0.018, 0.018))
    mirror = box("RearMirror", (0.22, 0.025, 0.06), (-0.02, 0.44, CAR_ROOF - 0.15), rot=(0, 0, 14))
    bevel(mirror, 0.008)
    parts.append(mirror)
    parts.append(box("Dome", (0.18, 0.1, 0.02), (0, -0.4, CAR_ROOF - 0.03)))
    return join("Int_Cabin", parts)


WHEEL_CENTRE = Vector((-0.42, 0.37, 0.93))
WHEEL_TILT = 62  # degrees about X: the wheel's face points at the driver


def steering_wheel():
    """Rim, three spokes, hub and column, built flat then tilted toward the driver."""
    bpy.ops.mesh.primitive_torus_add(major_radius=0.185, minor_radius=0.016, major_segments=18, minor_segments=4,
                                     location=(0, 0, 0))
    rim = bpy.context.active_object
    parts = [rim]
    hub = cyl("Hub", 0.06, 0.05, (0, 0, -0.01), rot=(0, 0, 0), verts=8)
    parts.append(hub)
    parts.append(box("Horn", (0.09, 0.07, 0.02), (0, 0, 0.02)))
    for a in (180, 0, 270):
        d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        parts.append(beam("Spoke", d * 0.05, d * 0.178, 0.05, 0.014, ref=(0, 0, 1) if a != 270 else (1, 0, 0)))
    parts.append(cyl("Column", 0.035, 0.32, (0, 0, -0.18), rot=(0, 0, 0), verts=8))
    parts.append(box("Stalk", (0.28, 0.02, 0.02), (0, 0.02, -0.09)))
    w = join("Int_SteeringWheel", parts)
    w.data.transform(Matrix.Rotation(math.radians(WHEEL_TILT), 4, "X"))
    w.location = WHEEL_CENTRE
    return w


def gauges():
    """Two ring gauges + needles + a centre display, facing the driver (cyan glow)."""
    parts = []
    face_rot = Matrix.Rotation(math.radians(-22 + 90), 4, "X")
    for gx in (-0.53, -0.31):
        r = cyl("Ring", 0.058, 0.01, (0, 0, 0), rot=(0, 0, 0), verts=16)
        cut(r, cyl("Hole", 0.049, 0.05, (0, 0, 0), rot=(0, 0, 0), verts=16))
        r.data.transform(face_rot)
        r.location = (gx, 0.588, 0.868)
        parts.append(r)
        n = box("Needle", (0.006, 0.006, 0.04), (0, 0, 0.0))
        n.data.transform(Matrix.Rotation(math.radians(-50 if gx < -0.4 else 35), 4, "Y"))
        n.data.transform(Matrix.Translation((0, 0, 0.018)))
        n.data.transform(face_rot)
        n.location = (gx, 0.586, 0.868)
        parts.append(n)
        for k in range(7):
            a = math.radians(-135 + k * 45)
            t = box("Tick", (0.004, 0.004, 0.01), (0, 0, 0))
            t.data.transform(Matrix.Translation((0, 0, 0.04)))
            t.data.transform(Matrix.Rotation(a, 4, "Y"))
            t.data.transform(face_rot)
            t.location = (gx, 0.588, 0.868)
            parts.append(t)
    d = box("Display", (0.08, 0.006, 0.035), (-0.42, 0.592, 0.872), rot=(-22, 0, 0))
    parts.append(d)
    return join("Glow_Gauges", parts)


def radio():
    parts = [box("Screen", (0.2, 0.008, 0.06), (0, 0.565, 0.77), rot=(-12, 0, 0))]
    for k in range(5):
        parts.append(box("Preset", (0.025, 0.008, 0.012), (-0.08 + k * 0.04, 0.552, 0.715), rot=(-12, 0, 0)))
    return join("Glow_Radio", parts)


def child_seat():
    """Rear-facing-free high-back booster on the passenger side of the bench (her seat)."""
    x, y = 0.42, -0.85
    parts = []
    base = box("Base", (0.42, 0.46, 0.15), (x, y + 0.02, 0.625))
    bevel(base, 0.03)
    parts.append(base)
    back = beam("Back", (x, -1.1, 0.62), (x, -1.18, 1.25), 0.4, 0.07)
    bevel(back, 0.02)
    parts.append(back)
    for sx in (1, -1):
        parts.append(beam("Wing", (x + sx * 0.2, -1.07, 0.66), (x + sx * 0.2, -1.12, 0.98), 0.04, 0.12, ref=(1, 0, 0)))
        parts.append(beam("HeadWing", (x + sx * 0.18, -1.12, 1.02), (x + sx * 0.18, -1.15, 1.24), 0.04, 0.16,
                          ref=(1, 0, 0)))
        parts.append(box("Arm", (0.05, 0.3, 0.05), (x + sx * 0.2, y + 0.02, 0.74)))
    return join("Int_ChildSeat", parts)


def build_family_car(wrecked=False):
    clear_scene()
    random.seed(7)
    tub = car_tub(wrecked)
    frame = car_greenhouse()
    ext = car_exterior_details()
    body = join("Body", [tub] + ext)
    frame = join("Frame", frame)
    cabin = car_interior(wrecked)
    sw = steering_wheel()
    kid = child_seat()
    glow = list(car_lights()) + [gauges(), radio()]
    if not wrecked:
        car_glass()
    wheels = []
    for suffix, pos in (("FL", (-0.8, 1.35, WHEEL_R)), ("FR", (0.8, 1.35, WHEEL_R)),
                        ("RL", (-0.8, -1.35, WHEEL_R)), ("RR", (0.8, -1.35, WHEEL_R))):
        wheels.append(place_wheel(suffix, pos, WHEEL_R, 0.22))
    empty("DriverEye", (-0.42, 0.0, 1.28))
    empty("BackSeat", (0.42, -0.85, 0.75))
    empty("DoorPoint", (-1.5, 0.1, 0.0))
    if wrecked:
        wreck_car([body, frame, cabin, kid] + glow, sw, wheels)


def _crush(v):
    """The rollover + T-bone: roof flattened and pushed sideways, passenger side caved in,
    the front crumpled. Smooth so panels crease where the bends are sharp."""
    x, y, z = v.x, v.y, v.z
    # Passenger side (the truck hit the right): a deep dent centred on the B pillar.
    side = max(0.0, (x - 0.2) / 0.72)
    dent = 0.34 * math.exp(-((y - 0.35) / 0.7) ** 2) * side ** 1.5 * max(0.0, 1.0 - abs(z - 0.75) * 0.6)
    x -= dent
    # Roof crushed down and racked toward the driver's side.
    h = max(0.0, (z - 0.98) / 0.6)
    z -= h * (0.2 + 0.07 * math.sin(y * 3.1) + 0.05 * math.sin(x * 4.0))
    x -= h * 0.18
    # Front crumple.
    f = max(0.0, y - 1.5)
    y -= f * 0.28
    z += f * 0.12 * math.sin(x * 5.0)
    # Rear quarter scrape.
    r = max(0.0, -y - 1.8)
    x += r * 0.12 * math.sin(z * 6.0)
    return Vector((x, y, z))


def _subdivide_for_crush(o, step=0.28):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for axis, lo, hi in ((Vector((0, 1, 0)), -2.3, 2.3), (Vector((0, 0, 1)), 0.25, 1.6), (Vector((1, 0, 0)), -0.9, 0.9)):
        k = lo
        while k <= hi:
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=axis * k, plane_no=axis)
            k += step
    bm.to_mesh(o.data)
    bm.free()


def wreck_car(objs, sw, wheels):
    for o in objs:
        if o.name.startswith("Glow_"):
            pass
        if o.name in ("Body", "Frame"):
            _subdivide_for_crush(o)
        mw = o.matrix_world
        inv = mw.inverted()
        for v in o.data.vertices:
            w = mw @ v.co
            v.co = inv @ _crush(w)
        # A little crumple noise on the shell (creases at the bends).
        if o.name in ("Body", "Frame"):
            for v in o.data.vertices:
                if random.random() < 0.4:
                    v.co += Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))) * 0.025
    # Steering wheel bent and a deflated airbag hanging off it.
    sw.rotation_euler = (math.radians(-10), math.radians(8), 0)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.16, location=WHEEL_CENTRE + Vector((0, -0.08, 0.02)))
    bag = bpy.context.active_object
    for v in bag.data.vertices:
        v.co *= random.uniform(0.6, 1.1)
        v.co.y *= 0.45
    bag.name = "Int_Airbag"
    bag.data.name = "Int_Airbag"
    # The front-right wheel is gone; the others are knocked off true.
    for pivot, w in wheels:
        if pivot.name == "Pivot_FR":
            bpy.data.objects.remove(w, do_unlink=True)
            bpy.data.objects.remove(pivot, do_unlink=True)
            continue
        pivot.rotation_euler = (0, random.uniform(-0.25, 0.25), random.uniform(-0.3, 0.3))
        pivot.location.x -= 0.08 if pivot.location.x > 0 else -0.04
    # Loose panels: the bonnet sprung, the rear bumper hanging.
    hood = box("Body_Bonnet", (1.6, 1.0, 0.03), (0.1, 1.7, 1.02), rot=(14, -6, 4))
    _subdivide_for_crush(hood, 0.25)
    for v in hood.data.vertices:
        v.co.z += 0.06 * math.sin(v.co.x * 4) + random.uniform(-0.015, 0.015)
    bump = box("Body_Bumper", (1.7, 0.14, 0.18), (-0.2, -2.3, 0.22), rot=(0, 18, 12))
    bevel(bump, 0.03)
    # Broken glass teeth left in the frames.
    shards = []
    for i in range(10):
        sx = random.choice((-1, 1))
        p = (sx * random.uniform(0.7, 0.85), random.uniform(-1.6, 0.7), random.uniform(0.9, 1.0))
        if sx > 0 and -1.35 < p[1] < -0.3:
            continue  # the torn-off door's opening stays clear
        shards.append(box("Shard", (0.008, random.uniform(0.06, 0.16), random.uniform(0.04, 0.12)), p,
                          rot=(random.uniform(-30, 30), 0, random.uniform(-20, 20))))
    for i in range(5):
        p = (random.uniform(-0.6, 0.6), random.uniform(0.7, 0.95), random.uniform(0.95, 1.05))
        shards.append(box("Shard", (random.uniform(0.06, 0.18), 0.008, random.uniform(0.04, 0.1)), p,
                          rot=(-50, random.uniform(-30, 30), 0)))
    join("Glow_Shards", shards)


# --- Black SUV ---------------------------------------------------------------

def build_suv():
    clear_scene()
    lower = extrude_x("Lower", [(2.48, 0.42), (2.6, 0.55), (2.6, 1.05), (2.48, 1.13), (1.4, 1.18),
                                (-2.5, 1.2), (-2.6, 1.1), (-2.6, 0.5), (-2.45, 0.42)], -1.0, 1.0)
    bevel(lower, 0.04, angle=30)
    for y in (1.62, -1.62):
        for sx in (1, -1):
            cut(lower, cyl("Arch", 0.52, 0.34, (sx * 1.06, y, 0.46), verts=12))
    cs = []
    for sx in (1, -1):
        for y in (1.33, 0.0, -1.2):
            cs.append(box("Seam", (0.03, 0.012, 0.62), (sx * 1.0, y, 0.83)))
        cs.append(box("Handle", (0.03, 0.16, 0.04), (sx * 1.005, 0.35, 1.05)))
        cs.append(box("Handle", (0.03, 0.16, 0.04), (sx * 1.005, -0.85, 1.05)))
    for k in range(4):
        cs.append(box("Grille", (1.0, 0.1, 0.03), (0, 2.62, 0.66 + k * 0.075)))
    cs.append(beam("BonnetLine", (-1.0, 1.42, 1.19), (1.0, 1.42, 1.19), 0.012, 0.05, ref=(0, 1, 0)))
    grooves(lower, cs)
    upper = extrude_x("Upper", [(1.4, 1.18), (0.6, 1.88), (-2.42, 1.95), (-2.56, 1.9), (-2.6, 1.18)], -0.92, 0.92)
    bevel(upper, 0.035, angle=30)
    # Tinted windows: recessed panes (the recess outlines read as the glass).
    ws = []
    ws.append(beam("Windscreen", (0, 1.38, 1.23), (0, 0.66, 1.85), 1.6, 0.04, ref=(1, 0, 0)))
    for sx in (1, -1):
        ws.append(box("WinF", (0.06, 0.85, 0.5), (sx * 0.93, 0.1, 1.58)))
        ws.append(box("WinM", (0.06, 1.0, 0.5), (sx * 0.93, -0.98, 1.58)))
        ws.append(box("WinR", (0.06, 0.8, 0.5), (sx * 0.93, -2.0, 1.58)))
    ws.append(box("WinBack", (1.5, 0.1, 0.5), (0, -2.6, 1.6)))
    grooves(upper, ws)
    parts = [lower, upper]
    # Push bar (bull bar) bolted to a heavy bumper.
    fb = box("FrontBumper", (2.06, 0.26, 0.3), (0, 2.62, 0.55))
    bevel(fb, 0.03)
    parts.append(fb)
    for sx in (1, -1):
        parts.append(beam("BarPost", (sx * 0.45, 2.8, 0.45), (sx * 0.45, 2.86, 1.18), 0.08, 0.08))
        parts.append(beam("BarStrut", (sx * 0.45, 2.82, 0.75), (sx * 0.8, 2.7, 0.45), 0.06, 0.06))
    parts.append(beam("BarTop", (-0.5, 2.86, 1.16), (0.5, 2.86, 1.16), 0.08, 0.08, ref=(0, 1, 0)))
    parts.append(beam("BarMid", (-0.5, 2.84, 0.85), (0.5, 2.84, 0.85), 0.06, 0.06, ref=(0, 1, 0)))
    parts.append(box("Skid", (0.9, 0.08, 0.32), (0, 2.82, 0.58)))
    # The blank emblem plate (the organisation's logo is TBD).
    parts.append(box("Emblem", (0.26, 0.03, 0.14), (0, 2.615, 0.92)))
    rb = box("RearBumper", (2.06, 0.2, 0.28), (0, -2.62, 0.55))
    bevel(rb, 0.03)
    parts.append(rb)
    parts.append(box("Spare", (0.7, 0.18, 0.7), (0, -2.72, 1.2)))
    for sx in (1, -1):
        parts.append(box("Step", (0.28, 2.0, 0.06), (sx * 1.08, -0.1, 0.48)))
        for y in (1.62, -1.62):
            parts.append(box("Flare", (0.12, 1.2, 0.1), (sx * 1.03, y, 0.98)))
        m = box("Mirror", (0.12, 0.1, 0.18), (sx * 1.12, 1.2, 1.32))
        bevel(m, 0.02)
        parts.append(m)
        parts.append(beam("MirrorArm", (sx * 0.95, 1.25, 1.28), (sx * 1.08, 1.2, 1.3), 0.05, 0.04, ref=(0, 1, 0)))
        parts.append(beam("RackRail", (sx * 0.72, 0.5, 2.02), (sx * 0.72, -2.3, 2.02), 0.05, 0.05))
        parts.append(box("TailLamp", (0.14, 0.04, 0.42), (sx * 0.85, -2.6, 1.0)))
    for y in (0.2, -1.2):
        parts.append(beam("RackBar", (-0.72, y, 2.03), (0.72, y, 2.03), 0.05, 0.04, ref=(0, 1, 0)))
    parts.append(box("Antenna", (0.02, 0.02, 0.5), (-0.4, -1.9, 2.2)))
    join("Body", parts)
    join("Glow_Strip", [box("Strip", (1.7, 0.03, 0.035), (0, 2.6, 1.0))])
    join("Glow_Head", [box("Head", (0.36, 0.03, 0.07), (sx * 0.74, 2.6, 0.88)) for sx in (1, -1)])
    for suffix, pos in (("FL", (-0.88, 1.62, 0.43)), ("FR", (0.88, 1.62, 0.43)),
                        ("RL", (-0.88, -1.62, 0.43)), ("RR", (0.88, -1.62, 0.43))):
        place_wheel(suffix, pos, 0.43, 0.3, spokes=6)
    empty("LampL", (-0.74, 2.62, 0.88))
    empty("LampR", (0.74, 2.62, 0.88))


# --- Motorcycle --------------------------------------------------------------

def build_motorcycle():
    clear_scene()
    fair = loft("Fairing", [
        (1.08, ring(0.05, 0.04, 0.72, 0.9)),
        (0.9, ring(0.17, 0.12, 0.5, 1.0)),
        (0.55, ring(0.19, 0.14, 0.42, 1.0)),
        (0.25, ring(0.14, 0.17, 0.55, 1.03)),
        (-0.1, ring(0.12, 0.15, 0.62, 0.98)),
        (-0.35, ring(0.11, 0.12, 0.72, 0.88)),
        (-0.7, ring(0.09, 0.09, 0.8, 0.98)),
        (-0.98, ring(0.03, 0.04, 0.9, 1.02)),
    ])
    bevel(fair, 0.012, angle=30)
    cut(fair, box("Intake", (0.5, 0.12, 0.08), (0, 1.0, 0.62)))
    parts = [fair]
    parts.append(beam("Screen", (0, 0.92, 1.0), (0, 0.68, 1.16), 0.26, 0.012))
    parts.append(box("Seat", (0.22, 0.42, 0.04), (0, -0.25, 0.9)))
    eng = box("Engine", (0.3, 0.46, 0.34), (0, 0.15, 0.42))
    for k in range(4):
        cut(eng, box("Fin", (0.4, 0.46, 0.015), (0, 0.15, 0.32 + k * 0.06)))
    parts.append(eng)
    for sx in (1, -1):
        parts.append(beam("Fork", (sx * 0.08, 0.72, 0.31), (sx * 0.08, 0.56, 0.95), 0.04, 0.04))
        parts.append(beam("Swingarm", (sx * 0.1, -0.7, 0.31), (sx * 0.1, -0.05, 0.42), 0.04, 0.07))
        parts.append(beam("ClipOn", (sx * 0.08, 0.6, 0.95), (sx * 0.3, 0.55, 0.93), 0.03, 0.03, ref=(0, 1, 0)))
        parts.append(beam("Peg", (sx * 0.12, -0.15, 0.42), (sx * 0.2, -0.15, 0.42), 0.03, 0.03, ref=(0, 1, 0)))
        parts.append(box("MirrorB", (0.07, 0.03, 0.04), (sx * 0.24, 0.78, 1.05)))
    parts.append(beam("Exhaust", (0.12, 0.05, 0.28), (0.16, -0.55, 0.6), 0.06, 0.06))
    parts.append(beam("Muffler", (0.16, -0.5, 0.58), (0.17, -0.85, 0.75), 0.1, 0.09))
    parts.append(box("Fender", (0.14, 0.4, 0.03), (0, 0.72, 0.66), rot=(-15, 0, 0)))
    parts.append(beam("Hugger", (0, -0.45, 0.66), (0, -0.82, 0.5), 0.14, 0.03))
    join("Body", parts)
    # Single red strip each side along the fairing to the tail, plus the tail light.
    strip = []
    for sx in (1, -1):
        strip.append(beam("Strip", (sx * 0.175, 0.85, 0.66), (sx * 0.155, 0.3, 0.8), 0.014, 0.014))
        strip.append(beam("Strip", (sx * 0.135, 0.3, 0.8), (sx * 0.085, -0.95, 0.95), 0.014, 0.014))
    strip.append(box("Tail", (0.08, 0.02, 0.03), (0, -0.99, 0.96)))
    join("Glow_Strip", strip)
    join("Glow_Head", [box("Head", (0.03, 0.02, 0.03), (sx * 0.03, 1.08, 0.81)) for sx in (1, -1)])
    build_rider()
    place_wheel("F", (0, 0.72, 0.31), 0.31, 0.12, spokes=3)
    place_wheel("R", (0, -0.7, 0.31), 0.31, 0.18, spokes=3)
    empty("LampF", (0, 1.1, 0.81))


def build_rider():
    """A crouched rider shape (angular, all black) tucked behind the screen."""
    parts = []
    hip = Vector((0, -0.28, 1.0))
    sh = Vector((0, 0.3, 1.3))
    torso = beam("Torso", hip, sh, 0.36, 0.24, ref=(1, 0, 0))
    bevel(torso, 0.04)
    parts.append(torso)
    for sx in (1, -1):
        knee = Vector((sx * 0.2, 0.15, 0.85))
        foot = Vector((sx * 0.18, -0.18, 0.47))
        parts.append(beam("Thigh", hip + Vector((sx * 0.11, 0, -0.03)), knee, 0.13, 0.14))
        parts.append(beam("Shin", knee, foot, 0.11, 0.11))
        parts.append(box("Boot", (0.1, 0.24, 0.08), foot + Vector((0, 0.05, -0.02))))
        elbow = Vector((sx * 0.27, 0.42, 1.08))
        grip = Vector((sx * 0.27, 0.56, 0.95))
        s = sh + Vector((sx * 0.18, -0.03, -0.02))
        parts.append(beam("UpperArm", s, elbow, 0.1, 0.1))
        parts.append(beam("Forearm", elbow, grip, 0.085, 0.085))
    head = box("Helmet", (0.25, 0.3, 0.25), (0, 0.48, 1.44))
    bevel(head, 0.06, segments=2)
    cut(head, box("VisorCut", (0.2, 0.1, 0.07), (0, 0.63, 1.45)))
    parts.append(head)
    parts.append(box("Hump", (0.24, 0.12, 0.1), (0, 0.32, 1.5)))
    join("Rider", parts)
    join("Glow_Visor", [box("Visor", (0.19, 0.02, 0.05), (0, 0.6, 1.45))])
    empty("RiderSeat", (0, -0.28, 0.92))


# --- Helicopter --------------------------------------------------------------

def build_helicopter():
    clear_scene()
    cab = loft("Cabin", [
        (2.7, ring(0.22, 0.18, -0.55, -0.05, 0.08)),
        (2.25, ring(0.75, 0.6, -0.95, 0.45, 0.25)),
        (1.4, ring(1.0, 0.85, -1.05, 0.95, 0.3)),
        (-0.6, ring(1.0, 0.85, -1.05, 1.0, 0.3)),
        (-1.6, ring(0.8, 0.62, -0.8, 0.95, 0.25)),
        (-2.35, ring(0.36, 0.3, -0.05, 0.75, 0.1)),
    ])
    bevel(cab, 0.04, angle=30)
    ws = [beam("Screen", (0, 2.6, -0.3), (0, 1.62, 0.85), 1.4, 0.06)]
    for sx in (1, -1):
        ws.append(box("Door", (0.08, 1.0, 0.75), (sx * 0.97, 0.75, 0.35)))
        ws.append(box("Rear", (0.08, 0.8, 0.55), (sx * 0.97, -0.6, 0.45)))
        ws.append(box("DoorSeam", (0.06, 1.25, 0.012), (sx * 1.0, 0.25, -0.35)))
        ws.append(box("DoorSeamV", (0.06, 0.012, 1.3), (sx * 1.0, -1.15, 0.1)))
    grooves(cab, ws)
    parts = [cab]
    boom = loft("Boom", [
        (-2.2, ring(0.3, 0.26, 0.15, 0.75)),
        (-7.6, ring(0.12, 0.1, 0.45, 0.68)),
    ])
    bevel(boom, 0.02, angle=30)
    parts.append(boom)
    fin = extrude_x("Fin", [(-7.0, 0.5), (-7.7, 0.5), (-8.15, 2.1), (-7.65, 2.1)], -0.05, 0.05)
    bevel(fin, 0.015, angle=30)
    parts.append(fin)
    parts.append(beam("Ventral", (0, -7.4, 0.5), (0, -7.75, 0.0), 0.06, 0.25))
    parts.append(box("Stab", (1.7, 0.4, 0.05), (0, -6.6, 0.58)))
    for sx in (1, -1):
        parts.append(box("StabEnd", (0.05, 0.4, 0.3), (sx * 0.85, -6.6, 0.62)))
    hump = loft("Hump", [
        (0.4, ring(0.45, 0.35, 0.95, 1.2)),
        (-0.2, ring(0.6, 0.45, 0.95, 1.42)),
        (-1.4, ring(0.55, 0.4, 0.9, 1.35)),
        (-2.0, ring(0.3, 0.2, 0.75, 1.0)),
    ])
    bevel(hump, 0.02, angle=30)
    for sx in (1, -1):
        cut(hump, box("Intake", (0.12, 0.35, 0.16), (sx * 0.52, -0.3, 1.2)))
    parts.append(hump)
    parts.append(cyl("Mast", 0.1, 0.4, (0, -0.3, 1.6), rot=(0, 0, 0), verts=8))
    for sx in (1, -1):
        skid = beam("Skid", (sx * 1.1, -1.9, -1.55), (sx * 1.1, 1.7, -1.55), 0.09, 0.09)
        parts.append(skid)
        parts.append(beam("SkidTip", (sx * 1.1, 1.7, -1.55), (sx * 1.1, 2.1, -1.35), 0.09, 0.09))
        for y in (1.0, -1.1):
            parts.append(beam("Strut", (sx * 0.62, y, -0.95), (sx * 1.1, y - 0.05, -1.52), 0.08, 0.08, ref=(0, 1, 0)))
        parts.append(box("Step", (0.2, 0.5, 0.04), (sx * 1.06, 0.7, -1.05)))
    parts.append(box("SpotHousing", (0.22, 0.25, 0.18), (0, 2.25, -0.98)))
    parts.append(box("Sensor", (0.3, 0.3, 0.25), (0.0, 1.6, -1.15)))
    join("Body", parts)
    strip = []
    for sx in (1, -1):
        strip.append(box("Strip", (0.03, 3.6, 0.04), (sx * 1.01, 0.3, -0.2)))
    join("Glow_Strip", strip)
    join("Glow_NavL", [box("Nav", (0.06, 0.08, 0.06), (-1.03, 1.3, -0.5))])
    join("Glow_NavR", [box("Nav", (0.06, 0.08, 0.06), (1.03, 1.3, -0.5))])
    join("Glow_Beacon", [box("Beacon", (0.08, 0.08, 0.06), (0, -8.0, 2.15))])
    # Rotors: separate objects with the origin at the hub.
    hub = Vector((0, -0.3, 1.85))
    rp = [cyl("RotorHub", 0.22, 0.14, (0, 0, 0), rot=(0, 0, 0), verts=8)]
    for k in range(4):
        a = k * math.tau / 4
        d = Vector((math.cos(a), math.sin(a), 0))
        rp.append(beam("Blade", d * 0.2, d * 6.3, 0.32, 0.04, ref=(-math.sin(a), math.cos(a), 0)))
        rp.append(beam("Grip", d * 0.12, d * 0.6, 0.12, 0.1, ref=(-math.sin(a), math.cos(a), 0)))
    rotor = join("MainRotor", rp)
    rotor.location = hub
    tp = [cyl("TailHub", 0.08, 0.1, (0, 0, 0), verts=8)]
    for k in range(2):
        a = k * math.pi
        d = Vector((0, math.cos(a), math.sin(a)))
        tp.append(beam("TBlade", d * 0.06, d * 0.85, 0.02, 0.14, ref=(1, 0, 0)))
    tail = join("TailRotor", tp)
    tail.location = (0.16, -7.75, 1.4)
    empty("Spot", (0, 2.35, -1.08))


# --- Armoured truck ----------------------------------------------------------

def build_armored_truck():
    clear_scene()
    cab = extrude_x("Cab", [(2.6, 0.9), (5.45, 0.9), (5.55, 1.9), (5.05, 3.1), (4.3, 3.55), (2.6, 3.55)], -1.45, 1.45)
    bevel(cab, 0.05, angle=30)
    for sx in (1, -1):
        cut(cab, box("Chamfer", (0.8, 0.8, 4.0), (sx * 1.62, 5.65, 2.0), rot=(0, 0, 45)))
        cut(cab, beam("RoofChamfer", (sx * 1.6, 2.4, 3.6), (sx * 1.6, 5.6, 3.6), 0.55, 0.55, ref=(1, 0, 1)))
    cs = []
    # Hollow cab (the crew shows through the glass): an inner profile 0.12 m in.
    cs.append(extrude_x("CabInner", [(2.72, 1.02), (5.33, 1.02), (5.42, 1.9), (4.95, 3.02), (4.27, 3.42),
                                     (2.72, 3.42)], -1.33, 1.33))
    # Armoured windscreen (two panes split by a centre post) and side windows, cut through.
    for sx in (1, -1):
        cs.append(beam("Screen", (sx * 0.62, 5.6, 1.98), (sx * 0.62, 5.08, 2.98), 1.08, 0.6))
        cs.append(box("SideWin", (0.6, 1.25, 0.62), (sx * 1.45, 4.05, 2.55)))
        cs.append(box("DoorSeam", (0.06, 0.012, 2.0), (sx * 1.45, 3.0, 2.0)))
        cs.append(box("DoorSeam", (0.06, 0.012, 2.0), (sx * 1.45, 4.6, 2.0)))
        cs.append(box("PlateLine", (0.06, 2.8, 0.012), (sx * 1.45, 4.0, 1.5)))
    grooves(cab, cs)
    cargo = box("Cargo", (3.0, 8.0, 2.8), (0, -1.55, 2.4))
    bevel(cargo, 0.09, angle=30)
    gs = []
    for sx in (1, -1):
        for k in range(8):
            gs.append(box("PlateV", (0.06, 0.02, 2.6), (sx * 1.5, -5.05 + k * 1.0, 2.4)))
        gs.append(box("PlateH", (0.06, 7.8, 0.02), (sx * 1.5, -1.55, 2.4)))
        gs.append(box("GunPort", (0.08, 0.3, 0.1), (sx * 1.5, -0.55, 2.0)))
    gs.append(box("DoorSplit", (0.02, 0.06, 2.6), (0, -5.55, 2.4)))
    gs.append(box("DoorH", (2.8, 0.06, 0.02), (0, -5.55, 3.0)))
    for k in range(4):
        gs.append(box("RoofPlate", (2.8, 0.02, 0.06), (0, -4.5 + k * 2.0, 3.8)))
    grooves(cargo, gs)
    parts = [cab, cargo]
    # Window frames: a proud rim round each opening so the glass reads.
    for sx in (1, -1):
        for a, b in (((sx * 0.08, 5.6, 1.98), (sx * 0.08, 5.08, 2.98)), ((sx * 1.16, 5.6, 1.98), (sx * 1.16, 5.08, 2.98))):
            parts.append(beam("ScreenPost", a, b, 0.08, 0.1))
        parts.append(box("WinFrameT", (0.06, 1.33, 0.06), (sx * 1.47, 4.05, 2.88)))
        parts.append(box("WinFrameB", (0.06, 1.33, 0.06), (sx * 1.47, 4.05, 2.22)))
    # Bolts along the plate seams.
    for sx in (1, -1):
        for k in range(8):
            for z in (1.2, 3.55):
                parts.append(box("Bolt", (0.06, 0.06, 0.06), (sx * 1.52, -5.3 + k * 1.0, z)))
    chassis = box("Chassis", (2.4, 10.6, 0.5), (0, -0.2, 0.8))
    parts.append(chassis)
    # Ram bumper: a V-plough across the front, its leading face 5.95 m ahead.
    ram = extrude_x("Ram", [(5.3, 0.35), (5.95, 0.55), (5.95, 1.35), (5.5, 1.62), (5.3, 1.62)], -1.62, 1.62)
    for sx in (1, -1):
        cut(ram, box("RamCorner", (0.9, 0.9, 3.0), (sx * 1.75, 6.1, 1.0), rot=(0, 0, 40)))
    bevel(ram, 0.03, angle=30)
    parts.append(ram)
    for rx in (-1.0, -0.35, 0.35, 1.0):
        parts.append(box("Rib", (0.1, 0.18, 0.75), (rx, 5.98, 0.95)))
    # Side skirts over the wheels, steps, tanks, mirrors, exhaust stack.
    for sx in (1, -1):
        skirt = box("Skirt", (0.1, 10.2, 0.75), (sx * 1.56, -0.1, 1.2))
        for wy in (4.1, -2.6, -4.05):
            cut(skirt, cyl("SkirtArch", 0.74, 0.4, (sx * 1.56, wy, 0.6), verts=12))
        bevel(skirt, 0.02, angle=30)
        parts.append(skirt)
        parts.append(box("Tank", (0.4, 1.0, 0.45), (sx * 1.25, 1.8, 0.75)))
        parts.append(box("Step", (0.3, 0.5, 0.05), (sx * 1.6, 3.5, 0.6)))
        m = box("Mirror", (0.08, 0.25, 0.45), (sx * 1.85, 5.0, 2.5))
        bevel(m, 0.02)
        parts.append(m)
        parts.append(beam("MirrorArm", (sx * 1.3, 5.0, 2.3), (sx * 1.8, 5.0, 2.4), 0.06, 0.06, ref=(0, 1, 0)))
        parts.append(box("EmblemPlate", (0.04, 0.9, 0.5), (sx * 1.53, -1.0, 2.95)))
    parts.append(cyl("Stack", 0.08, 1.4, (1.25, 2.75, 3.6), rot=(0, 0, 0), verts=8))
    parts.append(box("Hatch", (0.8, 0.8, 0.08), (0, 3.4, 3.59)))
    parts.append(box("Antenna", (0.03, 0.03, 1.2), (-1.0, 2.9, 4.15)))
    # Headlight bar on the cab roof.
    parts.append(beam("LightBar", (-1.3, 4.3, 3.78), (1.3, 4.3, 3.78), 0.14, 0.14, ref=(0, 1, 0)))
    for sx in (1, -1):
        parts.append(beam("BarPost", (sx * 1.1, 4.3, 3.52), (sx * 1.1, 4.3, 3.72), 0.06, 0.06))
    for sx in (1, -1):
        parts.append(box("LampBox", (0.5, 0.12, 0.3), (sx * 1.0, 5.52, 1.78)))
    join("Body", parts)
    truck_cab_interior()
    join("Glow_HeadBar", [box("Lamp", (0.3, 0.04, 0.1), (-1.05 + k * 0.42, 4.38, 3.78)) for k in range(6)])
    join("Glow_Head", [box("Head", (0.42, 0.04, 0.22), (sx * 1.0, 5.59, 1.78)) for sx in (1, -1)])
    join("Glow_Strip", [beam("Strip", (-1.4, 5.66, 1.56), (1.4, 5.66, 1.56), 0.05, 0.05, ref=(0, 0, 1))])
    for suffix, y in (("F", 4.1), ("M", -2.6), ("B", -4.05)):
        for sx, side in ((-1, "L"), (1, "R")):
            place_wheel(suffix + side, (sx * 1.25, y, 0.6), 0.6, 0.42, spokes=6, rim=0.55)
    empty("LampL", (-1.0, 5.65, 1.78))
    empty("LampR", (1.0, 5.65, 1.78))


def truck_cab_interior():
    """Two crew seats, the dash and a wheel (left-hand drive), the glass, and seat empties
    (DriverSeat / PassengerSeat: on the cushion, for the seated crew in ChaseDirector)."""
    parts = []
    for sx in (1, -1):
        x = sx * 0.62
        cush = box("Cushion", (0.62, 0.6, 0.14), (x, 3.55, 1.5))
        bevel(cush, 0.03, angle=30)
        parts.append(cush)
        back = beam("Back", (x, 3.2, 1.55), (x, 3.05, 2.45), 0.62, 0.14, ref=(1, 0, 0))
        bevel(back, 0.03)
        parts.append(back)
        parts.append(box("Pedestal", (0.4, 0.4, 0.42), (x, 3.55, 1.22)))
    dash = extrude_x("Dash", [(4.7, 1.02), (5.3, 1.02), (5.3, 2.05), (4.95, 2.1), (4.7, 1.9)], -1.3, 1.3)
    bevel(dash, 0.02, angle=30)
    parts.append(dash)
    parts.append(beam("Column", (-0.62, 4.85, 1.95), (-0.62, 4.5, 2.15), 0.07, 0.07))
    wheel_ = cyl("Wheel", 0.22, 0.04, (-0.62, 4.45, 2.18), rot=(62, 0, 0), verts=10)
    cut(wheel_, cyl("Hole", 0.17, 0.2, (-0.62, 4.45, 2.18), rot=(62, 0, 0), verts=10))
    parts.append(wheel_)
    parts.append(box("Bulkhead", (2.66, 0.08, 2.4), (0, 2.76, 2.22)))
    join("Int_Cab", parts)
    glass = []
    for sx in (1, -1):
        glass.append(beam("Screen", (sx * 0.62, 5.56, 1.98), (sx * 0.62, 5.04, 2.98), 1.0, 0.012))
        glass.append(box("SideWin", (0.012, 1.2, 0.6), (sx * 1.42, 4.05, 2.55)))
    join("Glass_Cab", glass)
    empty("DriverSeat", (-0.62, 3.6, 1.57))
    empty("PassengerSeat", (0.62, 3.6, 1.57))


# --- Main --------------------------------------------------------------------

BUILDERS = {
    "family_car": lambda: build_family_car(False),
    "family_car_wrecked": lambda: build_family_car(True),
    "suv": build_suv,
    "motorcycle": build_motorcycle,
    "helicopter": build_helicopter,
    "armored_truck": build_armored_truck,
}


def export(path):
    total = 0
    for o in bpy.data.objects:
        if o.type == "MESH":
            total += len(o.data.polygons)
            print(f"  {o.name}: {len(o.data.vertices)} verts, {len(o.data.polygons)} faces")
    print(f"  total faces {total}")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", path)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = args[0] if args else "assets/models/vehicles"
    names = args[1:] or list(BUILDERS)
    os.makedirs(out, exist_ok=True)
    for n in names:
        print("building", n)
        BUILDERS[n]()
        export(os.path.join(out, n + ".glb"))


main()
