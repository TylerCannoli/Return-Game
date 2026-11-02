class_name NeonMannequin
extends RefCounted
## Builds the faceted glass humanoid used by enemies, the target and NPCs.
## Returns a Dictionary of pivots ("Visual", "Pelvis", "HipL", "HipR", "KneeL",
## "KneeR", "Chest", "ShoulderL", "ShoulderR", "Head"). Meshes are cached, so
## spawning many is cheap. See docs/specs/05-enemies.md.

const BODY_MATERIAL: Material = preload("res://assets/materials/neon_enemy.tres")
const MODEL_PATH: String = "res://assets/models/characters/body.glb"
## Smooth stylised body (simple glossy forms, faceless egg head, neon seam rings).
const SMOOTH_PATH: String = "res://assets/models/characters/smooth.glb"
const SMOOTH_MATERIAL: Material = preload("res://assets/materials/neon_smooth.tres")
## Angular, slightly misshapen low-poly body: every polygon edge glows, dim
## fill, bright outline (built from averaged normals so it doesn't crack).
const ANGULAR_PATH: String = "res://assets/models/characters/angular.glb"
## The chosen character body (user, 2026-11-02): angular, clean, even facets.
const ANGULAR_CLEAN_PATH: String = "res://assets/models/characters/angular_clean.glb"
const DEFAULT_MODEL: String = ANGULAR_CLEAN_PATH
const ANGULAR_FILL: Material = preload("res://assets/materials/neon_body_fill.tres")
const OUTLINE_MATERIAL: Material = preload("res://assets/materials/neon_outline.tres")
## Blender part name -> pivot (tools/blender/build_character.py).
const PART_PIVOTS: Dictionary = {
	"Pelvis": "Pelvis", "Chest": "Chest", "Head": "Head", "ArmL": "ShoulderL", "ArmR": "ShoulderR",
	"ThighL": "HipL", "ThighR": "HipR", "ShinL": "KneeL", "ShinR": "KneeR",
}

# Pivots: name, parent, position (relative to parent)
const PIVOTS: Array = [
	["Pelvis", "", Vector3(0, 0.98, 0)],
	["HipL", "Pelvis", Vector3(-0.11, -0.04, 0)],
	["HipR", "Pelvis", Vector3(0.11, -0.04, 0)],
	["KneeL", "HipL", Vector3(0, -0.45, 0)],
	["KneeR", "HipR", Vector3(0, -0.45, 0)],
	["Chest", "Pelvis", Vector3(0, 0.34, 0)],
	["ShoulderL", "Chest", Vector3(-0.26, 0.18, 0)],
	["ShoulderR", "Chest", Vector3(0.26, 0.18, 0)],
	["Head", "Chest", Vector3(0, 0.42, 0)],
]
# Parts: pivot, mesh key, offset from pivot, rotation (deg), scale
const PARTS: Array = [
	["Pelvis", "pelvis", Vector3(0, 0, 0), Vector3.ZERO, Vector3(1, 1, 0.7)],
	["Chest", "chest", Vector3(0, 0, 0), Vector3.ZERO, Vector3(1, 1, 0.62)],
	["Head", "head", Vector3(0, 0, 0), Vector3.ZERO, Vector3.ONE],
	["HipL", "thigh", Vector3(0, -0.225, 0), Vector3.ZERO, Vector3.ONE],
	["HipR", "thigh", Vector3(0, -0.225, 0), Vector3.ZERO, Vector3.ONE],
	["KneeL", "shin", Vector3(0, -0.235, 0), Vector3.ZERO, Vector3.ONE],
	["KneeR", "shin", Vector3(0, -0.235, 0), Vector3.ZERO, Vector3.ONE],
	["ShoulderL", "arm", Vector3(0.06, -0.29, 0), Vector3(0, 0, -12), Vector3.ONE],
	["ShoulderR", "arm", Vector3(-0.06, -0.29, 0), Vector3(0, 0, 12), Vector3.ONE],
]

static var _cache: Dictionary = {}  # key -> [face_mesh, line_mesh]
static var _models: Dictionary = {}  # path -> Array of [name, pivot, kind ("body"/"gear"/"glow"), face_mesh, line_mesh]


## [param gear] adds the guard kit (vest, pads, belt, helmet + visor) when the
## Blender model is available.
static func build(parent: Node3D, color: Color, body_material: Material = BODY_MATERIAL, gear: bool = false,
		model: String = DEFAULT_MODEL) -> Dictionary:
	var pivots: Dictionary = {}
	var visual: Node3D = Node3D.new()
	visual.name = "Visual"
	parent.add_child(visual)
	pivots["Visual"] = visual
	for p: Array in PIVOTS:
		var n: Node3D = Node3D.new()
		n.name = p[0]
		n.position = p[2]
		var into: Node3D = visual if p[1] == "" else pivots[p[1]]
		into.add_child(n)
		pivots[p[0]] = n
	if _load_model(model):
		for part: Array in _models[model]:
			var kind: String = part[2]
			if kind != "body" and not gear:
				continue
			var mat: Material = body_material
			var line_mat: Material = null
			var c: Color = color
			if kind == "gear":
				mat = null  # dark armour faces, glowing edges
				c = color.lerp(Color.WHITE, 0.15)
			elif kind == "glow":
				mat = NeonParts.LINE_MATERIAL
				line_mat = NeonParts.LINE_MATERIAL
				c = color.lerp(Color.WHITE, 0.6) * 2.0
			if _is_angular(model) and kind == "body":
				mat = ANGULAR_FILL
			var node: Node3D = NeonParts.create_from(part[3], part[4], c, mat, line_mat)
			node.name = part[0]
			if part.size() > 5 and part[5] != null:
				var shell: MeshInstance3D = MeshInstance3D.new()
				shell.name = "Outline"
				shell.mesh = part[5]
				shell.material_override = OUTLINE_MATERIAL
				shell.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				shell.set_instance_shader_parameter("line_color", c)
				node.add_child(shell)
			(pivots[part[1]] as Node3D).add_child(node)
		return pivots
	for p: Array in PARTS:
		var meshes: Array = _meshes(p[1])
		var part: Node3D = NeonParts.create_from(meshes[0], meshes[1], color, body_material)
		part.position = p[2]
		part.rotation_degrees = p[3]
		part.scale = p[4]
		(pivots[p[0]] as Node3D).add_child(part)
	return pivots


## Seated pose: pelvis at `pelvis_y` (unscaled) above the origin, thighs
## forward, shins down. Origin on the floor: 0.55 (chair); on a seat: ~0.1.
static func pose_sit(pivots: Dictionary, pelvis_y: float) -> void:
	(pivots["Pelvis"] as Node3D).position.y = pelvis_y
	for hip: String in ["HipL", "HipR"]:
		(pivots[hip] as Node3D).rotation.x = deg_to_rad(90.0)
	for knee: String in ["KneeL", "KneeR"]:
		(pivots[knee] as Node3D).rotation.x = deg_to_rad(-90.0)


## Standing pose (undo pose_sit).
static func pose_stand(pivots: Dictionary) -> void:
	(pivots["Pelvis"] as Node3D).position.y = 0.98
	for n: String in ["HipL", "HipR", "KneeL", "KneeR"]:
		(pivots[n] as Node3D).rotation.x = 0.0


## Loads and caches a Blender body's parts once. False if the model is missing.
static func _load_model(path: String) -> bool:
	if _models.has(path):
		return not (_models[path] as Array).is_empty()
	if not ResourceLoader.exists(path):
		return false
	var smooth: bool = path == SMOOTH_PATH
	var angular: bool = _is_angular(path)
	var parts: Array = []
	var src: Node = (load(path) as PackedScene).instantiate()
	for n: Node in src.find_children("*", "MeshInstance3D", true, false):
		var mi: MeshInstance3D = n
		var nm: String = String(mi.name)
		var kind: String = "body"
		var pivot: String = PART_PIVOTS.get(nm, "")
		if nm.begins_with("Gear_") or nm.begins_with("Glow_"):
			kind = "gear" if nm.begins_with("Gear_") else "glow"
			pivot = nm.split("_")[1]
		if pivot == "":
			continue
		# Smooth bodies keep their normals (glossy rim light) and only get lines at
		# hard seams; faceted bodies are flattened and traced at 30 degrees.
		var face: Mesh = mi.mesh if smooth else NeonParts.flatten(mi.mesh)
		var threshold: float = 70.0 if smooth else (10.0 if angular else 30.0)
		var lines: Mesh = EdgeLineBuilder.build_for_mesh(face, 0.006 if smooth else (0.0045 if angular else 0.01), threshold)
		var shell: Mesh = NeonParts.smooth_normals(mi.mesh) if angular and kind == "body" else null
		parts.append([nm, pivot, kind, face, lines, shell])
	src.free()
	_models[path] = parts
	return not parts.is_empty()


static func _is_angular(path: String) -> bool:
	return path == ANGULAR_PATH or path == ANGULAR_CLEAN_PATH


static func _meshes(key: String) -> Array:
	if _cache.has(key):
		return _cache[key]
	var face: ArrayMesh
	match key:
		"pelvis": face = _cyl(0.17, 0.15, 0.2, 6)
		"chest": face = _cyl(0.27, 0.18, 0.5, 6)
		"head": face = _gem(0.145, 0.29)
		"thigh": face = _cyl(0.1, 0.08, 0.45, 5)
		"shin": face = _cyl(0.078, 0.058, 0.47, 5)
		_: face = _cyl(0.07, 0.055, 0.58, 5)  # arm
	var entry: Array = [face, EdgeLineBuilder.build_for_mesh(face, 0.012, 20.0)]
	_cache[key] = entry
	return entry


static func _cyl(top: float, bottom: float, height: float, segments: int) -> ArrayMesh:
	var m: CylinderMesh = CylinderMesh.new()
	m.top_radius = top
	m.bottom_radius = bottom
	m.height = height
	m.radial_segments = segments
	m.rings = 1
	return NeonParts.flatten(m)


static func _gem(radius: float, height: float) -> ArrayMesh:
	var m: SphereMesh = SphereMesh.new()
	m.radius = radius
	m.height = height
	m.radial_segments = 6
	m.rings = 3
	return NeonParts.flatten(m)
