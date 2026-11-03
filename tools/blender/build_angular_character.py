"""Builds the angular, slightly misshapen low-poly character and exports a GLB.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_angular_character.py -- assets/models/characters/angular.glb

Same joints/part names as the smooth body (build_smooth_character.py), but
built from few segments, no subdivision, flat shaded, with a seeded vertex
jitter so every facet is a little uneven: hand-cut crystal rather than a
clean primitive. Godot draws every polygon edge as a glowing line.
Blender: Z up, facing +Y (= Godot -Z).
"""
import math
import random
import sys

import bmesh
import bpy
from mathutils import Vector

rng = random.Random(77)
JOINTS = {
    "Pelvis": (0, 0, 0.98), "HipL": (-0.11, 0, 0.94), "HipR": (0.11, 0, 0.94),
    "KneeL": (-0.11, 0, 0.49), "KneeR": (0.11, 0, 0.49), "Chest": (0, 0, 1.32),
    "ShoulderL": (-0.26, 0, 1.50), "ShoulderR": (0.26, 0, 1.50), "Head": (0, 0, 1.74),
}


def clear():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def new_object(name, bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def loft(name, rings, segments=7, x=0.0):
    """Faceted section through cross-sections [(z, rx, ry, y_offset)], capped."""
    bm = bmesh.new()
    loops = []
    for z, rx, ry, yo in rings:
        loop = []
        for i in range(segments):
            a = (i + 0.5) / segments * math.tau
            loop.append(bm.verts.new((x + rx * math.cos(a), yo + ry * math.sin(a), z)))
        loops.append(loop)
    for k in range(len(loops) - 1):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((loops[k][i], loops[k][j], loops[k + 1][j], loops[k + 1][i]))
    bm.faces.new(list(reversed(loops[0])))
    bm.faces.new(loops[-1])
    return new_object(name, bm)


def limb(name, r0, r1, z0, z1, x=0.0, y=0.0, segments=6):
    """Faceted limb: a slightly bulging tapered prism with pointed-ish ends."""
    mid = (z0 + z1) / 2
    return loft(name, [
        (z0, r0 * 0.55, r0 * 0.55, y),
        (z0 + (z1 - z0) * 0.12, r0, r0 * 0.95, y),
        (mid, (r0 + r1) * 0.55, (r0 + r1) * 0.5, y + 0.004),
        (z1 - (z1 - z0) * 0.12, r1, r1 * 0.95, y),
        (z1, r1 * 0.55, r1 * 0.55, y),
    ], segments=segments, x=x)


def gem(name, radii, loc):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = radii
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o


def block(name, size, loc, top=(1.0, 1.0), bottom=(1.0, 1.0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        sx, sy = top if v.co.z > 0 else bottom
        v.co.x = v.co.x * size[0] * sx + loc[0]
        v.co.y = v.co.y * size[1] * sy + loc[1]
        v.co.z = v.co.z * size[2] + loc[2]
    return new_object(name, bm)


# Scale for the per-vertex jitter: 1.0 = slightly misshapen, 0.0 = clean and even.
# Override from the command line: ... -- out.glb --jitter 0
JITTER = 1.0


def jitter(o, amount):
    """Seeded per-vertex nudge: the 'slightly misshapen' hand-cut look."""
    amount *= JITTER
    if amount <= 0.0:
        return
    for v in o.data.vertices:
        v.co += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * amount


def join(name, objs, joint, wobble=0.007):
    for o in objs:
        jitter(o, wobble)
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
        p.use_smooth = False
    return o


def build():
    join("Head", [
        gem("Skull", (0.1, 0.115, 0.12), (0, -0.004, 1.79)),
        block("Jaw", (0.14, 0.15, 0.1), (0, 0.025, 1.705), top=(1.0, 1.0), bottom=(0.6, 0.7)),
        limb("Neck", 0.05, 0.047, 1.55, 1.69, segments=5),
    ], "Head", wobble=0.006)
    # Angular V: wide faceted chest, sharp taper to a narrow waist.
    join("Chest", [
        loft("Torso", [
            (1.04, 0.14, 0.095, 0.0),
            (1.15, 0.12, 0.09, 0.0),
            (1.3, 0.165, 0.105, 0.01),
            (1.44, 0.225, 0.128, 0.016),
            (1.53, 0.215, 0.108, 0.004),
            (1.585, 0.11, 0.08, 0.0),
        ], segments=7),
        gem("ShoulderL", (0.07, 0.07, 0.065), (-0.215, 0, 1.5)),
        gem("ShoulderR", (0.07, 0.07, 0.065), (0.215, 0, 1.5)),
    ], "Chest", wobble=0.009)
    join("Pelvis", [
        loft("Hips", [(0.86, 0.11, 0.08, 0.0), (0.93, 0.16, 0.11, 0.0), (1.05, 0.15, 0.1, 0.0), (1.1, 0.13, 0.09, 0.0)], segments=7),
    ], "Pelvis")
    for side, sx in (("L", -1), ("R", 1)):
        x = 0.25 * sx
        join(f"Arm{side}", [
            limb(f"Upper{side}", 0.05, 0.06, 1.2, 1.5, x=x - 0.012 * sx),
            limb(f"Fore{side}", 0.04, 0.052, 0.98, 1.23, x=x - 0.006 * sx),
            block(f"Hand{side}", (0.055, 0.09, 0.11), (x - 0.004 * sx, 0.006, 0.915), bottom=(0.8, 0.85)),
            limb(f"Thumb{side}", 0.017, 0.02, 0.89, 0.96, x=x - 0.03 * sx, y=0.04, segments=4),
        ], f"Shoulder{side}")
        hx = 0.105 * sx
        join(f"Thigh{side}", [limb(f"ThighM{side}", 0.074, 0.1, 0.48, 0.94, x=hx, segments=6)], f"Hip{side}")
        join(f"Shin{side}", [
            limb(f"Calf{side}", 0.05, 0.072, 0.07, 0.5, x=hx, segments=6),
            block(f"Foot{side}", (0.1, 0.26, 0.085), (hx, 0.05, 0.042), top=(0.85, 0.75)),
        ], f"Knee{side}")


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "angular.glb"
    global JITTER
    if "--jitter" in sys.argv:
        JITTER = float(sys.argv[sys.argv.index("--jitter") + 1])
    clear()
    build()
    total = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print("total faces", total)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", out)


if __name__ == "__main__":
    main()
