"""Builds the shared low-poly character (body + guard gear) and exports a GLB.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_character.py -- assets/models/characters/body.glb

Rigid parts whose origins sit exactly on the NeonMannequin joints (Godot
coords in brackets): Pelvis (0, 0.98, 0), HipL/R (±0.11, 0.94, 0),
KneeL/R (±0.11, 0.49, 0), Chest (0, 1.32, 0), ShoulderL/R (±0.26, 1.50, 0),
Head (0, 1.74, 0). Blender is Z-up with the character facing +Y
(= Godot -Z after export); Godot y = Blender z.
Objects: Pelvis, Chest, Head, ArmL, ArmR, ThighL, ThighR, ShinL, ShinR
(the base body) and Gear_<Pivot>_<name> (guard kit, optional in Godot).
Objects named Glow_<Pivot>_<name> render as solid light (the visor).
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


def clear():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def frustum(name, bottom, top, z0, z1, sides=6, offset=(0, 0, 0), top_offset=(0, 0, 0)):
    """Faceted tapered prism from z0 to z1; bottom/top are (rx, ry) radii."""
    bm = bmesh.new()
    rings = []
    for (rx, ry), z, off in ((bottom, z0, offset), (top, z1, top_offset)):
        ring = []
        for i in range(sides):
            a = (i + 0.5) / sides * math.tau
            ring.append(bm.verts.new((off[0] + rx * math.cos(a), off[1] + ry * math.sin(a), z + off[2])))
        rings.append(ring)
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[1])
    return to_object(name, bm)


def block(name, size, loc, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o


def gem(name, radii, loc, subdiv=1):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv, radius=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = radii
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o


def to_object(name, bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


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
    # Origin on the joint so Godot can drop the part straight onto its pivot.
    bpy.context.scene.cursor.location = Vector(JOINTS[joint])
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    for p in o.data.polygons:
        p.use_smooth = False
    return o


def mirror_x(objs_fn, side):
    return objs_fn(-1 if side == "L" else 1)


def body():
    # Pelvis: hip block with a crotch wedge.
    join("Pelvis", [
        frustum("PelvisBlock", (0.15, 0.1), (0.16, 0.105), 0.86, 1.07, sides=6),
        block("Crotch", (0.1, 0.12, 0.08), (0, 0, 0.86)),
    ], "Pelvis")
    # Chest: abdomen + ribcage that widens to the shoulders, pecs and shoulder blades.
    join("Chest", [
        frustum("Abdomen", (0.15, 0.1), (0.16, 0.11), 1.06, 1.24, sides=6),
        frustum("Ribcage", (0.16, 0.11), (0.21, 0.13), 1.24, 1.5, sides=8),
        frustum("Yoke", (0.21, 0.13), (0.12, 0.09), 1.5, 1.58, sides=8),
        block("PecL", (0.13, 0.04, 0.1), (-0.075, 0.115, 1.42), rot=(8, 0, 6)),
        block("PecR", (0.13, 0.04, 0.1), (0.075, 0.115, 1.42), rot=(8, 0, -6)),
        block("Spine", (0.08, 0.04, 0.3), (0, -0.12, 1.36)),
    ], "Chest")
    # Head: faceted skull, jaw, brow ridge, neck. Faceless by design.
    join("Head", [
        gem("Skull", (0.095, 0.11, 0.125), (0, -0.005, 1.765), subdiv=1),
        frustum("Jaw", (0.06, 0.07), (0.085, 0.095), 1.635, 1.72, sides=6, offset=(0, 0.015, 0), top_offset=(0, 0.01, 0)),
        block("Brow", (0.15, 0.04, 0.025), (0, 0.095, 1.79)),
        frustum("Neck", (0.055, 0.055), (0.05, 0.05), 1.56, 1.66, sides=6),
    ], "Head")
    for side, sx in (("L", -1), ("R", 1)):
        x = 0.26 * sx
        join(f"Arm{side}", [
            gem(f"Delt{side}", (0.075, 0.075, 0.07), (x, 0, 1.5), subdiv=1),
            frustum(f"Upper{side}", (0.05, 0.05), (0.062, 0.06), 1.22, 1.48, sides=6, offset=(x + 0.004 * sx, 0, 0), top_offset=(x, 0, 0)),
            gem(f"Elbow{side}", (0.048, 0.048, 0.045), (x + 0.005 * sx, 0, 1.215), subdiv=1),
            frustum(f"Fore{side}", (0.036, 0.034), (0.05, 0.046), 0.98, 1.21, sides=6, offset=(x + 0.01 * sx, 0.01, 0), top_offset=(x + 0.005 * sx, 0, 0)),
            block(f"Hand{side}", (0.05, 0.085, 0.1), (x + 0.012 * sx, 0.012, 0.925)),
            block(f"Thumb{side}", (0.025, 0.03, 0.05), (x - 0.01 * sx, 0.05, 0.94), rot=(0, 0, 20 * sx)),
        ], f"Shoulder{side}")
        hx = 0.11 * sx
        join(f"Thigh{side}", [
            frustum(f"ThighM{side}", (0.07, 0.07), (0.095, 0.09), 0.5, 0.94, sides=6, offset=(hx, 0, 0), top_offset=(hx + 0.01 * sx, 0, 0)),
            gem(f"Kneecap{side}", (0.05, 0.04, 0.045), (hx, 0.045, 0.5), subdiv=1),
        ], f"Hip{side}")
        join(f"Shin{side}", [
            frustum(f"Calf{side}", (0.045, 0.045), (0.065, 0.065), 0.09, 0.48, sides=6, offset=(hx, 0, 0), top_offset=(hx, -0.01, 0)),
            block(f"Foot{side}", (0.085, 0.22, 0.07), (hx, 0.05, 0.035)),
            block(f"Toe{side}", (0.08, 0.06, 0.05), (hx, 0.175, 0.025), rot=(-15, 0, 0)),
        ], f"Knee{side}")


def gear():
    """Guard kit: vest with plates and pouches, shoulder pads, belt + holster, knee pads, helmet + visor."""
    join("Gear_Chest_Vest", [
        frustum("VestTorso", (0.175, 0.125), (0.215, 0.145), 1.08, 1.48, sides=8),
        block("PlateFront", (0.26, 0.03, 0.24), (0, 0.15, 1.35)),
        block("PlateBack", (0.26, 0.03, 0.26), (0, -0.155, 1.34)),
        block("PouchL", (0.07, 0.04, 0.07), (-0.08, 0.17, 1.17)),
        block("PouchM", (0.07, 0.04, 0.07), (0, 0.17, 1.17)),
        block("PouchR", (0.07, 0.04, 0.07), (0.08, 0.17, 1.17)),
        block("Collar", (0.2, 0.15, 0.04), (0, 0, 1.52)),
    ], "Chest")
    for side, sx in (("L", -1), ("R", 1)):
        join(f"Gear_Shoulder{side}_Pad", [
            block(f"Pad{side}", (0.13, 0.15, 0.04), (0.28 * sx, 0, 1.56), rot=(0, 18 * sx, 0)),
            block(f"Pad2{side}", (0.1, 0.13, 0.035), (0.31 * sx, 0, 1.5), rot=(0, 40 * sx, 0)),
        ], f"Shoulder{side}")
        join(f"Gear_Hip{side}_KneePad", [
            block(f"KneePad{side}", (0.09, 0.05, 0.11), (0.11 * sx, 0.07, 0.52)),
        ], f"Hip{side}")
        join(f"Gear_Knee{side}_Boot", [
            frustum(f"Boot{side}", (0.06, 0.07), (0.06, 0.06), 0.06, 0.2, sides=6, offset=(0.11 * sx, 0.01, 0), top_offset=(0.11 * sx, 0, 0)),
        ], f"Knee{side}")
    join("Gear_Pelvis_Belt", [
        frustum("BeltBand", (0.165, 0.115), (0.165, 0.115), 1.02, 1.07, sides=8),
        block("Holster", (0.05, 0.1, 0.16), (0.18, 0.01, 0.96)),
        block("Buckle", (0.06, 0.02, 0.04), (0, 0.118, 1.045)),
    ], "Pelvis")
    join("Gear_Head_Helmet", [
        gem("Shell", (0.11, 0.125, 0.1), (0, -0.01, 1.8), subdiv=1),
        block("Rim", (0.23, 0.26, 0.025), (0, 0.0, 1.745)),
        block("EarL", (0.03, 0.07, 0.07), (-0.105, -0.005, 1.73)),
        block("EarR", (0.03, 0.07, 0.07), (0.105, -0.005, 1.73)),
    ], "Head")
    join("Glow_Head_Visor", [block("Visor", (0.17, 0.02, 0.028), (0, 0.112, 1.765))], "Head")


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "body.glb"
    clear()
    body()
    gear()
    total = 0
    for o in bpy.data.objects:
        if o.type == "MESH":
            total += len(o.data.polygons)
            print(f"{o.name}: {len(o.data.polygons)} faces, origin {tuple(round(c, 3) for c in o.location)}")
    print("total faces", total)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", out)


main()
