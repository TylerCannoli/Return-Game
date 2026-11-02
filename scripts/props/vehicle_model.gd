class_name VehicleModel
extends RefCounted
## Turns a vehicle GLB from tools/blender/build_vehicles.py into the neon look
## (spec 15). Mesh names pick the look: Glow_* solid emissive, Glass_* faint
## sheen, Int_* / Frame* thin lines, Wheel_* trim colour, the rest body colour.

const DIR: String = "res://assets/models/vehicles/"
const GLOW_COLORS: Dictionary = {
	"Head": Color(1.0, 0.93, 0.78),
	"Tail": Color(1.0, 0.12, 0.18),
	"Strip": Color(1.0, 0.06, 0.12),
	"Visor": Color(1.0, 0.1, 0.15),
	"Gauge": Color(0.45, 0.9, 1.0),
	"Radio": Color(1.0, 0.75, 0.35),
	"NavL": Color(1.0, 0.1, 0.1),
	"NavR": Color(0.2, 1.0, 0.4),
	"Beacon": Color(1.0, 0.2, 0.2),
	"Shards": Color(0.55, 0.65, 0.8),
}

## Mesh instance id + thickness -> line mesh (parked cars share one build).
static var _line_cache: Dictionary = {}
static var _glass: Material


## Instantiates [param model] (file name without .glb) styled for the neon look.
## [param colors]: "body", "trim" (Int_*, Wheel_*), optional "glow" (overrides
## every Glow_* colour). Returns null if the model is missing.
static func build(model: String, colors: Dictionary, thickness: float,
		interior_thickness: float = 0.0035, lights_on: bool = true) -> Node3D:
	var path: String = DIR + model + ".glb"
	if not ResourceLoader.exists(path):
		push_warning("VehicleModel: missing %s (run tools/blender/build_vehicles.py)" % path)
		return null
	var root: Node3D = (load(path) as PackedScene).instantiate() as Node3D
	root.name = "Model"
	var body: Color = colors.get("body", Color(0.5, 0.5, 0.6))
	var trim: Color = colors.get("trim", body)
	for n: Node in root.find_children("*", "MeshInstance3D", true, false):
		var mi: MeshInstance3D = n
		var nm: String = String(mi.name)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if nm.begins_with("Glass_"):
			mi.material_override = _glass_material()
			continue
		if nm.begins_with("Glow_") and lights_on:
			mi.material_override = NeonParts.LINE_MATERIAL
			mi.set_instance_shader_parameter("line_color", colors.get("glow", glow_color(nm)))
			continue
		var col: Color = body
		var th: float = thickness
		if nm.begins_with("Int_") or nm.begins_with("Frame"):
			th = interior_thickness
			col = trim if nm.begins_with("Int_") else body
		elif nm.begins_with("Wheel_"):
			col = trim
		elif nm.begins_with("Glow_"):
			col = trim * 0.6  # Lights off: unlit lamps.
		_style(mi, col, th)
	return root


## Colour for a Glow_* mesh from its name.
static func glow_color(mesh_name: String) -> Color:
	for key: String in GLOW_COLORS:
		if mesh_name.contains(key):
			return GLOW_COLORS[key]
	return Color(1, 1, 1)


## Every node under [param root] whose name starts with [param prefix].
static func find_all(root: Node, prefix: String) -> Array[Node3D]:
	var out: Array[Node3D] = []
	for n: Node in root.find_children(prefix + "*", "Node3D", true, false):
		out.append(n as Node3D)
	return out


## Radius of a wheel (half its height).
static func wheel_radius(wheel: Node3D) -> float:
	var mi: MeshInstance3D = wheel as MeshInstance3D
	if mi == null or mi.mesh == null:
		return 0.33
	return maxf(mi.mesh.get_aabb().size.y * 0.5, 0.05)


static func _style(mi: MeshInstance3D, color: Color, thickness: float) -> void:
	mi.material_override = NeonParts.FACE_MATERIAL
	mi.set_instance_shader_parameter("line_color", color)
	var key: String = "%d:%.4f" % [mi.mesh.get_instance_id(), thickness]
	if not _line_cache.has(key):
		_line_cache[key] = EdgeLineBuilder.build_for_mesh(mi.mesh, thickness, 30.0)
	var lines: MeshInstance3D = MeshInstance3D.new()
	lines.name = "Lines"
	lines.mesh = _line_cache[key]
	lines.material_override = NeonParts.LINE_MATERIAL
	lines.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	lines.set_instance_shader_parameter("line_color", color)
	mi.add_child(lines)


static func _glass_material() -> Material:
	if _glass == null:
		var m: StandardMaterial3D = StandardMaterial3D.new()
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_color = Color(0.55, 0.7, 0.9, 0.07)
		m.roughness = 0.05
		m.metallic_specular = 0.9
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
		_glass = m
	return _glass
