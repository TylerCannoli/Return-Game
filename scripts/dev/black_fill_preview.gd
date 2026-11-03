extends Node3D
## Dev preview: how characters read with black between the glowing lines.
## Each character three times: A current; B black faces, softer bloom; C black faces,
## crisp lines under the bloom threshold (no halo washing over the body).

const ROWS: Array = [
	# [body colour, gear pieces, gear colour, clip]
	[Color(1.0, 0.35, 0.1), ["Cap"], Color(1.0, 0.55, 0.3), "idle_guard"],
	[Color(1.0, 0.35, 0.1), ["Helmet", "ChestPlate"], Color(1.0, 0.55, 0.3), "aim_pistol"],
	[Color(0.45, 0.85, 1.0), ["Duster", "TallCollar", "Fedora"], Color(0.55, 0.48, 0.78), "idle_guard"],
]


func _ready() -> void:
	for i: int in ROWS.size():
		for v: int in 3:
			var holder: Node3D = Node3D.new()
			holder.position = Vector3((i * 3 + v - 4.0) * 1.1 + i * 0.6, 0.0, 0.0)
			holder.rotation.y = deg_to_rad((v - 1) * 12.0)  # facing -Z, toward the camera
			add_child(holder)
			var r: Array = ROWS[i]
			var piv: Dictionary = NeonMannequin.build(holder, r[0])
			for piece: String in r[1]:
				if Outfit.is_armor(piece):
					Outfit.attach_armor(piv, piece, r[2])
				else:
					Outfit.attach(piv, piece, r[2], 0.8)
			var rig: NeonRig = NeonMannequin.rig_of(piv)
			if rig != null:
				rig.set_base(StringName(r[3]), 0.0)
			var label: Label3D = Label3D.new()
			label.text = ["CURRENT", "BLACK", "BLACK + CRISP"][v]
			label.font_size = 40
			label.pixel_size = 0.004
			label.position = Vector3(0.0, 2.15, 0.0)
			label.rotation.y = PI - holder.rotation.y  # readable from the camera side (-Z)
			label.modulate = Color(1, 1, 1, 0.9)
			holder.add_child(label)
			if v > 0:
				_blacken(holder, 1.2 if v == 1 else 0.95, 1.4 if v == 1 else 0.95)


## Faces render pure black (no tint, no rim); lines and the outline shell at the given
## energies (the bloom threshold is 1.0, so ~1 or less keeps them crisp).
static func _blacken(root: Node, line_energy: float, shell_energy: float) -> void:
	for n: Node in root.find_children("*", "GeometryInstance3D", true, false):
		var g: GeometryInstance3D = n
		var m: Material = g.material_override
		if m == null and g is MeshInstance3D and (g as MeshInstance3D).mesh != null \
				and (g as MeshInstance3D).mesh.get_surface_count() > 0:
			m = (g as MeshInstance3D).get_active_material(0)
		if not (m is ShaderMaterial):
			continue
		var sm: ShaderMaterial = (m as ShaderMaterial).duplicate() as ShaderMaterial
		for p: String in ["fill_energy", "rim_energy", "armour_rim"]:
			sm.set_shader_parameter(p, 0.0)
		sm.set_shader_parameter("armour_base", Color.BLACK)
		sm.set_shader_parameter("line_energy", line_energy)
		sm.set_shader_parameter("shell_energy", shell_energy)
		g.material_override = sm
		g.set_instance_shader_parameter("fill", 1.0)
