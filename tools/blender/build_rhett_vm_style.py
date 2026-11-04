"""STYLE TEST (preview only, not used in game): a full-body Rhett in the design language of
his first-person viewmodel arms (build_pistol.py build_arm / hand_back / knuckle_guard,
build_weapons.py build_blade's fist and claw housing), scaled up to a whole person.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_rhett_vm_style.py -- \
      assets/models/characters/rhett_vm_style.glb

Hard-surface, low-poly, faceted: chamfered prism segments (bp.seg / bp.loft with oct, hex and
pent sections), raised armour plates with seams, small gaps between pieces. Blender is Z-up
facing +Y (Godot -Z); metres; Rhett is ~1.84 m to the crown of the head, unrigged and posed
(calm stand, arms relaxed, left hand a loose fist). Shown in scenes/dev/rhett_vm_style.tscn.

Objects (the dev scene colours them by name, like Weapon._part_color):
  Head, Neck, Torso, LegR/L, BootR/L, ArmR/L, HandR/L     - body / cyberware (cyan lines)
  CoatUpper, CoatSkirt, CoatBand, Lapels, Collar, Epaulettes, SleeveR/L, Hat - duster + fedora
                                                            (violet lines)
  Glow   - small cyan glow accents (visor slit, ports, seams, knuckle dashes, claw slit...)
  GlowV  - small violet glow accents on the coat and hat
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_pistol as bp  # noqa: E402

bp.SHAPES["head"] = [(0, 1), (0.55, 0.88), (1, 0.35), (1, -0.45), (0.6, -1), (-0.6, -1), (-1, -0.45),
                     (-1, 0.35), (-0.55, 0.88)]

GLOW = []   # cyan accents
GLOWV = []  # violet accents
HAND_SCALE = 1.1

# Joints (Blender space, Rhett's right = +X).
J = {
    "shR": Vector((0.222, 0.0, 1.455)), "shL": Vector((-0.222, 0.0, 1.455)),
    "elR": Vector((0.268, -0.024, 1.17)), "elL": Vector((-0.265, -0.028, 1.175)),
    "wrR": Vector((0.292, 0.03, 0.912)), "wrL": Vector((-0.286, 0.04, 0.918)),
    "hipR": Vector((0.095, 0.0, 0.93)), "hipL": Vector((-0.095, 0.0, 0.93)),
    "knR": Vector((0.1, 0.012, 0.5)), "knL": Vector((-0.125, 0.04, 0.505)),
    "anR": Vector((0.105, -0.01, 0.095)), "anL": Vector((-0.15, 0.03, 0.095)),
}
FOOT_YAW = {"R": -6.0, "L": 14.0}


# ---------------------------------------------------------------- helpers

def purge():
    bp.clear_scene()
    for coll in (bpy.data.meshes, bpy.data.objects):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)


def mesh_obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def vloft(name, rings, shape="oct", caps=True):
    """Stack of horizontal sections: rings = [(z, half_w, half_d, cx, cy)], shape points
    (u, v) with v = +1 at the front (+Y). Capped prism."""
    sec = bp.SHAPES[shape]
    bm = bmesh.new()
    rows = []
    for z, hw, hd, cx, cy in rings:
        rows.append([bm.verts.new((cx + u * hw, cy + v * hd, z)) for u, v in sec])
    n = len(sec)
    for a, b in zip(rows, rows[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if caps:
        bm.faces.new(rows[0])
        bm.faces.new(list(reversed(rows[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, bm)


def solidify(o, t):
    m = o.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = t
    m.offset = 0.0
    m.use_even_offset = True
    bp.apply_mods(o)
    return o


def grid(name, rows, thick):
    """Open surface through rows of points (same count per row), solidified."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rows]
    for a, b in zip(vs, vs[1:]):
        for k in range(len(a) - 1):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return solidify(mesh_obj(name, bm), thick)


# Octagonal coat section, walked from the front centre toward Rhett's right (+X), round the
# back, to the front centre again. (0, -1) is kept as a vertex for the back seam.
OCT = [(0, 1), (0.62, 1), (1, 0.55), (1, -0.55), (0.62, -1), (0, -1), (-0.62, -1), (-1, -0.55),
       (-1, 0.55), (-0.62, 1), (0, 1)]
S = [0.0]
for _p, _q in zip(OCT, OCT[1:]):
    S.append(S[-1] + math.dist(_p, _q))
PERIM = S[-1]
S_FRONT_R, S_SIDE_R0, S_SIDE_R1, S_BACK = S[1], S[2], S[3], S[5]


def oct_at(s):
    s = s % PERIM
    for i in range(len(S) - 1):
        if S[i] <= s <= S[i + 1]:
            t = (s - S[i]) / (S[i + 1] - S[i])
            (u0, v0), (u1, v1) = OCT[i], OCT[i + 1]
            return u0 + (u1 - u0) * t, v0 + (v1 - v0) * t
    return OCT[0]


def arc(s0, s1):
    """Section points from perimeter position s0 to s1 (s1 > s0), corners included."""
    pts = [oct_at(s0)]
    for i in range(1, len(S) - 1):
        for k in (0, 1):
            sv = S[i] + k * PERIM
            if s0 + 1e-6 < sv < s1 - 1e-6:
                pts.append((sv, OCT[i]))
    inner = [p for _, p in sorted(pts[1:])]
    return [pts[0]] + inner + [oct_at(s1)]


def to_world(uv, ring, push=0.0):
    z, hw, hd, cx, cy = ring[:5]
    u, v = uv
    p = Vector((cx + u * hw, cy + v * hd, z))
    if push:
        r = Vector((u * hd, v * hw, 0.0))
        if r.length > 1e-6:
            p += r.normalized() * push
    return p


def sheet(name, rings, s_of_ring, thick, push=0.0):
    """Coat sheet over rings [(z, hw, hd, cx, cy, ...)]; s_of_ring(ring) -> (s0, s1)."""
    rows = []
    for rg in rings:
        s0, s1 = s_of_ring(rg)
        rows.append([to_world(uv, rg, push) for uv in arc(s0, s1)])
    n = {len(r) for r in rows}
    assert len(n) == 1, f"{name}: rows differ {n}"
    return grid(name, rows, thick)


def lerp_ring(rings, z):
    for a, b in zip(rings, rings[1:]):
        if min(a[0], b[0]) <= z <= max(a[0], b[0]):
            t = (z - a[0]) / (b[0] - a[0])
            return tuple(p + (q - p) * t for p, q in zip(a, b))
    raise ValueError(z)


def frame(origin, y_axis, z_hint, scale=1.0):
    """Local frame: +Y along y_axis, +Z toward z_hint, X = Y x Z."""
    y = Vector(y_axis).normalized()
    z = Vector(z_hint)
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed().to_4x4()
    return Matrix.Translation(origin) @ m @ Matrix.Scale(scale, 4)


def place(objs, m):
    for o in objs:
        o.matrix_world = m @ o.matrix_world
    return objs


def glow_box(size, loc, m=None, rot=(0, 0, 0), violet=False):
    o = bp.box("G", size, loc, rot)
    if m is not None:
        o.matrix_world = m @ o.matrix_world
    (GLOWV if violet else GLOW).append(o)
    return o


# ---------------------------------------------------------------- head

HEAD = [
    (1.572, 0.036, 0.046, 0.0, 0.032),
    (1.60, 0.058, 0.075, 0.0, 0.02),
    (1.635, 0.072, 0.095, 0.0, 0.006),
    (1.69, 0.079, 0.103, 0.0, 0.0),
    (1.74, 0.08, 0.105, 0.0, -0.005),
    (1.80, 0.072, 0.098, 0.0, -0.01),
    (1.838, 0.044, 0.064, 0.0, -0.012),
]


def head_point(z, u, v, push=0.0):
    rg = lerp_ring(HEAD, z)
    return to_world((u, v), rg, push)


def build_head():
    parts = [vloft("HeadShell", HEAD, "head")]
    # Visor: a raised band across the eyes with a glowing slit (the claw housing's slit).
    z = 1.705
    path = [(-1, 0.1), (-1, 0.35), (-0.55, 0.88), (0, 1), (0.55, 0.88), (1, 0.35), (1, 0.1)]
    band = [head_point(z, u, v, 0.006) for u, v in path]
    parts.append(bp.loft("Visor", band, [(0.0062, 0.019)] * len(band), up=(0, 0, 1)))
    slit = [head_point(z - 0.002, u, v, 0.0135) for u, v in path[1:-1]]
    slit[0] = slit[0].lerp(slit[1], 0.25)
    slit[-1] = slit[-1].lerp(slit[-2], 0.25)
    GLOW.append(bp.loft("VisorSlit", slit, [(0.0026, 0.0055)] * len(slit), up=(0, 0, 1)))
    # Brow plate over the visor and a chin guard (knuckle-guard style hex segs).
    parts.append(bp.seg("Brow", head_point(1.738, 0, 1, 0.004) + Vector((0, -0.002, 0.0)),
                        head_point(1.775, 0, 0.95, 0.002), 0.06, 0.006, taper=0.8, end=0.75, cham=0.3,
                        up=(0, 1, 0.3), shape="hex"))
    # Jaw plates (the hand_back plates) on each cheek, and temple ports (hex ring + core).
    for s in (1, -1):
        a = head_point(1.675, s * 1, 0.25, 0.004)
        b = head_point(1.615, s * 0.95, 0.55, 0.004)
        parts.append(bp.seg(f"Jaw{s}", a, b, 0.024, 0.005, taper=0.8, end=0.75, cham=0.25,
                            up=(s, 0.2, 0), shape="hex"))
        c = head_point(1.745, s * 1, -0.1, 0.0)
        orient = Matrix.Translation(c) @ Vector((s, 0, 0)).to_track_quat("Z", "Y").to_matrix().to_4x4()
        ring = bp.cyl(f"Port{s}", 0.017, 0.007, (0, 0, 0), verts=6)
        ring.matrix_world = orient @ Matrix.Translation((0, 0, 0.003))
        parts.append(ring)
        core = bp.cyl(f"PortCore{s}", 0.008, 0.008, (0, 0, 0), verts=6)
        core.matrix_world = orient @ Matrix.Translation((0, 0, 0.0055))
        GLOW.append(core)
    head = bp.join("Head", parts)
    # A touch larger than the measured head so it holds its own inside the tall collar.
    sc = Matrix.Translation((0, 0, 1.58)) @ Matrix.Scale(1.05, 4) @ Matrix.Translation((0, 0, -1.58))
    head.data.transform(sc)
    for g in GLOW:
        g.matrix_world = sc @ g.matrix_world
    # Neck: an oct segment with a wrist-style collar and glow band.
    neck = [bp.seg("NeckCore", (0, 0.0, 1.49), (0, 0.016, 1.6), 0.044, 0.048, taper=0.95, end=0.9, cham=0.1,
                   up=(0, 1, 0), shape="oct")]
    neck.append(bp.seg("NeckCollar", (0, 0.002, 1.5), (0, 0.006, 1.535), 0.054, 0.058, taper=1.0, end=0.88,
                       cham=0.2, up=(0, 1, 0), shape="oct"))
    GLOW.append(bp.loft("NeckBand", [Vector((0, 0.008, 1.545)), Vector((0, 0.009, 1.552))],
                        [(0.0455, 0.0495), (0.0455, 0.0495)], up=(0, 1, 0), shape="oct"))
    bp.join("Neck", neck)


# ---------------------------------------------------------------- torso

def build_torso():
    rings = [(0.92, 0.14, 0.095, 0, 0), (1.0, 0.15, 0.1, 0, 0), (1.15, 0.14, 0.095, 0, 0.004),
             (1.3, 0.165, 0.104, 0, 0.008), (1.43, 0.172, 0.098, 0, 0.004), (1.52, 0.1, 0.075, 0, 0)]
    parts = [vloft("TorsoCore", rings, "oct")]
    # Chest armour: two overlapping plates with a glowing seam between (hand_back, scaled up).
    parts.append(bp.seg("Chest0", (0, 0.112, 1.44), (0, 0.118, 1.285), 0.072, 0.007, taper=0.9, end=0.85,
                        cham=0.12, up=(0, 1, 0), shape="hex"))
    parts.append(bp.seg("Chest1", (0, 0.116, 1.265), (0, 0.106, 1.1), 0.062, 0.007, taper=0.85, end=0.85,
                        cham=0.12, up=(0, 1, 0), shape="hex"))
    GLOW.append(bp.loft("ChestSeam", [Vector((-0.045, 0.124, 1.275)), Vector((0.045, 0.124, 1.275))],
                        [(0.0035, 0.0028)] * 2, up=(0, 1, 0)))
    # Belt + buckle dash.
    parts.append(bp.seg("Belt", (0, 0, 0.95), (0, 0, 0.995), 0.158, 0.107, taper=1.0, end=0.96, cham=0.2,
                        up=(0, 1, 0), shape="oct"))
    glow_box((0.04, 0.006, 0.012), (0, 0.109, 0.972))
    bp.join("Torso", parts)


# ---------------------------------------------------------------- legs and boots

def build_legs():
    for s, sx in (("R", 1), ("L", -1)):
        hip, kn, an = J["hip" + s], J["kn" + s], J["an" + s]
        parts = []
        parts.append(bp.seg(f"Thigh{s}", hip, kn + Vector((0, 0, 0.01)), 0.08, 0.084, taper=0.75, end=0.85,
                            cham=0.08, up=(0, 1, 0), shape="oct"))
        parts.append(bp.seg(f"Shin{s}", kn - Vector((0, 0, 0.01)), an + Vector((0, 0, 0.04)), 0.056, 0.06,
                            taper=0.72, end=0.85, cham=0.08, up=(0, 1, 0), shape="oct"))
        # Knee guard (a big knuckle guard) with a glow dash.
        fwd = Vector((0, 1, 0))
        parts.append(bp.seg(f"Knee{s}", kn + fwd * 0.062 + Vector((0, 0, 0.045)),
                            kn + fwd * 0.066 + Vector((0, 0, -0.05)), 0.044, 0.012, taper=0.8, end=0.7,
                            cham=0.3, up=(0, 1, 0), shape="hex"))
        glow_box((0.03, 0.006, 0.008), kn + fwd * 0.08 + Vector((0, 0, -0.004)))
        # Shin plates with a seam (the forearm PlateTop pair).
        d = an - kn
        for i, (t0, t1) in enumerate(((0.16, 0.48), (0.51, 0.8))):
            r0 = 0.06 * (1 - 0.28 * t0) + 0.006
            r1 = 0.06 * (1 - 0.28 * t1) + 0.006
            parts.append(bp.seg(f"ShinPlate{s}{i}", kn + d * t0 + fwd * r0, kn + d * t1 + fwd * r1,
                                0.036 - 0.006 * t0, 0.006, taper=0.9, end=0.8, cham=0.12, up=(0, 1, 0)))
        rs = 0.06 * (1 - 0.28 * 0.495) + 0.012
        GLOW.append(bp.loft(f"ShinSeam{s}", [kn + d * 0.495 + fwd * rs + Vector((-0.024, 0, 0)),
                                             kn + d * 0.495 + fwd * rs + Vector((0.024, 0, 0))],
                            [(0.0035, 0.0028)] * 2, up=(0, 1, 0)))
        bp.join(f"Leg{s}", parts)

        # Boot: chunky sole, tapered foot, oct shaft with a wrist-style collar + glow band.
        m = Matrix.Translation((an.x, an.y, 0.0)) @ Matrix.Rotation(math.radians(FOOT_YAW[s]), 4, "Z")
        b = []
        sole = bp.box(f"Sole{s}", (0.112, 0.292, 0.03), (0, 0.05, 0.015))
        bp.bevel(sole, 0.007)
        b.append(sole)
        b.append(bp.seg(f"Foot{s}", (0, -0.085, 0.07), (0, 0.185, 0.045), 0.052, 0.042, taper=0.85, end=0.6,
                        cham=0.18, up=(0, 0.2, 1), shape="hex"))
        b.append(bp.seg(f"Toe{s}", (0, 0.11, 0.072), (0, 0.19, 0.05), 0.046, 0.008, taper=0.85, end=0.7,
                        cham=0.3, up=(0, 0.3, 1), shape="hex"))
        b.append(bp.seg(f"Shaft{s}", (0, 0.0, 0.05), (0, 0.0, 0.235), 0.064, 0.068, taper=1.02, end=0.9,
                        cham=0.08, up=(0, 1, 0), shape="oct"))
        b.append(bp.seg(f"BootCuff{s}", (0, 0.0, 0.225), (0, 0.0, 0.272), 0.071, 0.075, taper=1.0, end=0.88,
                        cham=0.2, up=(0, 1, 0), shape="oct"))
        b.append(bp.box(f"Heel{s}", (0.09, 0.07, 0.035), (0, -0.075, 0.035)))
        g = bp.loft(f"BootBand{s}", [Vector((0, 0, 0.205)), Vector((0, 0, 0.213))],
                    [(0.0655, 0.0695)] * 2, up=(0, 1, 0), shape="oct")
        gd = bp.box(f"ToeDash{s}", (0.03, 0.006, 0.008), (0, 0.168, 0.066), rot=(-18, 0, 0))
        place(b + [g, gd], m)
        GLOW.extend([g, gd])
        bp.join(f"Boot{s}", b)


# ---------------------------------------------------------------- arms and hands

def relaxed_hand(prefix, ts):
    """Open, relaxed hand in the forearm frame (wrist at the origin, fingers +Y, back of the
    hand +Z, thumb at ts*X). Palm block, ridged back plates with a glow seam and a hex node,
    knuckle guards with glow dashes, pentagonal phalanges, thumb."""
    parts = []
    palm = bp.box(f"{prefix}Palm", (0.074, 0.074, 0.03), (0, 0.044, -0.002))
    bp.bevel(palm, 0.006)
    parts.append(palm)
    parts.append(bp.box(f"{prefix}Heel", (0.05, 0.03, 0.026), (ts * 0.006, 0.012, -0.006)))
    # Back of the hand: two overlapping plates, a seam and a node (bp.hand_back).
    parts.append(bp.seg(f"{prefix}Plate0", (0, 0.004, 0.017), (0, 0.042, 0.019), 0.03, 0.0035, taper=1.1,
                        end=0.85, cham=0.15, shape="hex"))
    parts.append(bp.seg(f"{prefix}Plate1", (0, 0.043, 0.0195), (0, 0.075, 0.0175), 0.034, 0.0035, taper=0.95,
                        end=0.85, cham=0.15, shape="hex"))
    glow_box((0.05, 0.004, 0.003), (0, 0.0425, 0.0235))
    ring = bp.cyl(f"{prefix}Node", 0.0075, 0.0032, (0, 0.022, 0.0225), rot=(0, 0, 0), verts=6)
    parts.append(ring)
    core = bp.cyl(f"{prefix}NodeCore", 0.004, 0.0036, (0, 0.022, 0.0245), rot=(0, 0, 0), verts=6)
    GLOW.append(core)
    lengths = (0.04, 0.027, 0.021)
    for i in range(4):
        x = ts * (-0.026 + i * 0.0175)
        k = (1.0, 1.07, 1.0, 0.82)[i]
        curl = (16 + 4 * i, 42 + 4 * i, 66 + 4 * i)
        p = Vector((x, 0.08, 0.002))
        parts.append(bp.box(f"{prefix}Kg{i}", (0.0155, 0.016, 0.006), (x, 0.074, 0.017), rot=(-12, 0, 0)))
        glow_box((0.011, 0.004, 0.0036), (x, 0.08, 0.0205), rot=(-12, 0, 0))
        for j in range(3):
            a = math.radians(curl[j])
            d = Vector((0, math.cos(a), -math.sin(a)))
            up = Vector((0, math.sin(a), math.cos(a)))
            q = p + d * lengths[j] * k
            parts.append(bp.seg(f"{prefix}F{i}{j}", p + d * 0.0018, q - d * 0.0018, 0.0086 * 0.95 ** j,
                                0.0078 * 0.95 ** j, taper=0.9, end=0.7 if j < 2 else 0.55, up=up, shape="pent"))
            p = q
    # Thumb: from the heel along the palm's thumb side, curling in front of the fingers.
    t0 = Vector((ts * 0.032, 0.016, -0.008))
    t1 = Vector((ts * 0.046, 0.05, -0.02))
    t2 = Vector((ts * 0.04, 0.078, -0.032))
    up = Vector((ts * 1.0, 0.0, 0.4))
    parts.append(bp.seg(f"{prefix}T0", t0, t1, 0.0105, 0.0095, taper=0.9, up=up, shape="pent"))
    parts.append(bp.seg(f"{prefix}T1", t1 + (t2 - t1).normalized() * 0.002, t2, 0.0095, 0.0085, taper=0.9,
                        end=0.55, up=up, shape="pent"))
    parts.append(bp.seg(f"{prefix}TKg", t0.lerp(t1, 0.3) + Vector((ts * 0.006, 0, 0.006)),
                        t0.lerp(t1, 0.85) + Vector((ts * 0.006, 0, 0.006)), 0.008, 0.0035, taper=0.85, end=0.7,
                        cham=0.3, up=(ts, 0, 0.6), shape="hex"))
    return parts


def blade_fist(prefix):
    """build_weapons.build_blade's fist, unchanged: palm down, knuckle block, four curled
    fingers with guards and glow dashes, thumb across the front (thumb at +X)."""
    parts = []
    blk = bp.box(f"{prefix}Block", (0.072, 0.07, 0.046), (0, 0.04, -0.004))
    bp.bevel(blk, 0.006)
    parts.append(blk)
    for i in range(4):
        x = -0.027 + i * 0.018
        parts.append(bp.seg(f"{prefix}Fp{i}", (x, 0.07, 0.012), (x, 0.094, -0.006), 0.0085, 0.008, shape="pent",
                            up=(0, 0.5, 1)))
        parts.append(bp.seg(f"{prefix}Fd{i}", (x, 0.094, -0.008), (x, 0.08, -0.027), 0.008, 0.0075, shape="pent",
                            up=(0, 1, -0.3)))
        parts.append(bp.box(f"{prefix}Kg{i}", (0.015, 0.016, 0.006), (x, 0.066, 0.02), rot=(-15, 0, 0)))
        glow_box((0.011, 0.004, 0.0036), (x, 0.074, 0.0235), rot=(-15, 0, 0))
    parts.append(bp.seg(f"{prefix}Thumb0", (0.034, 0.02, -0.018), (0.03, 0.06, -0.03), 0.01, 0.009, shape="pent",
                        up=(1, 0, -1)))
    parts.append(bp.seg(f"{prefix}Thumb1", (0.03, 0.062, -0.031), (0.005, 0.082, -0.033), 0.009, 0.008,
                        shape="pent", up=(0, 0, -1)))
    # The back-of-hand node from hand_back, on the fist's top.
    parts.append(bp.cyl(f"{prefix}Node", 0.0075, 0.0032, (0, 0.03, 0.0195), rot=(0, 0, 0), verts=6))
    GLOW.append(bp.cyl(f"{prefix}NodeCore", 0.004, 0.0036, (0, 0.03, 0.0215), rot=(0, 0, 0), verts=6))
    return parts


def build_arms():
    for s, side in (("R", 1), ("L", -1)):
        sh, el, wr = J["sh" + s], J["el" + s], J["wr" + s]
        m = frame(wr, wr - el, (side, 0.3, 0.0), HAND_SCALE)
        length = (wr - el).length / HAND_SCALE
        # The viewmodel forearm itself (collar, core, top/side plates, piston, port, glow line,
        # wrist band, port core); its straight jacket sleeve is replaced by the coat sleeve.
        arm, sleeve, gl = bp.build_arm(side, (0, 0, 0), (0, -length, 0), (0.25 * side, 0.0, 1.0))
        sleeve_mesh = sleeve.data
        bpy.data.objects.remove(sleeve, do_unlink=True)
        bpy.data.meshes.remove(sleeve_mesh)
        extra = []
        g0 = len(GLOW)
        if side < 0:
            # Claw housing on the back of the left forearm, with its glowing slit (build_blade).
            extra.append(bp.loft("Housing", [(0, -0.15, 0.03), (0, 0.004, 0.034)], [(0.016, 0.009),
                                                                                      (0.013, 0.008)], shape="hex"))
            g = bp.box("HousingSlit", (0.007, 0.15, 0.004), (0, -0.07, 0.043))
            gl.append(g)
            hand = blade_fist("FistL")
        else:
            hand = relaxed_hand("HR", -1)
        for o in gl:
            if o.name.startswith("Line"):
                c = sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
                k = Matrix.Diagonal((2.6, 1.0, 2.2, 1.0))
                o.data.transform(Matrix.Translation(c) @ k @ Matrix.Translation(-c))
        hand_glow = GLOW[g0:]
        place([arm] + extra + gl, m)
        GLOW.extend(gl)
        bp.join(f"Arm{s}", [arm] + extra)
        # The hand's glow pieces (dashes, node core) went to GLOW: place them with the hand.
        place(hand + hand_glow, m)
        bp.join(f"Hand{s}", hand)

        # Coat sleeve: cuff + a creased oct tube up past the elbow to the shoulder, outer seam.
        fwd = Vector((0, 1, 0))
        c0, c1 = wr.lerp(el, 0.6), wr.lerp(el, 0.71)
        sl = [bp.seg(f"Cuff{s}", c0, c1, 0.058, 0.058, taper=1.03, end=0.93, cham=0.15, up=fwd, shape="oct")]
        top = sh + Vector((-side * 0.01, 0, 0.04))
        pts = [wr.lerp(el, 0.7), wr.lerp(el, 0.86), el, sh.lerp(el, 0.5), sh, top]
        secs = [(0.054, 0.054), (0.056, 0.056), (0.059, 0.059), (0.062, 0.063), (0.067, 0.07), (0.064, 0.066)]
        sl.append(bp.loft(f"Tube{s}", pts, secs, up=fwd, shape="oct"))
        out = Vector((side, 0, 0))
        seam = [pts[0] + out * 0.06, el + out * 0.064, sh + out * 0.072]
        sl.append(bp.loft(f"SeamS{s}", seam, [(0.004, 0.003)] * 3, up=fwd))
        bp.join(f"Sleeve{s}", sl)


# ---------------------------------------------------------------- the duster

UPPER = [  # z, half_w, half_d, cx, cy, opening (perimeter units from the front centre)
    (1.535, 0.112, 0.094, 0.0, -0.01, 0.5),
    (1.478, 0.25, 0.128, 0.0, 0.0, 0.44),
    (1.32, 0.222, 0.134, 0.0, 0.006, 0.32),
    (1.14, 0.18, 0.124, 0.0, 0.006, 0.3),
    (0.985, 0.188, 0.129, 0.0, 0.0, 0.27),
]
SKIRT = [
    (1.02, 0.194, 0.134, 0.0, 0.0, 0.26),
    (0.72, 0.232, 0.165, 0.0, -0.005, 0.4),
    (0.335, 0.288, 0.208, 0.0, -0.014, 0.57),
]
COLLAR = [
    (1.49, 0.116, 0.1, 0.0, -0.006, 0.66),
    (1.6, 0.12, 0.108, 0.0, -0.012, 0.74),
    (1.735, 0.158, 0.146, 0.0, -0.024, 0.92),
]
GAP = 0.035


def build_coat():
    sheet("CoatUpper", UPPER, lambda r: (r[5], PERIM - r[5]), 0.012)
    # Waist band, like the sleeve cuff, open at the front.
    band = [(1.04, 0.197, 0.137, 0.0, 0.0, 0.29), (0.985, 0.199, 0.139, 0.0, 0.0, 0.29)]
    sheet("CoatBand", band, lambda r: (r[5], PERIM - r[5]), 0.018)
    # Skirt: six flat-faceted panels (front / side / back per side) with gaps between, like
    # overlapping armour plates; a vent up the back.
    panels = []
    spans = [
        lambda r: (r[5], S_SIDE_R0 - GAP),                      # front R (front face + corner)
        lambda r: (S_SIDE_R0 + GAP, S_SIDE_R1 - GAP),           # side R
        lambda r: (S_SIDE_R1 + GAP, S_BACK - 0.05),             # back R
    ]
    for f in spans:
        panels.append(sheet("Panel", SKIRT, f, 0.014))
        panels.append(sheet("Panel", SKIRT, lambda r, f=f: (PERIM - f(r)[1], PERIM - f(r)[0]), 0.014))
    # Pocket flaps on the front panels (big knuckle guards) with a violet glow dash.
    for sx in (1, -1):
        rg = lerp_ring(SKIRT, 0.82)
        s_mid = 0.86 if sx > 0 else PERIM - 0.86
        u, v = oct_at(s_mid)
        p = to_world((u, v), rg, 0.012)
        n = Vector((u * rg[2], v * rg[1], 0)).normalized()
        panels.append(bp.seg("Flap", p + Vector((0, 0, 0.03)), p + Vector((0, 0, -0.025)), 0.06, 0.006,
                             taper=0.9, end=0.75, cham=0.25, up=n, shape="hex"))
        GLOWV.append(bp.loft("FlapDash", [p + n * 0.008 + Vector((0, 0, -0.012)) - n.cross(Vector((0, 0, 1))) * 0.02,
                                          p + n * 0.008 + Vector((0, 0, -0.012)) + n.cross(Vector((0, 0, 1))) * 0.02],
                             [(0.0035, 0.0028)] * 2, up=n))
    bp.join("CoatSkirt", panels)

    # Lapels: flat plates folded back along the opening.
    lap = []
    for sx in (1, -1):
        rows = []
        for z, w in ((1.47, 0.5), (1.33, 0.42), (1.2, 0.2), (1.12, 0.04)):
            rg = lerp_ring(UPPER, z)
            a = rg[5]
            s0, s1 = (a, a + w) if sx > 0 else (PERIM - a - w, PERIM - a)
            p0 = to_world(oct_at(s0), rg, 0.014)
            p1 = to_world(oct_at(s1), rg, 0.014)
            rows.append([p0, p1] if sx > 0 else [p1, p0])
        lap.append(grid("Lapel", rows, 0.008))
    bp.join("Lapels", lap)

    # Epaulettes over the shoulders (the forearm's PlateTop).
    ep = []
    for sx in (1, -1):
        ep.append(bp.seg("Ep", (sx * 0.1, -0.006, 1.552), (sx * 0.27, -0.006, 1.49), 0.08, 0.008, taper=0.92,
                         end=0.8, cham=0.12, up=(0, 0, 1)))
    bp.join("Epaulettes", ep)

    # Tall standing collar, open at the front, flaring; violet dashes at its front tips.
    col = sheet("CollarShell", COLLAR, lambda r: (r[5], PERIM - r[5]), 0.014)
    rim = sheet("CollarRim", [(1.75, 0.161, 0.149, 0.0, -0.025, 0.93), (1.725, 0.158, 0.146, 0.0, -0.024, 0.92)],
                lambda r: (r[5], PERIM - r[5]), 0.024)
    bp.join("Collar", [col, rim])
    for sx in (1, -1):
        rg = lerp_ring(COLLAR, 1.67)
        s0 = rg[5] + 0.08 if sx > 0 else PERIM - rg[5] - 0.08
        p = to_world(oct_at(s0), rg, 0.009)
        GLOWV.append(bp.loft("CollarDash", [p + Vector((0, 0, 0.022)), p + Vector((0, 0, -0.022))],
                             [(0.0035, 0.003)] * 2, up=(sx, 0.4, 0)))


# ---------------------------------------------------------------- fedora

def build_hat():
    parts = []
    crown = [(1.778, 0.098, 0.118, 0.0, -0.012), (1.855, 0.094, 0.111, 0.0, -0.014),
             (1.893, 0.07, 0.086, 0.0, -0.018), (1.876, 0.03, 0.05, 0.0, -0.014)]
    parts.append(vloft("Crown", crown, "hex"))
    parts.append(vloft("HatBand", [(1.79, 0.1, 0.12, 0.0, -0.012), (1.818, 0.099, 0.119, 0.0, -0.012)], "hex"))
    # Brim: a decagon ring, snapped down at the front and back.
    inner, outer = [], []
    n = 10
    for k in range(n):
        a = math.tau * k / n
        x, y = math.sin(a), math.cos(a)
        inner.append(Vector((x * 0.094, -0.012 + y * 0.112, 1.786)))
        drop = 0.022 * max(0.0, y) ** 2 + 0.008 * max(0.0, -y) ** 2
        outer.append(Vector((x * 0.215, -0.012 + y * 0.24, 1.79 - drop)))
    bm = bmesh.new()
    vi = [bm.verts.new(p) for p in inner]
    vo = [bm.verts.new(p) for p in outer]
    for k in range(n):
        bm.faces.new((vi[k], vi[(k + 1) % n], vo[(k + 1) % n], vo[k]))
    parts.append(solidify(mesh_obj("Brim", bm), 0.01))
    hat = bp.join("HatParts", parts)
    # Violet glow pin on the band's right side.
    pin = bp.box("Pin", (0.004, 0.026, 0.006), (0.1, -0.03, 1.804))
    tilt = Matrix.Translation((0, 0, 1.8)) @ Matrix.Rotation(math.radians(-5), 4, "X") \
        @ Matrix.Rotation(math.radians(3), 4, "Y") @ Matrix.Translation((0, 0, -1.8))
    place([hat, pin], tilt)
    GLOWV.append(pin)
    bp.join("Hat", [hat])


def tri_count(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "rhett_vm_style.glb"
    purge()
    build_head()
    build_torso()
    build_legs()
    build_arms()
    build_coat()
    build_hat()
    bp.join("Glow", GLOW)
    bp.join("GlowV", GLOWV)
    total = 0
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if o.type == "MESH":
            t = tri_count(o)
            total += t
            print(f"  {o.name}: {len(o.data.vertices)} verts, {t} tris")
    print(f"  TOTAL: {total} tris")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", out)


main()
