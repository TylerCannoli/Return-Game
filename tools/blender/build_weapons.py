"""Builds the rifle, the pump shotgun and the forearm blade viewmodels (spec 19).

Run (headless):
  blender -b --factory-startup --python tools/blender/build_weapons.py -- assets/models/weapons

Writes rifle.glb, shotgun.glb and blade.glb into the given folder. Same conventions as
build_pistol.py (docs/specs/17-viewmodel.md): barrel +Y, up +Z, metres, every object
unparented so node transforms are model space, origins are animation pivots. All three
guns share the pistol's grip frame (build_pistol.GM), so the right hand, index finger,
trigger and right arm are the pistol's, unchanged. The left support hand is new: an
underhand grip wrapped around the handguard (rifle) or the pump (shotgun).

Rifle objects:   Gun, Bolt, Trigger, Magazine, GlowSight, HandR, IndexR, ArmR, SleeveR, GlowR,
                 HandL, ArmL, SleeveL, GlowL; empties Muzzle, Eject, PivotL, MagHold
Shotgun objects: Gun, Pump, Trigger, Shell (left rig), HandR.., HandL..; empties Muzzle, Eject,
                 PivotL, ShellHold
Blade objects:   ArmM, SleeveM, HandM, BladeM, GlowM (origin = wrist; blade pivot at its base)
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_pistol as bp  # noqa: E402

bp.SHAPES["blade"] = [(-0.55, 0), (0, -1), (1, 0), (0, 1)]


def purge():
    bp.clear_scene()
    for coll in (bpy.data.meshes, bpy.data.objects):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)


def xbox(name, size, loc, m, rot=(0, 0, 0)):
    """Box in an arbitrary frame m (loc in frame space)."""
    o = bp.box(name, size, (0, 0, 0), rot)
    o.matrix_world = m @ Matrix.Translation(loc) @ o.matrix_world
    return o


def export(path):
    for o in bpy.data.objects:
        if o.type == "MESH":
            print(f"  {o.name}: {len(o.data.vertices)} verts")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", path)


# ---------------------------------------------------------------- shared right side

def right_side(glow):
    """Pistol right hand + index finger + right arm, unchanged (same grip frame)."""
    bp.build_hand_r(glow)
    bp.build_index_r()
    wrist_r = bp.GM @ Vector((0.014, -0.07, 0.0))
    _, _, glow_r = bp.build_arm(1, wrist_r, (0.10, -0.37, -0.2), (0.2, 0.0, 1.0))
    glow += glow_r


def grip_and_guard(parts):
    """The pistol's grip (with its grooves) and trigger guard, so the hand fits exactly."""
    grip = bp.gbox("Grip", (0.029, 0.047, 0.108), (0, 0, 0))
    bp.bevel(grip, 0.004)
    for i in range(6):
        for side in (-1, 1):
            bp.cut(grip, bp.gbox("GripGroove", (0.004, 0.06, 0.003), (side * 0.0148, 0.0, -0.04 + i * 0.013)))
    parts.append(grip)
    parts.append(bp.box("GuardBottom", (0.011, 0.05, 0.006), (0, 0.075, -0.06)))
    parts.append(bp.box("GuardFront", (0.011, 0.006, 0.03), (0, 0.098, -0.047), rot=(-12, 0, 0)))
    parts.append(bp.box("Beavertail", (0.024, 0.02, 0.008), (0, -0.006, -0.03), rot=(25, 0, 0)))


# ---------------------------------------------------------------- left support hand

def support_hand(axis_y, axis_z, radius, glow):
    """Left hand wrapped under a tube along +Y at (0, axis_y, axis_z). Built in a frame
    whose Z is the tube axis (forward) and +y points down, so finger() radials work.
    Palm and hand back under the tube, four fingers curling up the right side, the
    thumb up the left side. Returns (hand, wrist_world, palm_world, frame)."""
    hf = Matrix.Translation((0, axis_y, axis_z)) @ Euler((math.radians(-90), 0, 0)).to_matrix().to_4x4()
    k = radius / 0.027
    parts = []
    # Hand back / palm block under the tube (fingers run toward +x).
    path = [Vector((-0.032 * k, 0.047 * k, -0.004)), Vector((-0.004 * k, 0.047 * k, 0.0)),
            Vector((0.021 * k, 0.041 * k, 0.0))]
    secs = [(0.028, 0.0095), (0.035, 0.0095), (0.036, 0.0085)]
    parts.append(bp.loft("LBack", path, secs, up=(0, 1, 0), shape="hex", m=hf))
    lift = Vector((0, 0.0125, 0))
    parts.append(bp.loft("LPlate0", [path[0] * 0.9 + path[1] * 0.1 + lift, path[1] + lift],
                         [(0.026, 0.003), (0.031, 0.003)], up=(0, 1, 0), shape="hex", m=hf))
    parts.append(bp.loft("LPlate1", [path[1] * 0.92 + path[2] * 0.08 + lift, path[2] + lift * 0.9],
                         [(0.031, 0.003), (0.03, 0.003)], up=(0, 1, 0), shape="hex", m=hf))
    seam = path[1] + lift * 1.05
    glow.append(bp.loft("LSeam", [seam - Vector((0, 0, 0.028)), seam + Vector((0, 0, 0.028))],
                        [(0.0016, 0.0011), (0.0016, 0.0011)], up=(0, 1, 0), m=hf))
    node = bp.cyl("LNode", 0.0068, 0.0032, (0, 0, 0), rot=(90, 0, 0), verts=6)
    node.matrix_world = hf @ Matrix.Translation(path[0] * 0.5 + path[1] * 0.5 + lift * 1.3) @ \
        Euler((math.radians(90), 0, 0)).to_matrix().to_4x4()
    parts.append(node)
    core = bp.cyl("LNodeCore", 0.0036, 0.0036, (0, 0, 0), rot=(90, 0, 0), verts=6)
    core.matrix_world = hf @ Matrix.Translation(path[0] * 0.5 + path[1] * 0.5 + lift * 1.55) @ \
        Euler((math.radians(90), 0, 0)).to_matrix().to_4x4()
    glow.append(core)
    # Fingers: knuckle under the right edge, wrapping up the right side, tips over the top.
    for i, z in enumerate((0.025, 0.0085, -0.0085, -0.025)):
        w = 0.0166 - 0.0007 * i
        joints = [(0.027 * k, 0.035 * k, z), (0.037 * k, 0.009 * k, z), (0.033 * k, -0.016 * k, z),
                  (0.019 * k, -0.031 * k, z)]
        if i == 3:
            joints = joints[:3] + [(0.027 * k, -0.026 * k, z)]
        parts += bp.finger(f"LF{i}", joints, w, m=hf, glow=glow if i == 0 else None)
        glow.append(xbox(f"LKdot{i}", (0.0022, 0.0022, 0.007), (0.035 * k, 0.04 * k, z), hf))
    # Thumb: from the palm up the left side, forward.
    parts += bp.finger("LThumb", [(-0.026 * k, 0.036 * k, -0.026), (-0.037 * k, 0.012 * k, -0.012),
                                  (-0.036 * k, -0.01 * k, 0.006), (-0.028 * k, -0.025 * k, 0.022)],
                       0.0185, m=hf, glow=glow)
    hand = bp.join("HandL", parts)
    wrist = hf @ Vector((-0.036 * k, 0.05 * k, -0.016))
    palm = hf @ Vector((-0.004 * k, 0.047 * k, 0.0))
    return hand, wrist, palm, hf


def left_side(axis_y, axis_z, radius, elbow, extra_left=None):
    """Left hand + arm + sleeve + glow, all pivoting at the wrist (PivotL)."""
    glow = []
    hand, wrist, palm, hf = support_hand(axis_y, axis_z, radius, glow)
    arm, sleeve, arm_glow = bp.build_arm(-1, wrist, elbow, (-1.0, 0.0, 0.3))
    glow += arm_glow
    gl = bp.join("GlowL", glow)
    objs = [hand, arm, sleeve, gl] + (extra_left or [])
    for o in objs:
        bp.set_pivot(o, Matrix.Translation(wrist))
    bp.empty("PivotL", wrist)
    return wrist, palm, hf


# ---------------------------------------------------------------- rifle

def rifle_gun():
    parts = []
    grip_and_guard(parts)
    low = bp.box("Lower", (0.03, 0.18, 0.032), (0, 0.05, -0.021))
    bp.bevel(low, 0.002)
    parts.append(low)
    well = bp.box("Well", (0.034, 0.052, 0.034), (0, 0.135, -0.048))
    bp.bevel(well, 0.002)
    bp.cut(well, bp.box("WellHole", (0.025, 0.04, 0.05), (0, 0.135, -0.06)))
    parts.append(well)
    up = bp.box("Upper", (0.032, 0.25, 0.036), (0, 0.045, 0.012))
    bp.bevel(up, 0.0025)
    bp.cut(up, bp.box("Port", (0.01, 0.046, 0.016), (0.016, 0.085, 0.012)))
    for i in range(3):
        bp.cut(up, bp.box("Flute", (0.04, 0.03, 0.002), (0, -0.04 + i * 0.04, -0.004)))
    parts.append(up)
    rail = bp.box("Rail", (0.022, 0.46, 0.007), (0, 0.16, 0.0335))
    for i in range(20):
        bp.cut(rail, bp.box("RailSlot", (0.03, 0.006, 0.004), (0, -0.05 + i * 0.022, 0.037)))
    parts.append(rail)
    parts.append(bp.box("Charger", (0.044, 0.012, 0.008), (0, -0.076, 0.022)))
    fa = bp.cyl("Assist", 0.006, 0.02, (0.02, -0.02, 0.02), rot=(90, 0, 0), verts=6)
    parts.append(fa)
    # Handguard: octagonal, vented.
    hg = bp.loft("Handguard", [(0, 0.17, 0.010), (0, 0.405, 0.010)], [(0.025, 0.025), (0.025, 0.025)],
                 shape="oct")
    for i in range(5):
        for side in (-1, 1):
            bp.cut(hg, bp.box("Vent", (0.012, 0.026, 0.008), (side * 0.025, 0.205 + i * 0.04, 0.012)))
    parts.append(hg)
    barrel = bp.cyl("Barrel", 0.0085, 0.09, (0, 0.45, 0.012), verts=10)
    parts.append(barrel)
    brake = bp.cyl("Brake", 0.0135, 0.05, (0, 0.515, 0.012), verts=6)
    for yy in (0.505, 0.522):
        bp.cut(brake, bp.box("BrakePort", (0.05, 0.007, 0.01), (0, yy, 0.016)))
    bp.cut(brake, bp.cyl("Bore", 0.005, 0.09, (0, 0.515, 0.012), verts=8))
    parts.append(brake)
    # Compact red-dot on the rail.
    housing = bp.box("Optic", (0.032, 0.05, 0.032), (0, 0.04, 0.056))
    bp.bevel(housing, 0.003)
    bp.cut(housing, bp.box("Window", (0.022, 0.08, 0.02), (0, 0.04, 0.058)))
    parts.append(housing)
    parts.append(bp.box("OpticMount", (0.024, 0.036, 0.008), (0, 0.04, 0.039)))
    # Stock: buffer tube + body + pad.
    parts.append(bp.cyl("Buffer", 0.014, 0.15, (0, -0.145, 0.008), verts=8))
    stock = bp.loft("Stock", [(0, -0.16, 0.004), (0, -0.28, -0.012)], [(0.019, 0.03), (0.021, 0.047)],
                    shape="pent")
    parts.append(stock)
    parts.append(bp.box("Pad", (0.044, 0.016, 0.1), (0, -0.287, -0.016)))
    return bp.join("Gun", parts)


def rifle_bolt():
    b = bp.box("Bolt", (0.007, 0.042, 0.012), (0.0125, 0.085, 0.012))
    bp.cut(b, bp.box("BoltCut", (0.01, 0.004, 0.014), (0.016, 0.075, 0.012)))
    return bp.join("Bolt", [b])


MAG_TOP = Vector((0, 0.135, -0.04))
MAG_TILT = math.radians(7.0)


def rifle_mag():
    d0 = Vector((0, math.sin(MAG_TILT), -math.cos(MAG_TILT)))
    pts = [MAG_TOP + Vector((0, 0, 0.012)), MAG_TOP + d0 * 0.07, MAG_TOP + d0 * 0.12 + Vector((0, 0.012, 0)),
           MAG_TOP + d0 * 0.165 + Vector((0, 0.035, 0))]
    body = bp.loft("MagBody", pts, [(0.0115, 0.031)] * 4, up=(0, 1, 0), shape="box")
    rib = bp.loft("MagRib", [p + Vector((0.0118, 0, 0)) for p in pts[1:]], [(0.0015, 0.012)] * 3,
                  up=(0, 1, 0), shape="box")
    base_c = pts[-1] + Vector((0, 0.004, -0.008))
    base = bp.box("MagBase", (0.03, 0.074, 0.012), base_c, rot=(-25, 0, 0))
    bp.bevel(base, 0.002)
    mag = bp.join("Magazine", [body, rib, base])
    bp.set_pivot(mag, Matrix.Translation(MAG_TOP) @ Euler((MAG_TILT, 0, 0)).to_matrix().to_4x4())
    return mag, base_c


def build_rifle(out):
    purge()
    rifle_gun()
    rifle_bolt()
    bp.build_trigger()
    _, mag_base = rifle_mag()
    sight = bp.box("Reticle", (0.0035, 0.002, 0.0035), (0, 0.06, 0.058), rot=(0, 45, 0))
    bp.join("GlowSight", [sight])
    glow_r = []
    right_side(glow_r)
    bp.join("GlowR", glow_r)
    wrist, palm, _ = left_side(0.30, 0.010, 0.027, (-0.28, -0.1, -0.2))
    bp.empty("Muzzle", (0, 0.54, 0.012))
    bp.empty("Eject", (0.02, 0.085, 0.014))
    # Left wrist position when the palm cups the base of the seated magazine.
    bp.empty("MagHold", wrist + (mag_base + Vector((0, 0, -0.02)) - palm))
    export(os.path.join(out, "rifle.glb"))


# ---------------------------------------------------------------- shotgun

PUMP_Y0, PUMP_Y1, PUMP_Z = 0.27, 0.41, -0.014
PORT = Vector((0, 0.13, -0.036))


def shotgun_gun():
    parts = []
    grip_and_guard(parts)
    rec = bp.box("Receiver", (0.046, 0.21, 0.066), (0, 0.055, 0.001))
    bp.bevel(rec, 0.003)
    bp.cut(rec, bp.box("EjectPort", (0.012, 0.055, 0.022), (0.023, 0.09, 0.012)))
    bp.cut(rec, bp.box("LoadPort", (0.022, 0.06, 0.02), (0, 0.13, -0.03)))
    for i in range(4):
        bp.cut(rec, bp.box("Mill", (0.05, 0.022, 0.003), (0, -0.02 + i * 0.03, -0.012)))
    parts.append(rec)
    parts.append(bp.box("Bridge", (0.026, 0.12, 0.012), (0, 0.04, -0.034)))
    rail = bp.box("Rail", (0.02, 0.16, 0.006), (0, 0.06, 0.035))
    for i in range(7):
        bp.cut(rail, bp.box("RailSlot", (0.03, 0.006, 0.004), (0, 0.0 + i * 0.021, 0.038)))
    parts.append(rail)
    ghost = bp.box("RearSight", (0.03, 0.01, 0.022), (0, -0.01, 0.048))
    bp.cut(ghost, bp.cyl("Aperture", 0.006, 0.04, (0, -0.01, 0.052), verts=8))
    parts.append(ghost)
    parts.append(bp.box("RearBase", (0.022, 0.03, 0.008), (0, -0.005, 0.039)))
    barrel = bp.cyl("Barrel", 0.0155, 0.42, (0, 0.37, 0.018), verts=10)
    bp.cut(barrel, bp.cyl("Bore", 0.0115, 0.04, (0, 0.58, 0.018), verts=10))
    parts.append(barrel)
    shield = bp.box("Shield", (0.036, 0.3, 0.014), (0, 0.35, 0.034))
    bp.bevel(shield, 0.002)
    for i in range(6):
        bp.cut(shield, bp.box("ShieldVent", (0.05, 0.024, 0.008), (0, 0.235 + i * 0.045, 0.03)))
    parts.append(shield)
    parts.append(bp.box("Bead", (0.007, 0.009, 0.009), (0, 0.565, 0.04)))
    parts.append(bp.cyl("Tube", 0.0135, 0.38, (0, 0.35, -0.018), verts=10))
    parts.append(bp.cyl("TubeCap", 0.017, 0.024, (0, 0.545, -0.018), verts=6))
    clamp = bp.box("Clamp", (0.038, 0.024, 0.07), (0, 0.5, 0.0))
    bp.bevel(clamp, 0.003)
    parts.append(clamp)
    stock = bp.loft("Stock", [(0, -0.04, -0.002), (0, -0.14, -0.02), (0, -0.28, -0.032)],
                    [(0.018, 0.028), (0.019, 0.03), (0.022, 0.052)], shape="oct")
    parts.append(stock)
    parts.append(bp.box("Pad", (0.048, 0.02, 0.112), (0, -0.29, -0.032)))
    # Side saddle: four spare shells on the right, by the ejection port.
    parts.append(bp.box("Saddle", (0.006, 0.06, 0.05), (0.026, 0.035, -0.002)))
    for i in range(4):
        parts.append(bp.cyl(f"Spare{i}", 0.0062, 0.05, (0.032, 0.035, -0.019 + i * 0.0115),
                            rot=(0, 90, 0), verts=8))
    return bp.join("Gun", parts)


def shotgun_pump():
    pump = bp.loft("PumpBody", [(0, PUMP_Y0, PUMP_Z), (0, PUMP_Y1, PUMP_Z)], [(0.031, 0.028), (0.031, 0.028)],
                   shape="oct")
    for i in range(6):
        for side in (-1, 1):
            bp.cut(pump, bp.box("Groove", (0.008, 0.007, 0.058), (side * 0.031, PUMP_Y0 + 0.02 + i * 0.02, PUMP_Z)))
    bars = [bp.box(f"Bar{s}", (0.004, 0.12, 0.006), (s * 0.016, 0.21, -0.018)) for s in (-1, 1)]
    p = bp.join("Pump", [pump] + bars)
    bp.set_pivot(p, Matrix.Translation((0, (PUMP_Y0 + PUMP_Y1) * 0.5, PUMP_Z)))
    return p


def shotgun_shell(at):
    hull = bp.cyl("ShellHull", 0.0104, 0.062, at, verts=8)
    rim = bp.cyl("ShellRim", 0.0116, 0.01, at - Vector((0, 0.031, 0)), verts=8)
    s = bp.join("Shell", [hull, rim])
    bp.set_pivot(s, Matrix.Translation(at))
    return s


def build_shotgun(out):
    purge()
    shotgun_gun()
    shotgun_pump()
    bp.build_trigger()
    glow_r = []
    right_side(glow_r)
    bp.join("GlowR", glow_r)
    pump_y = (PUMP_Y0 + PUMP_Y1) * 0.5
    shell_rest = Vector((0.014, pump_y + 0.005, PUMP_Z - 0.07))
    shell = shotgun_shell(shell_rest)
    wrist, _, _ = left_side(pump_y, PUMP_Z, 0.034, (-0.28, -0.08, -0.22), extra_left=[shell])
    bp.empty("Muzzle", (0, 0.585, 0.018))
    bp.empty("Eject", (0.024, 0.09, 0.014))
    # Left wrist position when the held shell sits under the loading port.
    target = PORT + Vector((0, 0.01, -0.02))
    bp.empty("ShellHold", wrist + (target - shell_rest))
    export(os.path.join(out, "shotgun.glb"))


# ---------------------------------------------------------------- blade (melee)

def build_blade(out):
    purge()
    glow = []
    wrist = Vector((0, 0, 0))
    elbow = Vector((-0.02, -0.34, -0.05))
    arm, sleeve, arm_glow = bp.build_arm(-1, wrist, elbow, (-1.0, 0.0, 0.4))
    glow += arm_glow
    # Blade housing on top of the forearm.
    housing = bp.loft("Housing", [(0, -0.16, 0.03), (0, 0.01, 0.034)], [(0.016, 0.009), (0.013, 0.008)],
                      shape="hex")
    glow.append(bp.box("HousingSlit", (0.004, 0.13, 0.002), (0, -0.08, 0.043)))
    arm_o = bp.join("ArmM", [arm, housing])
    sleeve.name = "SleeveM"
    sleeve.data.name = "SleeveM"
    # Fist, palm down: knuckle block, four curled fingers, thumb across the front.
    parts = []
    blk = bp.box("Block", (0.072, 0.07, 0.046), (0, 0.04, -0.004))
    bp.bevel(blk, 0.006)
    parts.append(blk)
    for i in range(4):
        x = -0.027 + i * 0.018
        parts.append(bp.seg(f"Fp{i}", (x, 0.07, 0.012), (x, 0.094, -0.006), 0.0085, 0.008, shape="pent",
                            up=(0, 0.5, 1)))
        parts.append(bp.seg(f"Fd{i}", (x, 0.094, -0.008), (x, 0.08, -0.027), 0.008, 0.0075, shape="pent",
                            up=(0, 1, -0.3)))
        parts.append(bp.box(f"Kg{i}", (0.015, 0.016, 0.006), (x, 0.066, 0.02), rot=(-15, 0, 0)))
        glow.append(bp.box(f"Kd{i}", (0.008, 0.002, 0.002), (x, 0.074, 0.0235), rot=(-15, 0, 0)))
    parts.append(bp.seg("Thumb0", (0.034, 0.02, -0.018), (0.03, 0.06, -0.03), 0.01, 0.009, shape="pent",
                        up=(1, 0, -1)))
    parts.append(bp.seg("Thumb1", (0.03, 0.062, -0.031), (0.005, 0.082, -0.033), 0.009, 0.008, shape="pent",
                        up=(0, 0, -1)))
    bp.join("HandM", parts)
    # The blade: diamond section, edge toward +X, pivot at its base inside the housing.
    base = Vector((0, -0.06, 0.04))
    pts = [base, base + Vector((0, 0.13, 0.002)), base + Vector((0, 0.42, 0.004)), base + Vector((0.004, 0.62, 0.004))]
    blade = bp.loft("BladeM", pts, [(0.009, 0.0025), (0.02, 0.0035), (0.017, 0.003), (0.0012, 0.0006)],
                    up=(0, 0, 1), shape="blade")
    bp.set_pivot(blade, Matrix.Translation(base))
    bp.join("GlowM", glow)
    _ = arm_o
    export(os.path.join(out, "blade.glb"))


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
    os.makedirs(out, exist_ok=True)
    build_rifle(out)
    build_shotgun(out)
    build_blade(out)


main()
