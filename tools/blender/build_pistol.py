"""Builds Rhett's pistol + right hand + sleeve and exports a GLB for Godot.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_pistol.py -- assets/models/pistol/pistol.glb

Axes: barrel points +Y in Blender (= -Z, "forward", in Godot after the glTF
Y-up conversion), up is +Z. Units: metres. Objects: Gun, Hand, Sleeve;
empties Muzzle and Eject mark the VFX points. Flat-shaded, low-poly with bevels
and boolean cuts so the edge-line builder has real detail to trace.
"""
import math
import sys

import bpy
from mathutils import Euler, Matrix, Vector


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


def cyl(name, radius, depth, loc, rot=(90, 0, 0), verts=8):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc,
                                        rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    o.name = name
    return o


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


def apply_mods(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def join(name, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name
    o.data.name = name
    for p in o.data.polygons:
        p.use_smooth = False
    return o


def empty(name, loc):
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=loc)
    o = bpy.context.active_object
    o.name = name
    o.empty_display_size = 0.01
    return o


def build_gun():
    parts = []
    # Slide: bevelled box with rear serrations, an ejection port and sights.
    slide = box("Slide", (0.026, 0.19, 0.032), (0, 0.095, 0.0))
    bevel(slide, 0.003)
    for i in range(7):
        for side in (-1, 1):
            g = box("Serration", (0.006, 0.0018, 0.024), (side * 0.0135, 0.014 + i * 0.0042, 0.002))
            cut(slide, g)
    cut(slide, box("Port", (0.014, 0.034, 0.012), (0.008, 0.093, 0.013)))
    # Lightening cut on top of the slide, front half.
    cut(slide, box("TopCut", (0.012, 0.06, 0.006), (0, 0.15, 0.017)))
    parts.append(slide)
    parts.append(box("FrontSight", (0.0045, 0.006, 0.006), (0, 0.181, 0.019)))
    rear = box("RearSight", (0.022, 0.007, 0.007), (0, 0.009, 0.0195))
    cut(rear, box("Notch", (0.0045, 0.02, 0.006), (0, 0.009, 0.0235)))
    parts.append(rear)
    # Barrel crown with a bore.
    barrel = cyl("Barrel", 0.0072, 0.01, (0, 0.193, 0.002), verts=10)
    cut(barrel, cyl("Bore", 0.0042, 0.03, (0, 0.193, 0.002), verts=10))
    parts.append(barrel)
    # Frame + dust cover with an accessory rail.
    frame = box("Frame", (0.024, 0.165, 0.02), (0, 0.083, -0.026))
    bevel(frame, 0.002)
    parts.append(frame)
    rail = box("Rail", (0.02, 0.045, 0.006), (0, 0.145, -0.039))
    for i in range(3):
        cut(rail, box("RailSlot", (0.03, 0.004, 0.004), (0, 0.13 + i * 0.014, -0.041)))
    parts.append(rail)
    # Trigger guard (squared "D") and trigger.
    parts.append(box("GuardBottom", (0.011, 0.05, 0.006), (0, 0.075, -0.06)))
    parts.append(box("GuardFront", (0.011, 0.006, 0.03), (0, 0.098, -0.047), rot=(-12, 0, 0)))
    parts.append(box("Trigger", (0.005, 0.007, 0.02), (0, 0.074, -0.045), rot=(-18, 0, 0)))
    # Grip: tilted, with side grooves, a beavertail and the magazine base plate.
    grip = box("Grip", (0.029, 0.047, 0.108), (0, 0.022, -0.078), rot=(-18, 0, 0))
    bevel(grip, 0.004)
    gm = Matrix.Translation((0, 0.022, -0.078)) @ Euler((math.radians(-18), 0, 0)).to_matrix().to_4x4()
    for i in range(6):
        for side in (-1, 1):
            p = gm @ Vector((side * 0.0148, 0.0, -0.04 + i * 0.013))
            g = box("GripGroove", (0.004, 0.06, 0.003), p, rot=(-18, 0, 0))
            cut(grip, g)
    parts.append(grip)
    parts.append(box("Beavertail", (0.024, 0.02, 0.008), (0, -0.006, -0.03), rot=(25, 0, 0)))
    parts.append(box("MagBase", (0.031, 0.052, 0.009), (0, 0.003, -0.133), rot=(-18, 0, 0)))
    parts.append(box("Hammer", (0.008, 0.01, 0.012), (0, -0.003, 0.004), rot=(20, 0, 0)))
    return join("Gun", parts)


def build_hand():
    """Low-poly gloved right hand wrapped around the grip (cyberware seams come from the edges)."""
    gm = Matrix.Translation((0, 0.022, -0.078)) @ Euler((math.radians(-18), 0, 0)).to_matrix().to_4x4()
    rot = (-18, 0, 0)

    def g(p):
        return gm @ Vector(p)

    parts = [
        box("Palm", (0.026, 0.07, 0.085), g((0.03, -0.006, 0.004)), rot),
        box("Knuckles", (0.022, 0.05, 0.03), g((0.034, 0.03, 0.03)), rot),
    ]
    # Thumb along the left side of the frame, pointing forward.
    parts.append(box("Thumb1", (0.017, 0.032, 0.017), g((-0.022, 0.012, 0.05)), (-18, 0, -10)))
    parts.append(box("Thumb2", (0.015, 0.028, 0.015), g((-0.02, 0.04, 0.056)), (-18, 0, -4)))
    # Index finger straight along the frame (trigger discipline), right side.
    parts.append(box("Index1", (0.016, 0.034, 0.016), g((0.023, 0.04, 0.05)), rot))
    parts.append(box("Index2", (0.015, 0.03, 0.015), g((0.021, 0.07, 0.052)), rot))
    # Middle, ring, little fingers wrapping the front of the grip.
    for k, z in enumerate((0.02, -0.005, -0.03)):
        w = 0.017 - k * 0.0012
        parts.append(box(f"F{k}a", (w, 0.03, w), g((0.022, 0.034, z)), rot))
        parts.append(box(f"F{k}b", (0.034, w, w), g((0.004, 0.038, z)), rot))
        parts.append(box(f"F{k}c", (w, 0.022, w), g((-0.02, 0.03, z)), rot))
    hand = join("Hand", parts)
    bevel(hand, 0.0025, angle=50)
    return hand


def build_sleeve():
    """Wrist, cyber-forearm plate and jacket sleeve running back toward the camera."""
    parts = [
        box("Wrist", (0.045, 0.05, 0.05), (0.032, -0.045, -0.06), (20, 0, 0)),
        box("Forearm", (0.058, 0.17, 0.062), (0.036, -0.14, -0.1), (22, 0, 0)),
        box("ArmPlate", (0.03, 0.1, 0.008), (0.066, -0.13, -0.086), (22, 0, 0)),
        box("Cuff", (0.072, 0.03, 0.076), (0.036, -0.215, -0.13), (22, 0, 0)),
        box("Sleeve", (0.08, 0.2, 0.084), (0.038, -0.32, -0.172), (22, 0, 0)),
    ]
    s = join("Sleeve", parts)
    bevel(s, 0.004, angle=50)
    return s


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "pistol.glb"
    clear_scene()
    gun = build_gun()
    build_hand()
    build_sleeve()
    empty("Muzzle", (0, 0.199, 0.002))
    empty("Eject", (0.016, 0.093, 0.013))
    for o in bpy.data.objects:
        if o.type == "MESH":
            print(f"{o.name}: {len(o.data.vertices)} verts, {len(o.data.polygons)} faces")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", out)


main()
