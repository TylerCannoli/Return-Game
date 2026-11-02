"""Generates scenes/world/test_room.tscn from the layout table below.

Run from the project root:  python3 tools/gen_test_room.py
Edit the table, re-run, done. (You can also edit the scene in the Godot editor,
but re-running this overwrites those edits.)
"""
from pathlib import Path

MAGENTA = (1.0, 0.15, 0.85)
PINK = (1.0, 0.3, 0.7)
PURPLE = (0.8, 0.2, 1.0)
VIOLET = (0.55, 0.25, 1.0)
CYAN = (0.1, 0.8, 1.0)
SKY = (0.2, 0.55, 1.0)
BLUE = (0.3, 0.35, 1.0)

# name, position (base centre), size, colour, extra props
BOXES = [
    # --- Left side: magenta -> violet with distance
    ("L_Building1", (-7.0, 0, 7.5), (4, 12, 9), MAGENTA, {"panel_lines": 1.0}),
    ("L_Building2", (-7.5, 0, -2.5), (5, 16, 11), PURPLE, {"panel_lines": 1.0}),
    ("L_Building3", (-7.0, 0, -13.0), (4, 10, 10), VIOLET, {"panel_lines": 1.0}),
    ("L_Pipe", (-4.85, 0, 5.0), (0.2, 8, 0.2), MAGENTA, {}),
    ("L_Balcony", (-4.25, 3.8, -1.0), (1.5, 0.2, 6), PURPLE, {}),
    ("L_BalconyRail", (-3.55, 4.0, -1.0), (0.08, 1.0, 6), PURPLE, {"collide": False}),
    ("L_Dumpster", (-3.6, 0, 9.0), (2.0, 1.3, 1.4), MAGENTA, {}),
    ("L_DumpsterLid", (-3.6, 1.3, 9.0), (2.1, 0.08, 1.5), MAGENTA, {}),
    ("L_Crate", (-4.2, 0, -9.0), (1.2, 1.2, 1.2), VIOLET, {}),
    # --- Right side: cyan -> blue with distance
    ("R_Building1", (7.0, 0, 7.5), (4, 14, 9), CYAN, {"panel_lines": 1.0}),
    ("R_Building2", (7.5, 0, -2.5), (5, 18, 11), SKY, {"panel_lines": 1.0}),
    ("R_Building3", (7.0, 0, -13.0), (4, 12, 10), BLUE, {"panel_lines": 1.0}),
    # Jump test: crate steps 0.5 / 1.0 / 1.5 m
    ("R_Step1", (3.8, 0, 6.0), (1.6, 0.5, 1.6), CYAN, {}),
    ("R_Step2", (3.8, 0, 4.4), (1.6, 1.0, 1.6), CYAN, {}),
    ("R_Step3", (3.8, 0, 2.8), (1.6, 1.5, 1.6), CYAN, {}),
    # Ledge reachable from step 3
    ("R_Ledge", (4.4, 1.5, -0.5), (1.2, 0.2, 5), SKY, {}),
    # Vertical neon sign: blue frame, pink glowing panel
    ("R_SignFrame", (4.8, 3.0, -5.0), (0.2, 4.0, 1.0), SKY, {"collide": False}),
    ("R_SignPanel", (4.68, 3.3, -5.0), (0.04, 3.4, 0.7), PINK, {"solid_glow": True, "collide": False}),
    # --- Crouch test: low overhang, 1.3 m clearance
    ("C_OverhangPillarL", (-2.8, 0, -6.5), (0.4, 1.3, 3.0), VIOLET, {}),
    ("C_OverhangPillarR", (2.8, 0, -6.5), (0.4, 1.3, 3.0), SKY, {}),
    ("C_Overhang", (0.0, 1.3, -6.5), (6.0, 0.4, 3.0), VIOLET, {}),
    # --- End walls
    ("BackWall", (0.0, 0, -18.5), (10, 9, 1), VIOLET, {"panel_lines": 1.0}),
    ("BackGate", (0.0, 0, -17.9), (4, 5, 0.2), PURPLE, {"collide": False}),
    ("FrontWall", (0.0, 0, 12.5), (10, 7, 1), PURPLE, {"panel_lines": 1.0}),
    # --- Pendant lanterns (solid glow) + wires
    ("Lantern1", (-3.2, 3.0, 6.5), (0.3, 0.5, 0.3), MAGENTA, {"solid_glow": True, "collide": False}),
    ("Lantern1Wire", (-3.2, 3.5, 6.5), (0.02, 3.0, 0.02), MAGENTA, {"collide": False, "line_thickness": 0.01}),
    ("Lantern2", (3.0, 3.6, -2.0), (0.3, 0.5, 0.3), CYAN, {"solid_glow": True, "collide": False}),
    ("Lantern2Wire", (3.0, 4.1, -2.0), (0.02, 3.0, 0.02), CYAN, {"collide": False, "line_thickness": 0.01}),
    ("Lantern3", (0.0, 4.2, -13.0), (0.35, 0.6, 0.35), PURPLE, {"solid_glow": True, "collide": False}),
    ("Lantern3Wire", (0.0, 4.8, -13.0), (0.02, 3.0, 0.02), PURPLE, {"collide": False, "line_thickness": 0.01}),
]


# Floating spinning cubes (Surge showcase): name, centre position, cube size, colour
SPINNERS = [
    ("Spinner1", (-1.5, 2.6, 3.0), 0.6, MAGENTA),
    ("Spinner2", (1.8, 3.0, -2.5), 0.5, CYAN),
    ("Spinner3", (-0.5, 3.4, -10.0), 0.7, PURPLE),
]

# Bolt emitter just past the crouch overhang, firing toward the player start (+Z).
EMITTER_POS = (0.0, 0.0, -4.5)


def fmt(v):
    return ", ".join(f"{x:g}" for x in v)


def main() -> None:
    out = [
        "[gd_scene format=3]",
        "",
        '[ext_resource type="PackedScene" path="res://scenes/world/neon_box.tscn" id="1_box"]',
        '[ext_resource type="Shader" path="res://shaders/neon_floor.gdshader" id="2_floor"]',
        '[ext_resource type="PackedScene" path="res://scenes/world/spinner.tscn" id="3_spinner"]',
        '[ext_resource type="PackedScene" path="res://scenes/world/bolt_emitter.tscn" id="4_emitter"]',
        '[ext_resource type="PackedScene" path="res://scenes/world/nav_region.tscn" id="5_nav"]',
        "",
        '[sub_resource type="ShaderMaterial" id="Mat_floor"]',
        'shader = ExtResource("2_floor")',
        f"shader_parameter/line_color_a = Color({fmt(MAGENTA)}, 1)",
        f"shader_parameter/line_color_b = Color({fmt(CYAN)}, 1)",
        "",
        '[sub_resource type="PlaneMesh" id="Mesh_floor"]',
        'material = SubResource("Mat_floor")',
        "size = Vector2(40, 60)",
        "",
        '[sub_resource type="BoxShape3D" id="Shape_floor"]',
        "size = Vector3(40, 1, 60)",
        "",
        '[node name="TestRoom" type="Node3D" groups=["navigation_source"]]',
        "",
        '[node name="Floor" type="StaticBody3D" parent="."]',
        "",
        '[node name="Mesh" type="MeshInstance3D" parent="Floor"]',
        'mesh = SubResource("Mesh_floor")',
        "",
        '[node name="Shape" type="CollisionShape3D" parent="Floor"]',
        "transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, -0.5, 0)",
        'shape = SubResource("Shape_floor")',
        "",
        '[node name="Blocks" type="Node3D" parent="."]',
        "",
    ]
    for name, pos, size, col, extra in BOXES:
        out.append(f'[node name="{name}" parent="Blocks" instance=ExtResource("1_box")]')
        out.append(f"transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {fmt(pos)})")
        out.append(f"size = Vector3({fmt(size)})")
        out.append(f"line_color = Color({fmt(col)}, 1)")
        for k, v in extra.items():
            out.append(f"{k} = {str(v).lower() if isinstance(v, bool) else v}")
        out.append("")
    out.append('[node name="Showcase" type="Node3D" parent="."]')
    out.append("")
    for name, pos, size, col in SPINNERS:
        out.append(f'[node name="{name}" parent="Showcase" instance=ExtResource("3_spinner")]')
        out.append(f"transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {fmt(pos)})")
        out.append("")
        out.append(f'[node name="Cube" parent="Showcase/{name}" instance=ExtResource("1_box")]')
        out.append(f"transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, {-size / 2:g}, 0)")
        out.append(f"size = Vector3({size:g}, {size:g}, {size:g})")
        out.append(f"line_color = Color({fmt(col)}, 1)")
        out.append("collide = false")
        out.append("")
    out.append('[node name="BoltEmitter" parent="Showcase" instance=ExtResource("4_emitter")]')
    out.append(f"transform = Transform3D(-1, 0, 0, 0, 1, 0, 0, 0, -1, {fmt(EMITTER_POS)})")
    out.append("")
    out.append('[node name="NavRegion" parent="." instance=ExtResource("5_nav")]')
    out.append("")
    Path("scenes/world/test_room.tscn").write_text("\n".join(out))
    print(f"wrote {len(BOXES)} blocks")


if __name__ == "__main__":
    main()
