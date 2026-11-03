"""Style test "dark solid + selected glow" (preview only, not used in game yet).

Run (headless):
  blender -b --factory-startup --python tools/blender/build_style_dark.py -- assets/models/characters
  -> style_dark_rhett.glb, style_dark_silva.glb, style_dark_suit.glb

The look (user reference, 2026-11-03): solid near-black bodies and clothes, and glow
only on SELECTED edges: coat hems and front edges, collar rims, lapels, seams, armour
plate outlines, belt edges, shoe soles and a mask/visor slit on a faceless head.
Each GLB holds three meshes, posed (static contrapposto), in world space:
  Body     dark faces (style_dark_body.gdshader: dark navy + cool fresnel rim)
  Glow     glow strips (style_dark_glow.gdshader: cyan, magenta toward the right rim)
  GlowHot  the brightest accents (mask/visor slits, buckles)
Glow strips are explicit thin square tubes laid along chosen loops/edges of the
dark geometry, not every feature edge. Blender: Z up, facing +Y (Godot -Z).
"""
import math
import os
import sys
from contextlib import contextmanager

import bmesh
import bpy
from mathutils import Matrix, Vector

# --- geometry accumulators -----------------------------------------------------


class Acc:
    def __init__(self):
        self.verts, self.faces = [], []

    def add_bm(self, bm):
        bm.verts.index_update()
        off = len(self.verts)
        self.verts += [v.co.copy() for v in bm.verts]
        self.faces += [[off + v.index for v in f.verts] for f in bm.faces]
        bm.free()


BODY, GLOW, HOT = Acc(), Acc(), Acc()
XF = [Matrix.Identity(4)]
GW = 0.0065  # glow strip width (m)


@contextmanager
def xf(m):
    XF.append(XF[-1] @ m)
    try:
        yield
    finally:
        XF.pop()


def P(v):
    return XF[-1] @ Vector(v)


def T(x, y, z):
    return Matrix.Translation((x, y, z))


def R(axis, deg):
    return Matrix.Rotation(math.radians(deg), 4, axis)


def frame(a, b):
    """Local frame at a: z along a->b, y toward world front (+Y), x = y cross z."""
    a, b = Vector(a), Vector(b)
    z = (b - a).normalized()
    y = (Vector((0, 1, 0)) - z * z.y).normalized()
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = a
    return m


# --- primitives (all through P) ------------------------------------------------

def ring(rx, ry, seg, crease=False, yo=0.0, z=0.0, a0=0.0, a1=None):
    """Points of an elliptical section. crease: a vertex at the front (+Y)."""
    off = 0.0 if crease else 0.5
    return [(rx * math.cos((i + off) / seg * math.tau + math.pi / 2),
             yo + ry * math.sin((i + off) / seg * math.tau + math.pi / 2), z) for i in range(seg)]


def skin(rows, closed=True, caps=True, acc=None, solid=0.0):
    """Quads between rows of local points. Returns the rows in world space."""
    acc = acc or BODY
    bm = bmesh.new()
    loops = [[bm.verts.new(P(p)) for p in row] for row in rows]
    n = len(rows[0])
    for k in range(len(loops) - 1):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            bm.faces.new((loops[k][i], loops[k][j], loops[k + 1][j], loops[k + 1][i]))
    if closed and caps:
        bm.faces.new(list(reversed(loops[0])))
        bm.faces.new(loops[-1])
    if solid:
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=solid)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    acc.add_bm(bm)
    return [[P(p) for p in row] for row in rows]


def loft_z(secs, seg=8, crease=False, x=0.0, acc=None):
    """Vertical loft through [(z, rx, ry, yo)]."""
    return skin([[(x + p[0], p[1], p[2]) for p in ring(rx, ry, seg, crease, yo, z)] for z, rx, ry, yo in secs],
                acc=acc)


def limb(a, b, secs, seg=6, crease=True, acc=None):
    """Loft from a (bottom) to b (top) through [(t, rx, ry, yo)], t in 0..1."""
    L = (Vector(b) - Vector(a)).length
    with xf(frame(a, b)):
        return skin([ring(rx, ry, seg, crease, yo, t * L) for t, rx, ry, yo in secs], acc=acc)


def block(size, loc=(0, 0, 0), top=(1, 1), bottom=(1, 1), front=(1, 1), acc=None, glow=(), gacc=None,
          gw=GW):
    """Box (half-size scaled by size) with tapers; glow: faces whose perimeter glows
    ('front' +Y, 'back', 'top', 'bottom', 'left' -X, 'right' +X)."""
    acc = acc or BODY
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    local = []
    for v in bm.verts:
        sx, sy = top if v.co.z > 0 else bottom
        fx, fz = front if v.co.y > 0 else (1.0, 1.0)
        c = Vector((v.co.x * size[0] * sx * fx + loc[0], v.co.y * size[1] * sy + loc[1],
                    v.co.z * size[2] * fz + loc[2]))
        local.append((tuple(v.co), c))
        v.co = P(c)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    acc.add_bm(bm)
    axes = {"front": (1, 1), "back": (1, -1), "top": (2, 1), "bottom": (2, -1), "right": (0, 1), "left": (0, -1)}
    for g in glow:
        ax, sgn = axes[g]
        pts = [c for unit, c in local if unit[ax] * sgn > 0]
        o = [i for i in range(3) if i != ax]
        cen = sum(pts, Vector()) / 4
        pts.sort(key=lambda p: math.atan2(p[o[1]] - cen[o[1]], p[o[0]] - cen[o[0]]))
        n = Vector((0, 0, 0))
        n[ax] = sgn * 0.0015
        gpath([P(p + n) for p in pts], closed=True, acc=gacc or GLOW, w=gw)


def plate(pts2d, depth, y0=0.0, acc=None, glow=True, gacc=None, gw=GW):
    """Prism from an (x, z) outline, back at y0, front at y0 + depth; front perimeter glows."""
    back = [(x, y0, z) for x, z in pts2d]
    front = [(x, y0 + depth, z) for x, z in pts2d]
    skin([back, front], acc=acc)
    if glow:
        gpath([P((x, y0 + depth + 0.0015, z)) for x, z in pts2d], closed=True, acc=gacc or GLOW, w=gw)


# --- glow strips ---------------------------------------------------------------

def tube(p0, p1, w, acc):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    if L < 1e-6:
        return
    d /= L
    up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    s = d.cross(up).normalized() * (w / 2)
    u = s.cross(d).normalized() * (w / 2)
    a, b = p0 - d * (w * 0.5), p1 + d * (w * 0.5)
    bm = bmesh.new()
    cs = [s + u, -s + u, -s - u, s - u]
    va = [bm.verts.new(a + c) for c in cs]
    vb = [bm.verts.new(b + c) for c in cs]
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((va[i], va[j], vb[j], vb[i]))
    bm.faces.new(list(reversed(va)))
    bm.faces.new(vb)
    acc.add_bm(bm)


def gpath(pts, closed=False, w=GW, acc=None):
    """Glow strip through world-space points."""
    acc = acc or GLOW
    pts = [Vector(p) for p in pts]
    n = len(pts)
    for i in range(n if closed else n - 1):
        tube(pts[i], pts[(i + 1) % n], w, acc)


def pushed(pts, d):
    """Points moved d outward from their centroid (for loops lying on a section)."""
    c = sum(pts, Vector()) / len(pts)
    return [p + (p - c).normalized() * d for p in pts]


def gloop(row, d=0.003, w=GW, acc=None):
    gpath(pushed(row, d), closed=True, w=w, acc=acc)


def gseam(rows, i, d=0.003, k0=0, k1=None, w=GW, acc=None):
    """A strip along vertex i of every row (a seam down a loft)."""
    rows = rows[k0:k1]
    pts = []
    for row in rows:
        c = sum(row, Vector()) / len(row)
        pts.append(row[i] + (row[i] - c).normalized() * d)
    gpath(pts, w=w, acc=acc)


# --- surfaces of vertical lofts (front y at x, z) --------------------------------

def ring_at(secs, z):
    for (z0, *a), (z1, *b) in zip(secs, secs[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            return [p + (q - p) * t for p, q in zip(a, b)]
    raise ValueError(f"z {z} outside the section")


def surface_y(secs, seg, crease, x, z):
    rx, ry, yo = ring_at(secs, z)
    pts = [(p[0], p[1]) for p in ring(rx, ry, seg, crease, yo)]
    best = None
    for i in range(seg):
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % seg]
        if max(ay, by) <= yo or not (min(ax, bx) - 1e-6 <= x <= max(ax, bx) + 1e-6) or abs(bx - ax) < 1e-9:
            continue
        y = ay + (by - ay) * (x - ax) / (bx - ax)
        best = y if best is None else max(best, y)
    if best is None:
        raise ValueError(f"x {x} outside the front at z {z}")
    return best


def on_surface(secs, seg, crease, pts2d, lift=0.003, sub=3):
    """World points following a loft's front surface through (x, z) points (subdivided)."""
    out = []
    for (xa, za), (xb, zb) in zip(pts2d, pts2d[1:]):
        for s in range(sub):
            t = s / sub
            x, z = xa + (xb - xa) * t, za + (zb - za) * t
            out.append(P((x, surface_y(secs, seg, crease, x, z) + lift, z)))
    x, z = pts2d[-1]
    out.append(P((x, surface_y(secs, seg, crease, x, z) + lift, z)))
    return out


def surface_plate(secs, seg, crease, pts2d, lift=0.008, depth=0.012, acc=None):
    """A thin raised polygon conforming to a loft front (lapels, tie)."""
    bm = bmesh.new()
    f = [bm.verts.new(P((x, surface_y(secs, seg, crease, x, z) + lift, z))) for x, z in pts2d]
    b = [bm.verts.new(P((x, surface_y(secs, seg, crease, x, z) - depth, z))) for x, z in pts2d]
    bm.faces.new(f)
    bm.faces.new(list(reversed(b)))
    n = len(pts2d)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[j], f[i], b[i], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    (acc or BODY).add_bm(bm)


def mirror(pts2d):
    return [(-x, z) for x, z in reversed(pts2d)]


# --- the pose (static contrapposto: weight on the right leg) ----------------------

J = {
    "hipR": (0.092, 0.0, 0.972), "hipL": (-0.092, 0.0, 0.952),
    "kneeR": (0.098, 0.0, 0.53), "kneeL": (-0.13, 0.04, 0.515),
    "ankleR": (0.103, -0.005, 0.105), "ankleL": (-0.165, 0.015, 0.105),
    "shR": (0.2, 0.0, 1.452), "shL": (-0.2, 0.0, 1.474),
    "elR": (0.245, -0.03, 1.19), "elL": (-0.255, -0.022, 1.21),
    "wrR": (0.262, 0.012, 0.94), "wrL": (-0.275, 0.022, 0.962),
}
FOOT_YAW = {"R": -7.0, "L": 17.0}
HEAD_BASE = (0.0, 0.01, 1.612)
SIDES = (("R", 1), ("L", -1))

HEAD = [
    (0.0, 0.03, 0.026, 0.042),
    (0.035, 0.06, 0.068, 0.016),
    (0.095, 0.074, 0.088, 0.0),
    (0.15, 0.077, 0.092, -0.006),
    (0.2, 0.067, 0.082, -0.012),
    (0.236, 0.036, 0.046, -0.016),
    (0.248, 0.008, 0.01, -0.016),
]
HEAD_SEG = 8


def head(mask=True, hot_eyes=True):
    with xf(T(*HEAD_BASE)):
        loft_z(HEAD, HEAD_SEG, crease=True)
        if mask:
            # Faceless mask: a V across the eyes and a shield outline down to the chin.
            eye = [(-0.07, 0.132), (-0.034, 0.118), (0.0, 0.106), (0.034, 0.118), (0.07, 0.132)]
            gpath(on_surface(HEAD, HEAD_SEG, True, eye, 0.003), acc=HOT if hot_eyes else GLOW, w=0.0075)
            side = [(-0.07, 0.132), (-0.064, 0.08), (-0.04, 0.035), (0.0, 0.006)]
            gpath(on_surface(HEAD, HEAD_SEG, True, side, 0.003))
            gpath(on_surface(HEAD, HEAD_SEG, True, mirror(side)[::-1], 0.003))
    limb((0, 0.004, 1.49), (0, 0.012, 1.66), [(0, 0.05, 0.05, 0), (1, 0.044, 0.044, 0)], seg=6)


def torso(secs, seg=8):
    return loft_z(secs, seg)


TORSO = [
    (0.86, 0.122, 0.088, 0.0), (0.95, 0.152, 0.098, 0.0), (1.06, 0.142, 0.092, 0.0), (1.16, 0.136, 0.09, 0.004),
    (1.28, 0.16, 0.1, 0.01), (1.40, 0.18, 0.104, 0.012), (1.47, 0.176, 0.094, 0.004), (1.52, 0.1, 0.075, 0.0),
]


def legs(thigh_r=1.0, shin_r=1.0):
    out = {}
    for s, sx in SIDES:
        th = limb(J["knee" + s], J["hip" + s], [(0, 0.058 * thigh_r, 0.06 * thigh_r, 0), (0.5, 0.074 * thigh_r,
                  0.077 * thigh_r, 0.004), (1.0, 0.086 * thigh_r, 0.088 * thigh_r, 0)], seg=6)
        sh = limb(J["ankle" + s], J["knee" + s], [(0, 0.042 * shin_r, 0.044 * shin_r, 0), (0.6, 0.056 * shin_r,
                  0.062 * shin_r, 0.004), (1.0, 0.058 * shin_r, 0.06 * shin_r, 0)], seg=6)
        out[s] = (th, sh)
    return out


def arms(up=(0.042, 0.052), fore=(0.03, 0.041), seg=6):
    out = {}
    for s, sx in SIDES:
        u = limb(J["el" + s], J["sh" + s], [(0, up[0], up[0] * 1.03, 0), (0.6, up[1] * 0.93, up[1] * 0.96, 0),
                                              (1, up[1], up[1] * 1.04, 0)], seg=seg)
        f = limb(J["wr" + s], J["el" + s], [(0, fore[0], fore[0] * 0.95, 0), (0.7, fore[1] * 0.98, fore[1], 0),
                                              (1, fore[1], fore[1] * 1.02, 0)], seg=seg)
        out[s] = (u, f)
    return out


def hands(scale=1.0, cuff_glow=False):
    for s, sx in SIDES:
        w = Vector(J["wr" + s])
        tip = w + Vector((0.006 * sx, 0.022, -0.165 * scale))
        rows = limb(tip, w, [(0, 0.016 * scale, 0.026 * scale, 0), (0.28, 0.026 * scale, 0.045 * scale, 0),
                             (0.62, 0.029 * scale, 0.05 * scale, 0), (1, 0.024 * scale, 0.036 * scale, 0)], seg=6,
                    crease=False)
        tb = w + Vector((-0.012 * sx, 0.032, -0.045 * scale))
        limb(tb + Vector((-0.004 * sx, 0.016, -0.05 * scale)), tb, [(0, 0.008, 0.009, 0), (1, 0.012, 0.013, 0)],
             seg=5)
        if cuff_glow:
            gloop(rows[3], 0.003)
            gloop(rows[2], 0.003)


def boots(scale=1.0, shaft=0.27, dress=False):
    for s, sx in SIDES:
        a = J["ankle" + s]
        with xf(T(a[0], a[1], 0.0) @ R("Z", FOOT_YAW[s]) @ Matrix.Scale(scale, 4)):
            if dress:
                block((0.1, 0.27, 0.02), (0, 0.06, 0.01), front=(0.7, 1.0), glow=("top", "bottom"), gw=0.0065)
                block((0.092, 0.25, 0.07), (0, 0.055, 0.055), top=(0.8, 0.7), front=(0.68, 0.7))
                block((0.075, 0.07, 0.03), (0, -0.045, 0.03), acc=GLOW)
                continue
            # chunky boot: sole outlined top and bottom (a lit band), dark upper and shaft, a lit top ring and toe cap
            block((0.118, 0.315, 0.026), (0, 0.055, 0.013), front=(0.75, 1.0), glow=("top", "bottom"), gw=0.0075)
            block((0.108, 0.29, 0.095), (0, 0.048, 0.077), top=(0.86, 0.72), front=(0.74, 0.62), glow=("front",))
            rows = skin([ring(0.06, 0.068, 8, False, 0.0, z) for z in (0.06, 0.16, shaft)])
            gloop(rows[-1], 0.003)
            gloop(rows[1], 0.003, w=0.005)
            # lace line down the front of the shaft
            gpath([P((0, 0.071, shaft - 0.015)), P((0, 0.071, 0.14)), P((0, 0.115, 0.115))], w=0.005)


# --- characters ----------------------------------------------------------------

def coat_point(rows, z, u, push=0.0):
    """Point on the open coat at height z, arc fraction u (0 front right .. 1 front left)."""
    for r0, r1 in zip(rows, rows[1:]):
        if r1[0] <= z <= r0[0]:
            t = (z - r0[0]) / (r1[0] - r0[0])
            rx, ry, yo, gap = [p + (q - p) * t for p, q in zip(r0[1:5], r1[1:5])]
            break
    else:
        raise ValueError(z)
    ang = gap + (math.tau - 2 * gap) * u
    return P(((rx + push) * math.sin(ang), yo + (ry + push) * math.cos(ang), z))


def open_coat(rows, n=14, solid=0.012, tip_drop=0.0, tip_k=2.5, back_drop=0.0):
    """Open-front coat from rows (z, rx, ry, yo, gap); the last row is the hem, whose
    front tips hang lower by tip_drop. Returns world rows."""
    pts = []
    for ri, (z, rx, ry, yo, gap) in enumerate(rows):
        row = []
        for k in range(n + 1):
            ang = gap + (math.tau - 2 * gap) * k / n
            zz = z
            if ri == len(rows) - 1:
                zz -= tip_drop * max(0.0, 1.0 - min(k, n - k) / tip_k)
                zz -= back_drop * max(0.0, 1.0 - abs(k - n / 2) / 2.0)
            row.append((rx * math.sin(ang), yo + ry * math.cos(ang), zz))
        pts.append(row)
    return skin(pts, closed=False, solid=solid)


def build_rhett():
    head(mask=True)
    torso(TORSO)
    legs()
    arms()
    hands(cuff_glow=False)
    boots()
    # shirt placket and belt (seen in the coat opening)
    gpath(on_surface(TORSO, 8, False, [(0.0, 1.47), (0.0, 1.06)], 0.003))
    belt = loft_z([(0.955, 0.158, 0.103, 0.0), (1.0, 0.152, 0.099, 0.0)], 8)
    gloop(belt[0], 0.002, w=0.005)
    gloop(belt[1], 0.002, w=0.005)
    block((0.02, 0.012, 0.022), (0.0, 0.106, 0.978), acc=HOT)
    # the duster
    C = [
        (1.548, 0.098, 0.084, -0.006, 0.9),
        (1.49, 0.218, 0.122, 0.0, 0.66),
        (1.40, 0.206, 0.128, 0.012, 0.5),
        (1.26, 0.182, 0.123, 0.012, 0.4),
        (1.10, 0.168, 0.114, 0.006, 0.32),
        (0.98, 0.186, 0.124, 0.0, 0.34),
        (0.70, 0.24, 0.168, 0.0, 0.46),
        (0.37, 0.295, 0.212, -0.01, 0.62),
    ]
    rows = open_coat(C, n=14, tip_drop=0.12, back_drop=0.03)
    gpath(pushed_edge(rows, 0), w=GW)
    gpath(pushed_edge(rows, -1), w=GW)
    gpath(pushed(rows[-1], 0.004), w=GW)
    # pocket slits and a waist seam on the front panels, a side seam, the back vent
    for u0, u1 in ((0.07, 0.17), (0.83, 0.93)):
        gpath([coat_point(C, 0.9, u0, 0.005), coat_point(C, 0.88, u1, 0.005)], w=0.005)
    for u in (0.27, 0.73):
        gpath([coat_point(C, z, u, 0.004) for z in (1.30, 1.1, 0.9, 0.7, 0.5, 0.39)], w=0.0045)
    gpath([coat_point(C, z, 0.5, 0.004) for z in (0.75, 0.6, 0.45, 0.37)], w=0.005)
    # sleeves: wide coat sleeves with lit cuffs and shoulder seams
    for s, sx in SIDES:
        up = limb(J["el" + s], J["sh" + s], [(0, 0.06, 0.062, 0), (1, 0.07, 0.072, 0)], seg=7, crease=False)
        fo = limb(Vector(J["wr" + s]) + Vector((0, 0, 0.01)), J["el" + s],
                  [(0, 0.064, 0.066, 0), (0.25, 0.058, 0.06, 0), (1, 0.061, 0.063, 0)], seg=7, crease=False)
        gloop(up[-1], 0.004)
        gloop(fo[0], 0.004)
        gloop(fo[1], 0.003, w=0.005)
    # tall standing collar, open at the front, flaring
    col = open_coat([(1.73, 0.175, 0.155, -0.03, 0.85), (1.63, 0.125, 0.112, -0.016, 0.74),
                     (1.53, 0.104, 0.092, -0.008, 0.8)], n=12, solid=0.01)
    gpath(pushed(col[0], 0.003))
    gpath(pushed_edge(col, 0))
    gpath(pushed_edge(col, -1))
    # fedora
    with xf(T(*HEAD_BASE) @ R("X", -5.0) @ R("Z", 4.0)):
        crown = skin([ring(0.093, 0.105, 8, False, -0.008, z) for z in (0.168, 0.255)]
                     + [ring(0.068, 0.078, 8, False, -0.012, 0.29)])
        skin([ring(0.06, 0.07, 8, False, -0.012, 0.29), ring(0.02, 0.025, 8, False, -0.012, 0.272)], caps=True)
        inner = ring(0.093, 0.105, 12, False, -0.008, 0.172)
        outer = [(x * 1.85, (y + 0.008) * 1.8 - 0.008, 0.172 - 0.026 * max(0.0, y / 0.19) + 0.008 * max(
            0.0, -y / 0.19)) for x, y, _ in ring(0.093, 0.105, 12, False, 0.0)]
        brim = skin([outer, inner], caps=False, solid=0.008)
        gpath(pushed(brim[0], 0.003), closed=True)
        gloop(crown[0][:], 0.0)  # band bottom
        band = [P(p) for p in ring(0.095, 0.107, 8, False, -0.008, 0.205)]
        gpath(band, closed=True, w=0.005)


def pushed_edge(rows, i, d=0.004):
    """A strip along column i (a coat front edge), pushed outward from each row's axis."""
    out = []
    for row in rows:
        c = sum(row, Vector()) / len(row)
        c.z = row[i].z
        out.append(row[i] + (row[i] - c).normalized() * d)
    return out


SOLDIER_TORSO = [
    (0.86, 0.14, 0.1, 0.0), (0.95, 0.17, 0.11, 0.0), (1.06, 0.162, 0.106, 0.0), (1.16, 0.162, 0.106, 0.004),
    (1.28, 0.186, 0.114, 0.01), (1.40, 0.206, 0.116, 0.012), (1.47, 0.2, 0.104, 0.004), (1.52, 0.115, 0.084, 0.0),
]
HELMET = [
    (-0.008, 0.045, 0.04, 0.045), (0.04, 0.084, 0.092, 0.016), (0.1, 0.098, 0.112, 0.004),
    (0.16, 0.1, 0.114, -0.002), (0.22, 0.09, 0.104, -0.01), (0.27, 0.06, 0.074, -0.014), (0.29, 0.012, 0.016, -0.014),
]


def build_silva():
    torso(SOLDIER_TORSO)
    lg = legs(1.18, 1.15)
    ar = arms((0.054, 0.066), (0.042, 0.054))
    hands(scale=1.08, cuff_glow=False)
    boots(scale=1.08, shaft=0.29)
    # helmet with a chevron visor slit, crest and rim lines
    with xf(T(*HEAD_BASE)):
        rows = loft_z(HELMET, 10, crease=True)
        vis = [(-0.082, 0.128), (-0.05, 0.118), (0.0, 0.104), (0.05, 0.118), (0.082, 0.128)]
        gpath(on_surface(HELMET, 10, True, vis, 0.004), acc=HOT, w=0.011)
        top = [(-0.088, 0.152), (-0.04, 0.146), (0.0, 0.14), (0.04, 0.146), (0.088, 0.152)]
        gpath(on_surface(HELMET, 10, True, top, 0.003), w=0.005)
        gseam(rows, 0, 0.003, k0=3)
        gseam(rows, 5, 0.003, k0=2)
        jaw = [(-0.07, 0.04), (-0.03, 0.02), (0.0, 0.012), (0.03, 0.02), (0.07, 0.04)]
        gpath(on_surface(HELMET, 10, True, jaw, 0.003), w=0.005)
        # ear plates
        for sx in (-1, 1):
            block((0.012, 0.05, 0.06), (0.1 * sx, -0.005, 0.11), glow=("right" if sx > 0 else "left",), gw=0.005)
    limb((0, 0.004, 1.49), (0, 0.012, 1.66), [(0, 0.054, 0.054, 0), (1, 0.05, 0.05, 0)], seg=6)
    # high collar / neck guard
    col = open_coat([(1.69, 0.13, 0.12, -0.02, 0.62), (1.53, 0.115, 0.1, -0.008, 0.7)], n=12, solid=0.012)
    gpath(pushed(col[0], 0.003))
    # plate carrier: front and back plates, admin panel, pouch row, shoulder straps
    fy = surface_y(SOLDIER_TORSO, 8, False, 0.0, 1.29)
    with xf(T(0, fy - 0.005, 1.285) @ R("X", -4.0)):
        block((0.2, 0.05, 0.2), (0, 0.008, 0.0), top=(0.92, 1.0), glow=("front",))
        block((0.08, 0.012, 0.035), (0, 0.04, 0.12), glow=("front",), gw=0.0045)
        for x in (-0.105, 0.0, 0.105):
            block((0.055, 0.035, 0.055), (x, 0.05, -0.125), glow=("front",), gw=0.0045)
    by = -surface_y([(z, rx, ry, -yo) for z, rx, ry, yo in SOLDIER_TORSO], 8, False, 0.0, 1.3)
    block((0.165, 0.03, 0.18), (0, by - 0.005, 1.29), glow=("back",))
    for sx in (-1, 1):
        block((0.042, 0.13, 0.02), (0.12 * sx, 0.0, 1.495), top=(1.0, 0.9))
        # cummerbund side panel
        block((0.025, 0.08, 0.1), (0.175 * sx, 0.0, 1.2), glow=("right" if sx > 0 else "left",), gw=0.005)
    # belt with pouches and a buckle
    belt = loft_z([(0.94, 0.168, 0.11, 0.0), (1.0, 0.162, 0.107, 0.0)], 8)
    gloop(belt[0], 0.002, w=0.005)
    gloop(belt[1], 0.002, w=0.005)
    block((0.024, 0.012, 0.024), (0.0, 0.118, 0.97), acc=HOT)
    for sx in (-1, 1):
        block((0.04, 0.035, 0.05), (0.125 * sx, 0.085, 0.93), glow=("front",), gw=0.0045)
        block((0.03, 0.045, 0.055), (0.172 * sx, 0.0, 0.93), glow=("right" if sx > 0 else "left",), gw=0.0045)
    # pauldrons (two layered plates), upper-arm plates, forearm guards, gloves
    for s, sx in SIDES:
        sh = Vector(J["sh" + s])
        with xf(T(sh.x + 0.045 * sx, 0.0, sh.z + 0.05) @ R("Y", 24.0 * sx)):
            block((0.13, 0.15, 0.032), (0, 0, 0), bottom=(1.0, 0.9), glow=("top",))
        with xf(T(sh.x + 0.095 * sx, 0.0, sh.z - 0.025) @ R("Y", 58.0 * sx)):
            block((0.1, 0.13, 0.026), (0, 0, 0), glow=("top",))
        el = Vector(J["el" + s])
        with xf(frame(el, sh)):
            L = (sh - el).length
            block((0.02, 0.065, 0.09), (0.068 * sx, 0.0, L * 0.45), glow=("right" if sx > 0 else "left",),
                  gw=0.005)
        wr = Vector(J["wr" + s])
        guard = limb(wr + (el - wr) * 0.08, wr + (el - wr) * 0.78, [(0, 0.052, 0.052, 0), (1, 0.062, 0.064, 0)],
                     seg=6, crease=False)
        gloop(guard[0], 0.003)
        gloop(guard[1], 0.003)
        gseam(guard, 1 if sx > 0 else 4, 0.003, w=0.005)
        # knuckle plate on the glove
        with xf(frame(wr + Vector((0.006 * sx, 0.022, -0.165 * 1.08)), wr)):
            block((0.03, 0.05, 0.03), (0.01 * sx, 0.0, 0.1), glow=("right" if sx > 0 else "left",), gw=0.0045)
    # thigh plates, knee pads, shin guards; a thigh holster on the right
    for s, sx in SIDES:
        kn, hp, an = Vector(J["knee" + s]), Vector(J["hip" + s]), Vector(J["ankle" + s])
        with xf(frame(kn, hp)):
            L = (hp - kn).length
            plate([(-0.045, L * 0.3), (0.045, L * 0.3), (0.05, L * 0.68), (0.0, L * 0.74), (-0.05, L * 0.68)],
                  0.03, y0=0.07)
            if s == "R":
                block((0.025, 0.06, 0.075), (0.095, 0.0, L * 0.55), glow=("right",), gw=0.005)
        with xf(frame(an, kn)):
            L = (kn - an).length
            hexa = [(0.052 * math.cos(a), L - 0.005 + 0.06 * math.sin(a))
                    for a in [math.radians(d) for d in (-90, -30, 30, 90, 150, 210)]]
            plate(hexa, 0.035, y0=0.05)
            plate([(-0.032, L * 0.32), (0.032, L * 0.32), (0.04, L * 0.72), (0.0, L * 0.8), (-0.04, L * 0.72)],
                  0.022, y0=0.06)
        # knee seam at the back, a lit line on the outer thigh
        th, shn = lg[s]
        gseam(th, 1 if sx > 0 else 5, 0.003, w=0.005)


SUIT_TORSO = [
    (0.79, 0.195, 0.128, 0.004), (0.92, 0.18, 0.118, 0.004), (1.05, 0.154, 0.104, 0.006),
    (1.18, 0.158, 0.106, 0.01), (1.32, 0.18, 0.112, 0.014), (1.42, 0.2, 0.114, 0.012),
    (1.48, 0.196, 0.1, 0.004), (1.545, 0.1, 0.076, 0.0),
]


def build_suit():
    head(mask=True)
    torso(TORSO)
    lg = legs(0.96, 0.98)
    hands()
    boots(dress=True)
    jac = loft_z(SUIT_TORSO, 8)
    # notch lapels
    lapel = [(-0.008, 1.15), (-0.024, 1.25), (-0.038, 1.35), (-0.048, 1.43), (-0.05, 1.448), (-0.052, 1.462),
             (-0.058, 1.52), (-0.062, 1.54), (-0.088, 1.54), (-0.108, 1.52), (-0.114, 1.462), (-0.158, 1.448),
             (-0.158, 1.43), (-0.14, 1.35), (-0.092, 1.25), (-0.022, 1.15)]
    for pts in (lapel, mirror(lapel)):
        surface_plate(SUIT_TORSO, 8, False, pts, lift=0.008)
        gpath(on_surface(SUIT_TORSO, 8, False, pts + [pts[0]], 0.011, sub=1), w=0.0055)
    # shirt V and tie
    tie = [(0.0, 1.545), (0.016, 1.53), (0.018, 1.505), (0.03, 1.2), (0.0, 1.165), (-0.03, 1.2), (-0.018, 1.505),
           (-0.016, 1.53)]
    surface_plate(SUIT_TORSO, 8, False, tie, lift=0.014)
    gpath(on_surface(SUIT_TORSO, 8, False, tie + [tie[0]], 0.017, sub=1), w=0.0055)
    gpath(on_surface(SUIT_TORSO, 8, False, [(-0.016, 1.505), (0.016, 1.505)], 0.017, sub=1), w=0.0045)
    # front opening, hem, pockets, buttons
    for sx in (-1, 1):
        gpath(on_surface(SUIT_TORSO, 8, False, [(0.0, 1.15), (0.03 * sx, 1.0), (0.09 * sx, 0.795)], 0.004))
        xa, xb = sorted((0.065 * sx, 0.15 * sx))
        gpath(on_surface(SUIT_TORSO, 8, False, [(xa, 0.96), (xb, 0.96)], 0.004, sub=2), w=0.005)
    gpath(on_surface(SUIT_TORSO, 8, False, [(0.098, 1.355), (0.165, 1.36)], 0.004, sub=2), w=0.005)
    gloop(jac[0], 0.003)
    gseam(jac, 2, 0.003, k0=1, k1=6, w=0.0045)
    gseam(jac, 5, 0.003, k0=1, k1=6, w=0.0045)
    for z in (1.15, 1.06):
        block((0.01, 0.006, 0.01), (0, surface_y(SUIT_TORSO, 8, False, 0.0, z) + 0.006, z), acc=HOT)
    # slim sleeves with lit cuffs and a shirt cuff below
    for s, sx in SIDES:
        up = limb(J["el" + s], J["sh" + s], [(0, 0.047, 0.049, 0), (1, 0.058, 0.06, 0)], seg=7, crease=False)
        fo = limb(Vector(J["wr" + s]) + Vector((0, 0, 0.03)), J["el" + s],
                  [(0, 0.043, 0.045, 0), (1, 0.047, 0.049, 0)], seg=7, crease=False)
        gloop(fo[0], 0.003)
        sc = limb(Vector(J["wr" + s]) + Vector((0, 0, 0.005)), Vector(J["wr" + s]) + Vector((0, 0, 0.03)),
                  [(0, 0.036, 0.036, 0), (1, 0.038, 0.038, 0)], seg=7, crease=False)
        gloop(sc[0], 0.002, acc=HOT, w=0.004)
        gloop(up[-1], 0.003, w=0.005)
    # trouser creases
    for s, sx in SIDES:
        th, shn = lg[s]
        gseam(shn, 0, 0.003, w=0.005)
        gseam(th, 0, 0.003, k1=2, w=0.005)


# --- export --------------------------------------------------------------------

def make_object(name, acc):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in acc.verts], [], acc.faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = False
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def tris(acc):
    return sum(len(f) - 2 for f in acc.faces)


def export(name, builder, out_dir):
    global BODY, GLOW, HOT
    BODY, GLOW, HOT = Acc(), Acc(), Acc()
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    builder()
    for n, acc in (("Body", BODY), ("Glow", GLOW), ("GlowHot", HOT)):
        make_object(n, acc)
    print(f"{name}: body {tris(BODY)} tris, glow {tris(GLOW)} tris, hot {tris(HOT)} tris, "
          f"total {tris(BODY) + tris(GLOW) + tris(HOT)}")
    path = os.path.join(out_dir, f"style_dark_{name}.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", path)


def main():
    out_dir = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
    export("rhett", build_rhett, out_dir)
    export("silva", build_silva, out_dir)
    export("suit", build_suit, out_dir)


main()
