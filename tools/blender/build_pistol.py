"""Builds Rhett's pistol + two cyberware hands (two-handed grip) and exports a GLB.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_pistol.py -- assets/models/pistol/pistol.glb

Axes: barrel points +Y in Blender (= -Z, "forward", in Godot after the glTF
Y-up conversion), up is +Z, x is right. Units: metres. Flat-shaded low poly.
Every object is unparented, so its node transform is in model space, and object
origins are the animation pivots (docs/specs/17-viewmodel.md):
  Gun, Slide, Trigger, Magazine          - pistol (lavender-white in Godot)
  HandR, IndexR, ArmR, SleeveR, GlowR    - right hand (index finger separate)
  HandL, ArmL, SleeveL, GlowL            - left support hand, pivot = PivotL
  Muzzle, Eject, PivotL                  - empties
"""
import math
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

GRIP_RAKE = -18.0
# Grip frame: origin at the grip centre, z along the grip, y toward the front strap.
GM = Matrix.Translation((0, 0.022, -0.078)) @ Euler((math.radians(GRIP_RAKE), 0, 0)).to_matrix().to_4x4()
GRIP_HALF = Vector((0.0145, 0.0235, 0.054))


# ---------------------------------------------------------------- primitives

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def box(name, size, loc, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o


def gbox(name, size, loc, rot=(0, 0, 0)):
    """Box placed in the grip frame (loc in grip space, rotation on top of the rake)."""
    o = box(name, size, (0, 0, 0), rot)
    o.matrix_world = GM @ Matrix.Translation(loc) @ o.matrix_world
    return o


def cyl(name, radius, depth, loc, rot=(90, 0, 0), verts=8):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc,
                                        rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    o.name = name
    return o


def apply_mods(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def bevel(o, width, segments=1, angle=40):
    m = o.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    apply_mods(o)


def cut(o, cutter):
    m = o.modifiers.new("Cut", "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.object = cutter
    m.solver = "EXACT"
    apply_mods(o)
    bpy.data.objects.remove(cutter, do_unlink=True)


def join(name, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.active_object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.name = name
    o.data.name = name
    for p in o.data.polygons:
        p.use_smooth = False
    return o


def set_pivot(o, m):
    """Moves the object origin to world matrix m without moving the geometry."""
    o.data.transform(m.inverted())
    o.matrix_world = m


def empty(name, loc):
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=loc)
    o = bpy.context.active_object
    o.name = name
    o.empty_display_size = 0.01
    return o


SHAPES = {
    "box": [(-1, -1), (1, -1), (1, 1), (-1, 1)],
    "oct": [(-0.62, -1), (0.62, -1), (1, -0.55), (1, 0.55), (0.62, 1), (-0.62, 1), (-1, 0.55), (-1, -0.55)],
    "pent": [(-1, -1), (1, -1), (1, 0.35), (0, 1), (-1, 0.35)],
    "hex": [(-1, -0.45), (-0.55, -1), (0.55, -1), (1, -0.45), (1, 0.6), (0, 1), (-1, 0.6)],
}


def loft(name, pts, secs, up=(0, 0, 1), shape="box", m=None):
    """Prism through points pts with half-size cross sections secs [(w, h)], capped.
    up is a hint for the section's 'top'; m (optional) maps the points to world."""
    m = m if m is not None else Matrix.Identity(4)
    pts = [Vector(p) for p in pts]
    up = Vector(up)
    sec = SHAPES[shape]
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = d.cross(up)
        if side.length < 1e-6:
            side = d.orthogonal()
        side.normalize()
        upv = side.cross(d).normalized()
        w, h = secs[i]
        rings.append([bm.verts.new(m @ (p + side * (u * w) + upv * (v * h))) for u, v in sec])
    n = len(sec)
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def seg(name, a, b, w, h, taper=0.88, end=0.72, cham=0.2, up=(0, 0, 1), shape="box", m=None):
    """One finger phalanx / limb segment: a tapered prism with chamfered ends."""
    a, b = Vector(a), Vector(b)
    pts = [a, a.lerp(b, cham), a.lerp(b, 1 - cham), b]
    secs = [(w * end, h * end), (w, h), (w * taper, h * taper), (w * taper * end, h * taper * end)]
    return loft(name, pts, secs, up, shape, m)


def finger(prefix, joints, width, m=GM, axis_up=None, gap=0.0016, taper=0.93, glow=None):
    """Phalanx chain through joints. Each segment's top faces away from the grip
    axis (radial), so the dorsal side reads as the outside of the wrap."""
    parts = []
    joints = [Vector(j) for j in joints]
    for i in range(len(joints) - 1):
        a, b = joints[i], joints[i + 1]
        d = (b - a).normalized()
        a2, b2 = a + d * gap, b - d * gap
        mid = (a + b) * 0.5
        radial = axis_up if axis_up is not None else Vector((mid.x, mid.y, 0.0))
        if radial.length < 1e-6:
            radial = Vector((0, 0, 1))
        radial = (radial - d * radial.dot(d)).normalized()
        w = width * (taper ** i)
        # Segment "up" = the vertical (grip axis) so the section is w wide along
        # the grip and h deep radially.
        parts.append(seg(f"{prefix}{i}", a2, b2, w * 0.52, w * 0.46, taper=0.9,
                         end=0.7 if i < len(joints) - 2 else 0.55, up=radial, shape="pent", m=m))
        if glow is not None and i < len(joints) - 2:
            lift = radial * (w * 0.46 * 0.95 + 0.0004)
            glow.append(seg(f"{prefix}Ridge{i}", a.lerp(b, 0.24) + lift, a.lerp(b, 0.74) + lift,
                            0.0011, 0.0008, taper=1.0, end=1.0, up=radial, m=m))
    return parts


# ---------------------------------------------------------------- pistol

def build_gun():
    parts = []
    frame = box("Frame", (0.024, 0.165, 0.02), (0, 0.083, -0.026))
    bevel(frame, 0.002)
    parts.append(frame)
    rail = box("Rail", (0.02, 0.045, 0.006), (0, 0.145, -0.039))
    for i in range(3):
        cut(rail, box("RailSlot", (0.03, 0.004, 0.004), (0, 0.13 + i * 0.014, -0.041)))
    parts.append(rail)
    # Barrel: crown with a bore at the front, hood visible through the port.
    barrel = cyl("Barrel", 0.0072, 0.016, (0, 0.19, 0.002), verts=10)
    cut(barrel, cyl("Bore", 0.0042, 0.04, (0, 0.19, 0.002), verts=10))
    parts.append(barrel)
    parts.append(box("Hood", (0.0125, 0.036, 0.009), (0, 0.092, 0.006)))
    # Trigger guard (squared "D").
    parts.append(box("GuardBottom", (0.011, 0.05, 0.006), (0, 0.075, -0.06)))
    parts.append(box("GuardFront", (0.011, 0.006, 0.03), (0, 0.098, -0.047), rot=(-12, 0, 0)))
    # Grip: raked, side grooves, an open mag well, beavertail and hammer.
    grip = gbox("Grip", (0.029, 0.047, 0.108), (0, 0, 0))
    bevel(grip, 0.004)
    for i in range(6):
        for side in (-1, 1):
            cut(grip, gbox("GripGroove", (0.004, 0.06, 0.003), (side * 0.0148, 0.0, -0.04 + i * 0.013)))
    cut(grip, gbox("Well", (0.022, 0.037, 0.07), (0, -0.001, -0.06)))
    parts.append(grip)
    parts.append(box("Beavertail", (0.024, 0.02, 0.008), (0, -0.006, -0.03), rot=(25, 0, 0)))
    parts.append(box("Hammer", (0.008, 0.01, 0.012), (0, -0.003, 0.004), rot=(20, 0, 0)))
    parts.append(box("SlideStop", (0.004, 0.018, 0.005), (-0.0135, 0.07, -0.02)))
    return join("Gun", parts)


def build_slide():
    slide = box("Slide", (0.026, 0.19, 0.032), (0, 0.095, 0.0))
    bevel(slide, 0.003)
    for i in range(7):
        for side in (-1, 1):
            cut(slide, box("Serration", (0.006, 0.0018, 0.024), (side * 0.0135, 0.014 + i * 0.0042, 0.002)))
    for i in range(4):
        for side in (-1, 1):
            cut(slide, box("FrontSerr", (0.006, 0.0018, 0.018), (side * 0.0135, 0.152 + i * 0.0045, 0.004)))
    cut(slide, box("Port", (0.014, 0.034, 0.012), (0.008, 0.093, 0.013)))
    cut(slide, box("TopCut", (0.012, 0.05, 0.006), (0, 0.128, 0.017)))
    front = box("FrontSight", (0.0045, 0.006, 0.006), (0, 0.181, 0.019))
    rear = box("RearSight", (0.022, 0.007, 0.007), (0, 0.009, 0.0195))
    cut(rear, box("Notch", (0.0045, 0.02, 0.006), (0, 0.009, 0.0235)))
    return join("Slide", [slide, front, rear])


def build_trigger():
    t = box("Trigger", (0.005, 0.007, 0.02), (0, 0.074, -0.045), rot=(-18, 0, 0))
    t = join("Trigger", [t])
    set_pivot(t, Matrix.Translation((0, 0.077, -0.036)))
    return t


def build_magazine():
    body = gbox("MagBody", (0.0205, 0.035, 0.098), (0, -0.001, -0.005))
    base = gbox("MagBase", (0.031, 0.052, 0.009), (0, -0.001, -0.058))
    bevel(base, 0.002)
    round_ = gbox("Round", (0.008, 0.024, 0.008), (0, 0.002, 0.046))
    mag = join("Magazine", [body, base, round_])
    set_pivot(mag, GM @ Matrix.Translation((0, 0, -0.054)))
    return mag


# ---------------------------------------------------------------- hands

def hand_back(prefix, path, secs, out, glow):
    """Back of a hand in the grip frame: a ridged metacarpal shell from the wrist
    to the knuckle line, two overlapping armour plates and a glow seam between
    them. out = the dorsal direction. Returns mesh parts; adds glow to glow."""
    out = Vector(out).normalized()
    path = [Vector(p) for p in path]
    parts = [loft(f"{prefix}Back", path, secs, up=out, shape="hex", m=GM)]
    lift = [out * (h + 0.0035) for _, h in secs]
    p0 = [path[0].lerp(path[1], 0.25) + lift[0], path[1] + lift[1]]
    p1 = [path[1].lerp(path[2], 0.05) + lift[1] * 1.15, path[2].lerp(path[1], 0.12) + lift[2] * 1.15]
    parts.append(loft(f"{prefix}Plate0", p0, [(secs[0][0] * 0.95, 0.0032), (secs[1][0] * 0.88, 0.0032)],
                      up=out, shape="hex", m=GM))
    parts.append(loft(f"{prefix}Plate1", p1, [(secs[1][0] * 0.92, 0.0034), (secs[2][0] * 0.86, 0.0034)],
                      up=out, shape="hex", m=GM))
    seam = path[1].lerp(path[2], 0.02) + lift[1] * 1.05
    side = (path[2] - path[1]).normalized().cross(out).normalized()
    glow.append(loft(f"{prefix}Seam", [seam - side * secs[1][0] * 0.75, seam + side * secs[1][0] * 0.75],
                     [(0.0016, 0.0011), (0.0016, 0.0011)], up=out, m=GM))
    # Cyber node on the back of the hand: a hex ring with a glowing core.
    c = (p0[0] + p0[1]) * 0.5 + out * 0.0034
    orient = GM @ Matrix.Translation(c) @ out.to_track_quat("Z", "Y").to_matrix().to_4x4()
    ring = cyl(f"{prefix}Node", 0.0068, 0.0032, (0, 0, 0), verts=6)
    ring.matrix_world = orient @ Matrix.Translation((0, 0, 0.003))
    parts.append(ring)
    core = cyl(f"{prefix}NodeCore", 0.0036, 0.0036, (0, 0, 0), verts=6)
    core.matrix_world = orient @ Matrix.Translation((0, 0, 0.0045))
    glow.append(core)
    return parts


def knuckle_guard(name, at, along, out, w):
    """Small ridged guard over a knuckle (grip frame)."""
    at, along, out = Vector(at), Vector(along).normalized(), Vector(out).normalized()
    return seg(name, at - along * 0.007, at + along * 0.009, w * 0.5, 0.0045, taper=0.85, end=0.7,
               cham=0.3, up=out, shape="hex", m=GM)


FINGER_Z_R = (0.020, 0.0015, -0.0165)
FINGER_W_R = (0.0168, 0.0162, 0.0145)


def build_hand_r(glow):
    parts = []
    # Middle, ring, little: knuckle on the right-rear, along the right side,
    # across the front strap, tip on the left side.
    for k, (z, w) in enumerate(zip(FINGER_Z_R, FINGER_W_R)):
        s = 1.0 - 0.07 * k
        joints = [(0.031, -0.010 * s, z), (0.0265, 0.034, z), (-0.004, 0.0375, z - 0.001),
                  (-0.0235, 0.024 - 0.002 * k, z - 0.002)]
        parts += finger(f"R{k}", joints, w)
        parts.append(knuckle_guard(f"KgR{k}", (0.041, -0.009 * s, z), (0, 1, 0), (1, 0, 0), w))
    parts.append(knuckle_guard("KgR3", (0.04, -0.012, 0.036), (0, 1, 0), (1, 0, 0), 0.017))
    # Palm against the grip's right side + heel around the back strap.
    parts.append(gbox("Palm", (0.017, 0.044, 0.068), (0.024, -0.024, 0.004)))
    parts.append(gbox("Heel", (0.036, 0.024, 0.062), (0.007, -0.041, -0.014), rot=(0, 0, 18)))
    parts.append(gbox("Web", (0.032, 0.026, 0.02), (0.012, -0.03, 0.044), rot=(0, 0, 10)))
    parts += hand_back("R", [(0.016, -0.068, 0.0), (0.03, -0.037, 0.006), (0.034, -0.012, 0.01)],
                       [(0.023, 0.012), (0.031, 0.011), (0.033, 0.010)], (1, 0, 0.9), glow)
    # Thumb (world space): web -> along the left side of the frame, under the slide.
    parts += finger("ThumbR", [(-0.002, -0.018, -0.024), (-0.021, 0.008, -0.021),
                               (-0.0235, 0.04, -0.0195), (-0.023, 0.064, -0.019)],
                    0.0185, m=Matrix.Identity(4), axis_up=Vector((-1, 0, 0.5)), glow=glow)
    return join("HandR", parts)


def build_index_r():
    """Index finger on the trigger; pivot at the knuckle so it can curl."""
    joints = [(0.03, 0.022, -0.04), (0.025, 0.06, -0.043), (0.010, 0.083, -0.047), (0.001, 0.084, -0.057)]
    parts = finger("IndexR", joints, 0.0165, m=Matrix.Identity(4), axis_up=Vector((1, 0, 0.6)))
    idx = join("IndexR", parts)
    set_pivot(idx, Matrix.Translation(joints[0]))
    return idx


FINGER_Z_L = (0.026, 0.0085, -0.009, -0.0255)


def build_hand_l(glow):
    parts = []
    # Fingers cup the right hand: knuckle on the left-front, across the front
    # over the right fingers, tips curling onto the right side.
    for k, z in enumerate(FINGER_Z_L):
        w = 0.0166 - 0.0007 * k
        joints = [(-0.045, 0.026, z), (-0.026, 0.0535, z), (0.012, 0.055, z - 0.001),
                  (0.0395, 0.039, z - 0.002)]
        if k == 3:
            joints = joints[:3] + [(0.033, 0.045, z - 0.002)]
        parts += finger(f"L{k}", joints, w, glow=glow if k == 0 else None)
        parts.append(knuckle_guard(f"KgL{k}", (-0.054, 0.024, z), (0.55, 0.85, 0), (-0.85, 0.55, 0), w))
        glow.append(gbox(f"KdotL{k}", (0.0012, 0.007, 0.0022), (-0.054 - 0.85 * 0.0049, 0.025 + 0.55 * 0.0049, z),
                         rot=(0, 0, -33)))
    # Palm against the left side over the right fingertips; heel down to the wrist.
    parts.append(gbox("PalmL", (0.016, 0.06, 0.07), (-0.04, -0.004, 0.0)))
    parts.append(gbox("FillL", (0.028, 0.036, 0.064), (-0.029, -0.024, -0.004)))
    parts += hand_back("L", [(-0.05, -0.05, -0.036), (-0.05, -0.012, -0.008), (-0.047, 0.02, 0.0)],
                       [(0.022, 0.012), (0.033, 0.011), (0.036, 0.010)], (-1, 0, 0), glow)
    # Thumb (world space): forward along the left side, under the right thumb.
    base = GM @ Vector((-0.044, 0.012, 0.034))
    parts += finger("ThumbL", [base, (-0.028, 0.062, -0.041), (-0.0255, 0.09, -0.0395),
                               (-0.024, 0.11, -0.039)],
                    0.0185, m=Matrix.Identity(4), axis_up=Vector((-1, 0, 0.3)), glow=glow)
    return join("HandL", parts)


# ---------------------------------------------------------------- arms

def build_arm(side, wrist, elbow, outward):
    """Cyber forearm: wrist collar, forearm core, raised armour plates with seams,
    an accent line + port (Glow), and the jacket sleeve. Returns (arm, sleeve, glow)."""
    s = "R" if side > 0 else "L"
    wrist, elbow = Vector(wrist), Vector(elbow)
    d = (elbow - wrist).normalized()
    length = (elbow - wrist).length
    up = Vector((0, 0, 1))
    sidev = d.cross(up).normalized()
    upv = sidev.cross(d).normalized()
    out = Vector(outward).normalized()

    def at(t, lateral=0.0, lift=0.0):
        return wrist + d * (length * t) + sidev * lateral + upv * lift

    arm = []
    arm.append(seg(f"Collar{s}", at(0.0), at(0.09), 0.022, 0.02, taper=1.08, end=0.85, shape="oct"))
    arm.append(seg(f"Fore{s}", at(0.07), at(0.47), 0.024, 0.022, taper=1.25, end=0.9, cham=0.08, shape="oct"))
    # Armour plates on top (two segments with a seam) and on the outer side.
    for i, (t0, t1) in enumerate(((0.11, 0.26), (0.28, 0.44))):
        w0 = 0.018 + 0.006 * t0
        arm.append(seg(f"PlateTop{s}{i}", at(t0, lift=0.026 + 0.008 * t0), at(t1, lift=0.026 + 0.008 * t1),
                       w0, 0.0035, taper=1.1, end=0.8, cham=0.12))
        lat = side * (0.029 + 0.008 * t0)
        arm.append(seg(f"PlateSide{s}{i}", at(t0 + 0.02, lateral=lat), at(t1 - 0.02, lateral=lat * 1.06),
                       0.0035, 0.015, taper=1.1, end=0.8, cham=0.12))
    # Inner piston / cable bundle on the underside.
    arm.append(seg(f"Piston{s}", at(0.1, lateral=-side * 0.012, lift=-0.024),
                   at(0.42, lateral=-side * 0.016, lift=-0.029), 0.006, 0.006, taper=1.2, shape="hex"))
    arm.append(cyl(f"PortRing{s}", 0.0085, 0.006, (0, 0, 0)))
    ring = arm[-1]
    ring.matrix_world = Matrix.Translation(at(0.045, lift=0.0) - out * 0.0) @ \
        out.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Translation((0, 0, 0.0225))
    arm_o = join(f"Arm{s}", arm)

    # Jacket sleeve: cuff + a slightly creased tube.
    sl = []
    sl.append(seg(f"Cuff{s}", at(0.43), at(0.52), 0.041, 0.038, taper=1.03, end=0.95, cham=0.15, shape="oct"))
    pts = [at(0.51), at(0.68, lift=0.004), at(0.88, lateral=side * 0.004), at(1.25, lift=-0.01)]
    sl.append(loft(f"Tube{s}", pts, [(0.041, 0.038), (0.046, 0.041), (0.044, 0.043), (0.05, 0.047)],
                   shape="oct"))
    sl.append(seg(f"Seam{s}", at(0.56, lift=0.04), at(1.1, lift=0.047), 0.004, 0.003, taper=1.0))
    sleeve_o = join(f"Sleeve{s}", sl)

    # Glow: accent line along the plates + the port core.
    gl = []
    lat = side * 0.018
    gl.append(seg(f"Line{s}", at(0.1, lateral=lat, lift=0.027), at(0.42, lateral=lat * 1.15, lift=0.03),
                  0.0011, 0.0009, taper=1.0, end=1.0))
    # Glowing band around the wrist, just past the collar.
    gl.append(loft(f"Band{s}", [at(0.098), at(0.108)], [(0.0262, 0.024), (0.0264, 0.0242)], shape="oct"))
    core = cyl(f"PortCore{s}", 0.0045, 0.004, (0, 0, 0))
    core.matrix_world = Matrix.Translation(at(0.045)) @ out.to_track_quat("Z", "Y").to_matrix().to_4x4() \
        @ Matrix.Translation((0, 0, 0.0255))
    gl.append(core)
    return arm_o, sleeve_o, gl


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "pistol.glb"
    clear_scene()
    build_gun()
    build_slide()
    build_trigger()
    build_magazine()
    hand_glow_r, hand_glow_l = [], []
    build_hand_r(hand_glow_r)
    build_index_r()
    hl = build_hand_l(hand_glow_l)

    wrist_r = GM @ Vector((0.014, -0.07, 0.0))
    _, _, glow_r = build_arm(1, wrist_r, (0.10, -0.37, -0.2), (0.2, 0.0, 1.0))
    wrist_l = GM @ Vector((-0.048, -0.05, -0.035))
    arm_l, sleeve_l, glow_l = build_arm(-1, wrist_l, (-0.17, -0.35, -0.26), (-0.6, 0.0, 1.0))
    glow_r += hand_glow_r
    glow_l += hand_glow_l
    join("GlowR", glow_r)
    gl = join("GlowL", glow_l)

    pivot = empty("PivotL", wrist_l)
    for o in (hl, arm_l, sleeve_l, gl):
        set_pivot(o, Matrix.Translation(wrist_l))
    empty("Muzzle", (0, 0.199, 0.002))
    empty("Eject", (0.016, 0.093, 0.013))
    _ = pivot
    for o in bpy.data.objects:
        if o.type == "MESH":
            print(f"{o.name}: {len(o.data.vertices)} verts, {len(o.data.polygons)} faces")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", out)


if __name__ == "__main__":
    main()
