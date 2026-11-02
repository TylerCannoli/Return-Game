"""Builds the smooth, stylised character (no realism: simple glossy forms) and exports a GLB.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_smooth_character.py -- assets/models/characters/smooth.glb

Same rigid parts and joint origins as build_character.py (so NeonMannequin's
pivots, animation and shatter all work): Pelvis, Chest, Head, ArmL/R,
ThighL/R, ShinL/R. Smooth shaded (subdivision), faceless egg head. Thin seam
rings are exported as Glow_<Pivot>_<name> (rendered as solid light).
Blender: Z up, facing +Y (= Godot -Z).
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


def rounded(name, size, loc, top_scale=(1.0, 1.0), bottom_scale=(1.0, 1.0), level=2, rot=(0, 0, 0)):
    """Box tapered top/bottom, then subdivided into a soft pillow shape."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        sx, sy = top_scale if v.co.z > 0 else bottom_scale
        v.co.x *= size[0] * sx
        v.co.y *= size[1] * sy
        v.co.z *= size[2]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = [math.radians(a) for a in rot]
    m = o.modifiers.new("Sub", "SUBSURF")
    m.levels = level
    m.render_levels = level
    apply(o)
    return o


def capsule(name, r0, r1, z0, z1, x=0.0, y=0.0, segments=14):
    """Tapered limb: a cylinder from z0 (radius r0) to z1 (radius r1) with round ends."""
    parts = []
    bpy.ops.mesh.primitive_cone_add(vertices=segments, radius1=r0, radius2=r1, depth=z1 - z0,
                                    location=(x, y, (z0 + z1) / 2), end_fill_type="NOTHING")
    parts.append(bpy.context.active_object)
    for r, z in ((r0, z0), (r1, z1)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=8, radius=r, location=(x, y, z))
        parts.append(bpy.context.active_object)
    return parts


def sphere(name, radii, loc, segments=20, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = radii
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o


def ring(name, radius, minor, loc, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=minor, major_segments=24, minor_segments=4,
                                     location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    o.name = name
    return o


def apply(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def join(name, objs, joint, smooth=True):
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
        p.use_smooth = smooth
    return o


def build():
    join("Head", [
        sphere("Skull", (0.098, 0.112, 0.122), (0, -0.004, 1.79)),
        rounded("Jaw", (0.15, 0.16, 0.13), (0, 0.022, 1.705), top_scale=(1.0, 1.0), bottom_scale=(0.62, 0.72)),
        *capsule("Neck", 0.052, 0.05, 1.56, 1.68),
    ], "Head")
    join("Chest", [
        rounded("Ribcage", (0.42, 0.27, 0.42), (0, 0, 1.42), top_scale=(1.02, 0.98), bottom_scale=(0.86, 0.95)),
        rounded("Waist", (0.32, 0.22, 0.3), (0, 0, 1.17), top_scale=(1.0, 1.0), bottom_scale=(0.98, 1.0)),
        sphere("ShoulderBallL", (0.064, 0.066, 0.062), (-0.215, 0, 1.495)),
        sphere("ShoulderBallR", (0.064, 0.066, 0.062), (0.215, 0, 1.495)),
    ], "Chest")
    join("Pelvis", [
        rounded("Hips", (0.36, 0.24, 0.28), (0, 0, 0.98), top_scale=(0.9, 1.0), bottom_scale=(1.0, 0.95)),
    ], "Pelvis")
    for side, sx in (("L", -1), ("R", 1)):
        x = 0.25 * sx
        join(f"Arm{side}", [
            *capsule(f"Upper{side}", 0.048, 0.058, 1.22, 1.47, x=x - 0.012 * sx),
            *capsule(f"Fore{side}", 0.038, 0.05, 0.99, 1.21, x=x - 0.006 * sx),
            rounded(f"Hand{side}", (0.058, 0.095, 0.12), (x - 0.004 * sx, 0.006, 0.918), top_scale=(1.0, 1.0),
                    bottom_scale=(0.82, 0.85)),
            *capsule(f"Thumb{side}", 0.016, 0.019, 0.9, 0.955, x=x - 0.028 * sx, y=0.04),
        ], f"Shoulder{side}")
        hx = 0.105 * sx
        join(f"Thigh{side}", [*capsule(f"ThighC{side}", 0.072, 0.098, 0.52, 0.9, x=hx)], f"Hip{side}")
        join(f"Shin{side}", [
            *capsule(f"Calf{side}", 0.05, 0.07, 0.1, 0.47, x=hx),
            rounded(f"Foot{side}", (0.105, 0.27, 0.09), (hx, 0.05, 0.042), top_scale=(0.9, 0.8)),
        ], f"Knee{side}")
    # Neon seam rings (rendered as light): neck, waist, wrists, ankles.
    join("Glow_Chest_Neck", [ring("NeckRing", 0.058, 0.005, (0, 0.0, 1.585))], "Chest", smooth=False)
    join("Glow_Pelvis_Waist", [ring("WaistRing", 1.0, 0.004, (0, 0, 1.075))], "Pelvis", smooth=False)
    bpy.context.active_object.scale = (0.168, 0.118, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for side, sx in (("L", -1), ("R", 1)):
        join(f"Glow_Shoulder{side}_Wrist", [ring(f"Wrist{side}", 0.042, 0.005, (0.254 * sx, 0, 0.995))], f"Shoulder{side}", smooth=False)
        join(f"Glow_Knee{side}_Ankle", [ring(f"Ankle{side}", 0.062, 0.005, (0.105 * sx, 0, 0.13))], f"Knee{side}", smooth=False)


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "smooth.glb"
    clear()
    build()
    total = 0
    for o in bpy.data.objects:
        if o.type == "MESH":
            total += len(o.data.polygons)
    print("total faces", total)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", out)


main()
