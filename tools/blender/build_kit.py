"""Builds the modular building/facade kit and exports one GLB for Godot.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_kit.py -- assets/models/kit/kit.glb

Spec: docs/specs/14-building-kit.md. One named mesh object per piece; glow parts
(lit panes, sign inserts, lamps) are separate objects named Glow_<Piece>.

Piece frame, written here in GODOT axes via the g*() helpers: origin at the bottom
centre of a 2 m bay on the wall surface, +X along the wall, +Y up, +Z out of the
wall. (Blender: x = x, y = -z, z = y; the glTF Y-up export maps it back.)
Strip pieces (Ledge, Cornice, Parapet, Trim*) are 1 m long and get stretched
along X (TrimPilaster: along Y) by the placer. Everything that touches is joined
with EXACT booleans so meshes stay manifold and the edge builder traces clean
feature edges, with no seams on coplanar faces.
"""
import math
import sys

import bmesh
import bpy

BAY = 2.0
FLOOR = 3.0


# --- Primitive helpers (Godot frame) -------------------------------------------------
def to_b(p):
    x, y, z = p
    return (x, -z, y)


def g_rot(rot):
    """Godot single-axis euler degrees (rx, ry, rz) -> Blender euler radians."""
    rx, ry, rz = rot
    return (math.radians(rx), math.radians(-rz), math.radians(ry))


def gbox(size, center, rot=(0, 0, 0), name="p"):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=to_b(center), rotation=g_rot(rot))
    o = bpy.context.active_object
    o.name = name
    sx, sy, sz = size
    o.scale = (sx, sz, sy)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o


def gcyl(radius, depth, center, axis="y", verts=8, name="c"):
    """Cylinder along a Godot axis ('y' up, 'x' along the wall, 'z' out)."""
    rot = {"y": (0, 0, 0), "x": (0, math.radians(90), 0), "z": (math.radians(90), 0, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=to_b(center), rotation=rot)
    o = bpy.context.active_object
    o.name = name
    return o


def gcone(r1, r2, depth, center, verts=8, name="cone"):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=to_b(center))
    o = bpy.context.active_object
    o.name = name
    return o


def apply_mods(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def cut(o, *cutters):
    for c in cutters:
        m = o.modifiers.new("Cut", "BOOLEAN")
        m.operation = "DIFFERENCE"
        m.object = c
        m.solver = "EXACT"
        apply_mods(o)
        bpy.data.objects.remove(c, do_unlink=True)
    return o


def union(parts):
    """EXACT union of all parts into parts[0]; the others are deleted."""
    base = parts[0]
    rest = parts[1:]
    if rest:
        coll = bpy.data.collections.new("UnionTmp")
        bpy.context.scene.collection.children.link(coll)
        for p in rest:
            for c in list(p.users_collection):
                c.objects.unlink(p)
            coll.objects.link(p)
        m = base.modifiers.new("Union", "BOOLEAN")
        m.operation = "UNION"
        m.operand_type = "COLLECTION"
        m.collection = coll
        m.solver = "EXACT"
        apply_mods(base)
        for p in rest:
            bpy.data.objects.remove(p, do_unlink=True)
        bpy.data.collections.remove(coll)
    return base


def frame(w, h, cx, cy, depth, bar, z0=0.0, open_bottom=False):
    """Rectangular frame (box minus a hole) standing on the wall."""
    outer = gbox((w, h, depth), (cx, cy, z0 + depth / 2))
    if open_bottom:
        hole = gbox((w - 2 * bar, h - bar + 0.2, depth + 0.2), (cx, cy - (bar + 0.2) / 2, z0 + depth / 2))
    else:
        hole = gbox((w - 2 * bar, h - 2 * bar, depth + 0.2), (cx, cy, z0 + depth / 2))
    return cut(outer, hole)


def grooves_y(o, x0, x1, ys, z_front, depth=0.015, height=0.025):
    """Horizontal grooves cut into a front face at z_front."""
    for y in ys:
        cut(o, gbox((x1 - x0, height, depth * 2), ((x0 + x1) / 2, y, z_front)))
    return o


def finish(o, name):
    """Clean up a piece: merge doubles, dissolve coplanar splits, flat shading, name."""
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.0), use_dissolve_boundaries=False,
                             verts=bm.verts, edges=bm.edges)
    bm.to_mesh(o.data)
    bm.free()
    for p in o.data.polygons:
        p.use_smooth = False
    o.name = name
    o.data.name = name
    PIECES.append(o)
    return o


PIECES = []


# --- Windows -----------------------------------------------------------------------
def window_core(w=1.2, h=1.6, y0=0.85, bar=0.1, depth=0.08, mullions=False, sill=True, lintel=True, pane=True):
    cy = y0 + h / 2
    parts = [frame(w, h, 0, cy, depth, bar)]
    if pane:  # recessed dark pane: gives the inner rectangle at pane depth
        parts.append(gbox((w - 2 * bar + 0.02, h - 2 * bar + 0.02, 0.03), (0, cy, 0.015)))
    if sill:
        parts.append(gbox((w + 0.24, 0.08, 0.17), (0, y0 - 0.04, 0.085)))
    if lintel:
        parts.append(gbox((w + 0.16, 0.12, 0.06), (0, y0 + h + 0.06, 0.03)))
    if mullions:
        parts.append(gbox((0.06, h - 2 * bar + 0.02, 0.06), (0, cy, 0.03)))
        parts.append(gbox((w - 2 * bar + 0.02, 0.06, 0.06), (0, y0 + h * 0.66, 0.03)))
    return union(parts)


def build_windows():
    finish(window_core(), "WinPlain")
    finish(window_core(mullions=True), "WinMullion")
    # Shutters: narrower window, louvred leaves either side.
    parts = [window_core(w=1.0, h=1.6)]
    leaves = []
    for sx in (-1, 1):
        leaf = gbox((0.42, 1.6, 0.045), (sx * 0.74, 0.85 + 0.8, 0.0225))
        grooves_y(leaf, sx * 0.74 - 0.17, sx * 0.74 + 0.17, [1.35, 1.95], 0.045)
        leaves.append(leaf)
    finish(union(parts + leaves), "WinShutter")
    # Lit window: mullioned frame; the glow pane sits in front of the dark pane, behind the mullions.
    finish(window_core(mullions=True), "WinLit")
    finish(gbox((1.0, 1.4, 0.006), (0, 1.65, 0.033)), "Glow_WinLit")
    # Lit window with a half-drawn blind.
    core = window_core()
    blind = gbox((1.02, 0.8, 0.012), (0, 2.35 - 0.4, 0.039))
    grooves_y(blind, -0.5, 0.5, [1.75, 2.0], 0.045, depth=0.004, height=0.02)
    finish(union([core, blind]), "WinLitBlind")
    finish(gbox((1.0, 1.4, 0.006), (0, 1.65, 0.033)), "Glow_WinLitBlind")
    # Curtain-wall ribbon (towers): full-bay mullion at the left edge, sill + head transoms.
    def band():
        return union([
            gbox((0.1, FLOOR, 0.14), (-BAY / 2 + 0.05, FLOOR / 2, 0.07)),
            gbox((BAY, 0.12, 0.09), (0, 0.9, 0.045)),
            gbox((BAY, 0.1, 0.09), (0, 2.9, 0.045)),
            gbox((0.05, 1.9, 0.06), (0, 1.9, 0.03)),
        ])
    finish(band(), "WinBand")
    finish(band(), "WinBandLit")
    finish(gbox((1.86, 1.86, 0.006), (0.04, 1.9, 0.012)), "Glow_WinBandLit")
    # Small house window with a cross mullion.
    finish(window_core(w=0.9, h=1.1, y0=1.0, bar=0.08, depth=0.07, mullions=True), "WinSmall")


# --- Wall pieces --------------------------------------------------------------------
def build_wall():
    vent = frame(0.9, 0.6, 0, 2.2, 0.06, 0.06)
    slats = [gbox((0.8, 0.04, 0.04), (0, 2.08 + k * 0.12, 0.02)) for k in range(3)]
    back = gbox((0.8, 0.5, 0.015), (0, 2.2, 0.0075))
    finish(union([vent, back] + slats), "PanelVent")
    # Inset panel for blank bays (warehouses, firewalls).
    finish(union([frame(1.7, 2.6, 0, 1.5, 0.04, 0.07)]), "PanelInset")
    # Strips: 1 m long, stretched along X by the placer.
    finish(gbox((1.0, 0.16, 0.22), (0, 0, 0.11)), "Ledge")
    finish(union([gbox((1.0, 0.3, 0.3), (0, -0.25, 0.15)), gbox((1.0, 0.14, 0.46), (0, -0.05, 0.23)),
                  gbox((1.0, 0.1, 0.18), (0, -0.45, 0.09))]), "Cornice")
    # Parapet sits on the roof at the wall line (z <= 0 is above the roof).
    finish(union([gbox((1.0, 0.8, 0.25), (0, 0.4, -0.125)), gbox((1.0, 0.1, 0.4), (0, 0.85, -0.12))]), "Parapet")
    # Pipe run (3 m) with a collar and a wall bracket at its base.
    pipe = union([
        gcyl(0.08, FLOOR, (0, FLOOR / 2, 0.16), verts=6),
        gcyl(0.11, 0.1, (0, 0.05, 0.16), verts=6),
        gbox((0.06, 0.06, 0.12), (0, 0.05, 0.05)),
    ])
    finish(pipe, "PipeV")
    top = union([
        gcyl(0.08, 0.7, (0, 0.35, 0.16), verts=6),
        gcyl(0.11, 0.1, (0, 0.05, 0.16), verts=6),
        gbox((0.2, 0.2, 0.2), (0, 0.75, 0.16)),
        gcyl(0.08, 0.2, (0, 0.75, 0.0), axis="z", verts=6),
    ])
    finish(top, "PipeTop")


# --- Attachments --------------------------------------------------------------------
def build_attachments():
    # AC unit: body with a fan grille and side slots, two brackets.
    body = gbox((0.8, 0.55, 0.42), (0, 0.4, 0.29))
    cut(body, gcyl(0.17, 0.06, (-0.15, 0.4, 0.5), axis="z", verts=8))
    for y in (0.34, 0.48):
        cut(body, gbox((0.22, 0.03, 0.04), (0.24, y, 0.5)))
    hub = gcyl(0.05, 0.06, (-0.15, 0.4, 0.48), axis="z", verts=6)
    brackets = [gbox((0.05, 0.05, 0.5), (sx * 0.3, 0.1, 0.25)) for sx in (-1, 1)]
    brackets += [gbox((0.05, 0.3, 0.05), (sx * 0.3, 0.2, 0.025)) for sx in (-1, 1)]
    finish(union([body, hub] + brackets), "AC")

    # Balcony: tall door window, slab, railing.
    door = window_core(w=1.0, h=2.3, y0=0.0, bar=0.09, sill=False, mullions=True)
    slab = gbox((1.9, 0.15, 1.0), (0, -0.075, 0.5))
    rail = [gbox((1.9, 0.05, 0.05), (0, 1.0, 0.97)), gbox((1.9, 0.04, 0.04), (0, 0.15, 0.97))]
    for sx in (-1, 1):
        rail.append(gbox((0.05, 0.05, 1.0), (sx * 0.925, 1.0, 0.5)))
        rail.append(gbox((0.04, 0.04, 1.0), (sx * 0.925, 0.15, 0.5)))
        rail.append(gbox((0.04, 1.0, 0.04), (sx * 0.925, 0.5, 0.5)))
    for k in range(1, 5):
        rail.append(gbox((0.03, 1.0, 0.03), (-0.925 + k * (1.85 / 5), 0.5, 0.97)))
    brk = [gbox((0.06, 0.25, 0.6), (sx * 0.7, -0.27, 0.3)) for sx in (-1, 1)]
    finish(union([slab] + rail + brk), "Balcony")
    finish(door, "BalconyDoor")

    # Fire escape (2 bays wide, one floor): platform, railing, stair up to the next floor.
    def platform_and_rail():
        p = [gbox((3.8, 0.08, 1.2), (0, -0.04, 0.6))]
        p.append(gbox((3.8, 0.05, 0.05), (0, 1.0, 1.18)))
        for k in range(3):
            p.append(gbox((0.04, 1.02, 0.04), (-1.88 + k * 1.88, 0.5, 1.18)))
        for sx in (-1, 1):
            p.append(gbox((0.04, 0.05, 1.2), (sx * 1.88, 1.0, 0.6)))
        p += [gbox((0.06, 0.06, 1.2), (sx * 1.4, -0.11, 0.6)) for sx in (-1, 1)]
        return p

    def stair():
        run, rise = 2.5, 2.96
        ang = math.degrees(math.atan2(rise, run))
        length = math.hypot(run, rise)
        x0, x1 = -1.3, -1.3 + run
        cx, cy = (x0 + x1) / 2, rise / 2
        s = [gbox((length, 0.12, 0.04), (cx, cy, z), rot=(0, 0, ang)) for z in (0.28, 0.92)]
        for k in range(1, 7):
            t = k / 7
            s.append(gbox((0.22, 0.035, 0.66), (x0 + run * t, rise * t - 0.02, 0.6)))
        # Hand rail.
        s.append(gbox((length, 0.04, 0.04), (cx, cy + 0.9, 0.92), rot=(0, 0, ang)))
        s.append(gbox((0.04, 0.9, 0.04), (x1 - 0.1, rise - 0.5, 0.92)))
        return s

    finish(union(platform_and_rail() + stair()), "FireEscape")
    top = platform_and_rail()
    # Roof ladder.
    for sx in (-0.25, 0.25):
        top.append(gbox((0.04, 3.2, 0.04), (1.4 + sx, 1.6, 0.15)))
    for k in range(4):
        top.append(gbox((0.5, 0.03, 0.03), (1.4, 0.5 + k * 0.7, 0.15)))
    top.append(gbox((0.06, 0.06, 0.15), (1.4, 2.0, 0.07)))
    finish(union(top), "FireEscapeTop")
    lad = []
    for sx in (-0.22, 0.22):
        lad.append(gbox((0.04, 2.4, 0.04), (-1.5 + sx, -1.2, 1.0)))
    for k in range(5):
        lad.append(gbox((0.46, 0.03, 0.03), (-1.5, -2.1 + k * 0.45, 1.0)))
    finish(union(lad), "FireEscapeLadder")

    # Awning: sloped canopy, valance, two struts; glow strip under the valance.
    tilt = 20.0
    depth = 1.2
    canopy = gbox((1.9, 0.06, depth), (0, 2.95 - depth / 2 * math.sin(math.radians(tilt)), depth / 2 * math.cos(math.radians(tilt))),
                  rot=(tilt, 0, 0))
    front_y = 2.95 - depth * math.sin(math.radians(tilt))
    front_z = depth * math.cos(math.radians(tilt))
    valance = gbox((1.9, 0.22, 0.04), (0, front_y - 0.09, front_z - 0.02))
    struts = []
    for sx in (-0.8, 0.8):
        L = math.hypot(front_z - 0.1, front_y - 2.2)
        a = math.degrees(math.atan2(front_y - 2.2, front_z - 0.1))
        struts.append(gbox((0.04, 0.04, L), (sx, (2.2 + front_y) / 2 - 0.03, (0.1 + front_z) / 2 - 0.02), rot=(-a, 0, 0)))
    struts += [gbox((0.12, 0.12, 0.04), (sx, 2.2, 0.02)) for sx in (-0.8, 0.8)]
    finish(union([canopy, valance] + struts), "Awning")
    finish(gbox((1.8, 0.035, 0.02), (0, front_y - 0.2, front_z - 0.01)), "Glow_Awning")

    # Blade sign on a bracket (perpendicular to the wall), hung 0.2 m above the floor line.
    arm = gbox((0.08, 0.08, 1.35), (0, 3.0, 0.675))
    strut = gbox((0.05, 0.05, math.hypot(0.9, 0.7)), (0, 2.6, 0.45), rot=(math.degrees(math.atan2(0.7, 0.9)), 0, 0))
    plate = gbox((0.2, 0.25, 0.05), (0, 2.85, 0.025))
    blade = gbox((0.12, 2.6, 0.9), (0, 1.65, 0.8))
    cut(blade, gbox((0.3, 2.36, 0.7), (0, 1.65, 0.8)))
    hangers = [gbox((0.03, 0.08, 0.03), (0, 2.98, z)) for z in (0.45, 1.15)]
    finish(union([arm, strut, plate, blade] + hangers), "SignBracket")
    finish(gbox((0.04, 2.36, 0.7), (0, 1.65, 0.8)), "Glow_SignBracket")


# --- Ground floor -------------------------------------------------------------------
def build_ground():
    # Door bay: frame open at the bottom, recessed panelled door, canopy, lamp.
    fr = frame(1.3, 2.5, 0, 1.25, 0.1, 0.12, open_bottom=True)
    leaf = gbox((1.08, 2.4, 0.03), (0, 1.2, 0.015))
    cut(leaf, gbox((0.4, 0.5, 0.03), (0, 1.75, 0.03)))
    grooves_y(leaf, -0.4, 0.4, [0.9], 0.03, depth=0.01)
    canopy = gbox((1.7, 0.08, 0.55), (0, 2.62, 0.275))
    brk = [gbox((0.05, 0.25, 0.4), (sx * 0.7, 2.47, 0.2)) for sx in (-1, 1)]
    finish(union([fr, leaf, canopy] + brk), "DoorBay")
    finish(gbox((0.9, 0.03, 0.05), (0, 2.565, 0.4)), "Glow_DoorBay")

    def shop_base():
        kick = gbox((1.94, 0.4, 0.08), (0, 0.2, 0.04))
        band = gbox((1.96, 0.45, 0.18), (0, 2.68, 0.09))
        cut(band, gbox((1.66, 0.22, 0.04), (0, 2.68, 0.18)))
        return [kick, band]

    disp = frame(1.94, 2.06, 0, 1.43, 0.08, 0.08)
    mull = gbox((0.06, 1.92, 0.06), (0.25, 1.43, 0.03))
    finish(union(shop_base() + [disp, mull]), "ShopOpen")
    g1 = gbox((1.62, 0.18, 0.01), (0, 2.68, 0.165))
    g2 = gbox((1.76, 1.88, 0.006), (0, 1.43, 0.01))
    finish(union([g1, g2]), "Glow_ShopOpen")

    shutter = gbox((1.86, 1.86, 0.06), (0, 1.33, 0.03))
    grooves_y(shutter, -0.9, 0.9, [0.75 + k * 0.38 for k in range(4)], 0.06, depth=0.012, height=0.02)
    housing = gbox((1.94, 0.22, 0.2), (0, 2.34, 0.1))
    guides = [gbox((0.06, 2.0, 0.1), (sx * 0.95, 1.3, 0.05)) for sx in (-1, 1)]
    finish(union(shop_base() + [shutter, housing] + guides), "ShopShutter")
    finish(gbox((1.62, 0.18, 0.01), (0, 2.68, 0.165)), "Glow_ShopShutter")

    # Tower lobby glass: full bay, transom, dim lit pane.
    lob = union([
        gbox((0.12, FLOOR, 0.16), (-BAY / 2 + 0.06, FLOOR / 2, 0.08)),
        gbox((BAY, 0.12, 0.12), (0, 0.06, 0.06)),
        gbox((BAY, 0.1, 0.1), (0, 2.3, 0.05)),
        gbox((BAY, 0.18, 0.14), (0, 2.91, 0.07)),
        gbox((0.05, 2.2, 0.06), (0.1, 1.2, 0.03)),
    ])
    finish(lob, "Lobby")
    finish(gbox((1.84, 2.14, 0.006), (0.06, 1.19, 0.01)), "Glow_Lobby")


# --- Roof ---------------------------------------------------------------------------
def build_roof():
    parts = []
    for sx in (-0.75, 0.75):
        for sz in (-0.75, 0.75):
            parts.append(gbox((0.14, 1.3, 0.14), (sx, 0.65, sz)))
    parts.append(gbox((2.0, 0.12, 2.0), (0, 1.26, 0)))
    tank = gcyl(1.0, 1.8, (0, 1.32 + 0.9, 0), verts=8)
    parts.append(tank)
    parts.append(gcone(1.08, 0.12, 0.55, (0, 3.12 + 0.275, 0), verts=8))
    parts.append(gcyl(1.04, 0.06, (0, 2.2, 0), verts=8))
    finish(union(parts), "WaterTank")

    ant = [gbox((0.4, 0.06, 0.4), (0, 0.03, 0)), gbox((0.07, 4.0, 0.07), (0, 2.0, 0))]
    for y, w in ((2.4, 1.3), (3.0, 0.9), (3.5, 0.55)):
        ant.append(gbox((w, 0.04, 0.04), (0, y, 0)))
    for sx in (-1, 1):
        ant.append(gbox((0.03, math.hypot(0.6, 1.8), 0.03), (sx * 0.3, 0.9, 0), rot=(0, 0, sx * 18.4)))
    finish(union(ant), "Antenna")
    finish(gbox((0.12, 0.12, 0.12), (0, 4.06, 0)), "Glow_Antenna")

    rac = gbox((1.6, 0.9, 1.2), (0, 0.55, 0))
    for sx in (-0.4, 0.4):
        cut(rac, gcyl(0.32, 0.08, (sx, 1.0, 0), verts=6))
    for y in (0.45, 0.65):
        cut(rac, gbox((1.2, 0.04, 0.04), (0, y, 0.6)))
    hubs = [gcyl(0.08, 0.06, (sx, 0.97, 0), verts=6) for sx in (-0.4, 0.4)]
    rails = [gbox((1.7, 0.1, 0.1), (0, 0.05, sz)) for sz in (-0.45, 0.45)]
    finish(union([rac] + hubs + rails), "RoofAC")


# --- Interior trim ------------------------------------------------------------------
def build_trim():
    p = [frame(1.6, 1.5, 0, 1.95, 0.025, 0.05), frame(1.6, 0.5, 0, 0.5, 0.025, 0.05)]
    finish(union(p), "TrimPanel")
    slot = frame(1.7, 0.2, 0, 2.7, 0.06, 0.04)
    finish(union([slot, gbox((1.66, 0.16, 0.01), (0, 2.7, 0.005))]), "TrimLight")
    finish(gbox((1.62, 0.12, 0.006), (0, 2.7, 0.013)), "Glow_TrimLight")
    finish(gbox((1.0, 0.16, 0.035), (0, 0.08, 0.0175)), "TrimBase")
    finish(union([gbox((1.0, 0.06, 0.05), (0, 1.0, 0.025)), gbox((1.0, 0.04, 0.03), (0, 0.955, 0.015))]), "TrimRail")
    finish(union([gbox((1.0, 0.12, 0.05), (0, -0.06, 0.025)), gbox((1.0, 0.07, 0.09), (0, -0.145, 0.045))]), "TrimCrown")
    finish(gbox((0.36, 1.0, 0.1), (0, 0.5, 0.05)), "TrimPilaster")


def check_manifold(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bad = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    bm.free()
    return bad


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "kit.glb"
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    build_windows()
    build_wall()
    build_attachments()
    build_ground()
    build_roof()
    build_trim()
    names = {o.name for o in PIECES}
    for o in list(bpy.data.objects):
        if o not in PIECES:
            bpy.data.objects.remove(o, do_unlink=True)
    for o in PIECES:
        bad = check_manifold(o)
        print(f"{o.name}: {len(o.data.vertices)} verts, {len(o.data.polygons)} faces" + (f"  NON-MANIFOLD edges={bad}" if bad else ""))
    print(f"{len(names)} pieces")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE", export_normals=True)
    print("exported", out)


main()
