"""Builds the rigged "angular clean" character: armature + rigid parts, exported as a GLB.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_rig.py -- assets/models/characters/rig_clean.glb

The locked angular clean body (DECISIONS #22, build_angular_character.py --jitter 0),
cut into 17 rigid parts so it bends at the spine, neck, shoulders, elbows, wrists,
hips, knees and ankles. A humanoid armature with Mixamo bone names
(mixamorig:Hips ... mixamorig:LeftToeBase) drives it; every part is weighted 100 %
to one bone (vertex group + Armature modifier), so facets and glowing edges never
stretch and the shatter death still works. Joints have overlapping caps (beads at the
elbows and knees, sleeves at the waist, wrists and ankles) so bends never open a gap.

The old NeonMannequin pivots keep their exact positions as bones (Hips = Pelvis,
Spine2 = Chest, Head, LeftArm = ShoulderL, LeftUpLeg = HipL, LeftLeg = KneeL ...), so
gear made for them (build_gear.py) still fits. Godot reads the bone heads and the
parts (Part_<Bone>) and builds its own Skeleton3D with identity rest rotations
(scripts/enemies/neon_mannequin.gd, docs/specs/20-visual-sprint.md task 2).
Blender: Z up, facing +Y (= Godot -Z); the character's left is -X.
"""
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_angular_character as bac  # noqa: E402  (reuses its facet builders)

bac.JITTER = 0.0  # clean, even facets

P = "mixamorig:"
# Bone: (parent, head (Blender x, y, z), tail). Heads are the joints.
BONES = {
    "Hips": (None, (0, 0, 0.98), (0, 0, 1.06)),
    "Spine": ("Hips", (0, 0, 1.06), (0, 0, 1.2)),
    "Spine1": ("Spine", (0, 0, 1.2), (0, 0, 1.32)),
    "Spine2": ("Spine1", (0, 0, 1.32), (0, 0, 1.55)),
    "Neck": ("Spine2", (0, 0, 1.55), (0, 0, 1.74)),
    "Head": ("Neck", (0, 0, 1.74), (0, 0, 1.92)),
}
for _side, _s in (("Left", -1), ("Right", 1)):
    BONES.update({
        f"{_side}Shoulder": ("Spine2", (0.06 * _s, 0, 1.48), (0.26 * _s, 0, 1.5)),
        f"{_side}Arm": (f"{_side}Shoulder", (0.26 * _s, 0, 1.5), (0.248 * _s, 0, 1.225)),
        f"{_side}ForeArm": (f"{_side}Arm", (0.248 * _s, 0, 1.225), (0.246 * _s, 0, 0.975)),
        f"{_side}Hand": (f"{_side}ForeArm", (0.246 * _s, 0, 0.975), (0.246 * _s, 0.01, 0.86)),
        f"{_side}UpLeg": ("Hips", (0.11 * _s, 0, 0.94), (0.11 * _s, 0, 0.49)),
        f"{_side}Leg": (f"{_side}UpLeg", (0.11 * _s, 0, 0.49), (0.105 * _s, 0, 0.09)),
        f"{_side}Foot": (f"{_side}Leg", (0.105 * _s, 0, 0.09), (0.105 * _s, 0.13, 0.03)),
        f"{_side}ToeBase": (f"{_side}Foot", (0.105 * _s, 0.13, 0.03), (0.105 * _s, 0.2, 0.03)),
    })


def bead(name, radius, loc, height=None):
    """Joint cap: a low faceted bead (6 sides, 3 rings) centred on the joint."""
    h = height if height is not None else radius
    x, y, z = loc
    return bac.loft(name, [
        (z - h, radius * 0.45, radius * 0.45, y),
        (z - h * 0.45, radius, radius, y),
        (z + h * 0.45, radius, radius, y),
        (z + h, radius * 0.45, radius * 0.45, y),
    ], segments=6, x=x)


def part(bone, objs):
    """Joins objs into Part_<bone>, origin at the world origin, 100 % weighted to the bone."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = "Part_" + bone
    o.data.name = o.name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for p in o.data.polygons:
        p.use_smooth = False
    g = o.vertex_groups.new(name=P + bone)
    g.add([v.index for v in o.data.vertices], 1.0, "REPLACE")
    return o


def build_parts():
    parts = []
    parts.append(part("Head", [
        bac.gem("Skull", (0.1, 0.115, 0.12), (0, -0.004, 1.79)),
        bac.block("Jaw", (0.14, 0.15, 0.1), (0, 0.025, 1.705), top=(1.0, 1.0), bottom=(0.6, 0.7)),
    ]))
    parts.append(part("Neck", [bac.limb("NeckM", 0.05, 0.047, 1.53, 1.7, segments=5)]))
    # The torso V, cut at the waist: the chest's lower ring hides inside the abdomen,
    # the abdomen's top inside the chest, so a bend shows a band, never a gap.
    parts.append(part("Spine2", [
        bac.loft("Chest", [
            (1.15, 0.1, 0.068, 0.0),
            (1.22, 0.142, 0.096, 0.004),
            (1.3, 0.165, 0.105, 0.01),
            (1.44, 0.225, 0.128, 0.016),
            (1.53, 0.215, 0.108, 0.004),
            (1.585, 0.11, 0.08, 0.0),
        ], segments=7),
    ]))
    parts.append(part("Spine", [
        bac.loft("Abdomen", [
            (0.98, 0.11, 0.075, 0.0),
            (1.04, 0.14, 0.095, 0.0),
            (1.15, 0.12, 0.09, 0.0),
            (1.22, 0.134, 0.091, 0.003),
            (1.29, 0.1, 0.07, 0.006),
        ], segments=7),
    ]))
    parts.append(part("Hips", [
        bac.loft("Pelvis", [(0.86, 0.11, 0.08, 0.0), (0.93, 0.16, 0.11, 0.0), (1.05, 0.15, 0.1, 0.0),
                            (1.1, 0.13, 0.09, 0.0)], segments=7),
    ]))
    for side, sx in (("Left", -1), ("Right", 1)):
        x = 0.25 * sx
        parts.append(part(f"{side}Shoulder", [bac.gem(f"Deltoid{side}", (0.07, 0.07, 0.065), (0.215 * sx, 0, 1.5))]))
        parts.append(part(f"{side}Arm", [bac.limb(f"Upper{side}", 0.05, 0.06, 1.2, 1.5, x=x - 0.012 * sx)]))
        parts.append(part(f"{side}ForeArm", [
            bac.limb(f"Fore{side}", 0.04, 0.052, 0.955, 1.23, x=x - 0.006 * sx),
            bead(f"Elbow{side}", 0.054, (x - 0.008 * sx, 0, 1.222), height=0.05),
        ]))
        parts.append(part(f"{side}Hand", [
            bac.block(f"Palm{side}", (0.055, 0.09, 0.115), (x - 0.004 * sx, 0.006, 0.918), bottom=(0.8, 0.85)),
            bac.limb(f"Thumb{side}", 0.017, 0.02, 0.89, 0.96, x=x - 0.03 * sx, y=0.04, segments=4),
        ]))
        hx = 0.105 * sx
        parts.append(part(f"{side}UpLeg", [bac.limb(f"ThighM{side}", 0.074, 0.1, 0.47, 0.95, x=hx, segments=6)]))
        parts.append(part(f"{side}Leg", [
            bac.limb(f"Calf{side}", 0.05, 0.072, 0.06, 0.5, x=hx, segments=6),
            bead(f"Knee{side}", 0.079, (hx, 0.006, 0.49), height=0.06),
        ]))
        parts.append(part(f"{side}Foot", [
            bac.block(f"Sole{side}", (0.1, 0.26, 0.085), (hx, 0.05, 0.042), top=(0.85, 0.75)),
        ]))
    return parts


def build_armature():
    arm = bpy.data.armatures.new("Armature")
    rig = bpy.data.objects.new("Armature", arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (parent, head, tail) in BONES.items():
        b = arm.edit_bones.new(P + name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.roll = 0.0
    for name, (parent, head, tail) in BONES.items():
        if parent:
            b = arm.edit_bones[P + name]
            b.parent = arm.edit_bones[P + parent]
            b.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "rig_clean.glb"
    bac.clear()
    rig = build_armature()
    parts = build_parts()
    for o in parts:
        o.parent = rig
        mod = o.modifiers.new("Armature", "ARMATURE")
        mod.object = rig
    total = sum(len(o.data.polygons) for o in parts)
    print("parts", len(parts), "bones", len(BONES), "total faces", total)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_yup=True, export_skins=True,
                              export_materials="NONE", export_animations=False)
    print("exported", out)


if __name__ == "__main__":
    main()
