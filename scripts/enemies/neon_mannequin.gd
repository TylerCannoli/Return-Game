class_name NeonMannequin
extends RefCounted
## Builds the faceted glass humanoid used by enemies, the target and NPCs.
## Returns a Dictionary of pivots ("Visual", "Pelvis", "HipL", "HipR", "KneeL",
## "KneeR", "Chest", "ShoulderL", "ShoulderR", "Head"). Meshes are cached, so
## spawning many is cheap. See docs/specs/05-enemies.md.
##
## The default body is rigged (spec 20 task 2): a Skeleton3D with Mixamo bone names
## (tools/blender/build_rig.py) drives ONE skinned mesh (faces + every-edge lines +
## outline shell, rigid 100 % per bone, one draw call), animated by a [NeonRig] with
## the clips in [RigClips]. The pivots are a Node3D tree mirroring the bones at the
## old joint positions with identity rest rotations, so gear, weapons and old posing
## code keep working; extra keys: "Spine", "Spine1", "Neck", "ClavicleL/R",
## "ElbowL/R", "HandL/R", "FootL/R", "ToeL/R", plus "Rig" (NeonRig), "Skeleton",
## "Body" and "Player" (AnimationPlayer).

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
## The rigged angular clean body (spec 20 task 2): same look, 22 bones, 19 rigid parts.
const RIG_PATH: String = "res://assets/models/characters/rig_clean.glb"
const DEFAULT_MODEL: String = RIG_PATH
const RIG_MATERIAL: Material = preload("res://assets/materials/neon_body_rig.tres")
## Mixamo bone (without "mixamorig_") -> pivot key. The old keys sit on the old joints.
const BONE_PIVOTS: Dictionary = {
	"Hips": "Pelvis", "Spine": "Spine", "Spine1": "Spine1", "Spine2": "Chest", "Neck": "Neck", "Head": "Head",
	"LeftShoulder": "ClavicleL", "LeftArm": "ShoulderL", "LeftForeArm": "ElbowL", "LeftHand": "HandL",
	"RightShoulder": "ClavicleR", "RightArm": "ShoulderR", "RightForeArm": "ElbowR", "RightHand": "HandR",
	"LeftUpLeg": "HipL", "LeftLeg": "KneeL", "LeftFoot": "FootL", "LeftToeBase": "ToeL",
	"RightUpLeg": "HipR", "RightLeg": "KneeR", "RightFoot": "FootR", "RightToeBase": "ToeR",
}
const REST_PELVIS_Y: float = 0.98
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
## Rigged model cache: {"bones": [[name, parent, local rest offset]], "mesh", "skin", "shatter"}.
static var _rig: Dictionary = {}


## [param gear] adds the guard kit (vest, pads, belt, helmet + visor) when the
## Blender model is available.
static func build(parent: Node3D, color: Color, body_material: Material = BODY_MATERIAL, gear: bool = false,
		model: String = DEFAULT_MODEL) -> Dictionary:
	if model == RIG_PATH and _load_rig():
		return _build_rigged(parent, color)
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
## Rigged and animated (a clip was played): loops [param clip] ("sit", "sit_desk",
## "sit_swing", "ride"...) as an action. Otherwise (manual mode) the clip's hips and
## legs are set on the pivots and everything stays hand-posable (the old API).
static func pose_sit(pivots: Dictionary, pelvis_y: float, clip: StringName = &"sit") -> void:
	var rig: NeonRig = pivots.get("Rig") as NeonRig
	if rig != null and rig.is_animated():
		rig.root_offset = Vector3(0, pelvis_y - REST_PELVIS_Y, 0)
		rig.play_action(clip, 0.25)
		return
	if rig != null:
		rig.apply_pose(clip, 0.0, true)  # legs only, like the old pose: callers pose the arms
	else:
		for hip: String in ["HipL", "HipR"]:
			(pivots[hip] as Node3D).rotation.x = deg_to_rad(90.0)
		for knee: String in ["KneeL", "KneeR"]:
			(pivots[knee] as Node3D).rotation.x = deg_to_rad(-90.0)
	(pivots["Pelvis"] as Node3D).position.y = pelvis_y


## Standing pose (undo pose_sit).
static func pose_stand(pivots: Dictionary) -> void:
	var rig: NeonRig = pivots.get("Rig") as NeonRig
	if rig != null and rig.is_animated():
		rig.root_offset = Vector3.ZERO
		rig.stop_action(0.25)
		return
	(pivots["Pelvis"] as Node3D).position.y = REST_PELVIS_Y
	if rig != null:
		for k: String in BONE_PIVOTS.values():
			(pivots[k] as Node3D).quaternion = Quaternion.IDENTITY
		return
	for n: String in ["HipL", "HipR", "KneeL", "KneeR"]:
		(pivots[n] as Node3D).rotation.x = 0.0


## The rigged model's bones: [[short name, parent index, local rest offset, global rest
## position]] (empty if the model is missing). Rest rotations are identity.
static func rig_rest() -> Array:
	return _rig.get("bones", []) if _load_rig() else []


## The rig of a built character (null for unrigged models).
static func rig_of(pivots: Dictionary) -> NeonRig:
	return pivots.get("Rig") as NeonRig


# --- Rigged body ------------------------------------------------------------------------

static func _build_rigged(parent: Node3D, color: Color) -> Dictionary:
	var pivots: Dictionary = {}
	var visual: Node3D = Node3D.new()
	visual.name = "Visual"
	parent.add_child(visual)
	pivots["Visual"] = visual
	var skel: Skeleton3D = Skeleton3D.new()
	skel.name = "Skeleton"
	var bones: Array = _rig["bones"]
	var nodes: Array[Node3D] = []
	for i: int in bones.size():
		var b: Array = bones[i]
		skel.add_bone("mixamorig_" + String(b[0]))
		if int(b[1]) >= 0:
			skel.set_bone_parent(i, b[1])
		skel.set_bone_rest(i, Transform3D(Basis(), b[2]))
		var n: Node3D = Node3D.new()
		var key: String = BONE_PIVOTS.get(b[0], b[0])
		n.name = key
		n.position = b[2]
		n.set_meta("pivot", true)
		(visual if int(b[1]) < 0 else nodes[b[1]]).add_child(n)
		nodes.append(n)
		pivots[key] = n
	skel.reset_bone_poses()
	visual.add_child(skel)
	var body: MeshInstance3D = MeshInstance3D.new()
	body.name = "Body"
	body.mesh = _rig["mesh"]
	body.skin = _rig["skin"]
	body.material_override = RIG_MATERIAL
	body.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	body.set_instance_shader_parameter("line_color", color)
	body.set_instance_shader_parameter("glow_color", color.lerp(Color.WHITE, 0.6))
	body.set_instance_shader_parameter("fill", 1.0)
	skel.add_child(body)
	body.skeleton = NodePath("..")
	var player: AnimationPlayer = AnimationPlayer.new()
	player.name = "AnimationPlayer"
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	player.deterministic = false  # every clip keys the bones it moves; skip rest resets
	player.add_animation_library(&"", RigClips.library())
	visual.add_child(player)
	player.root_node = NodePath("..")
	var rig: NeonRig = NeonRig.new()
	rig.name = "Rig"
	visual.add_child(rig)
	rig.setup(skel, player, nodes, _rig["shatter"])
	pivots["Rig"] = rig
	pivots["Skeleton"] = skel
	pivots["Body"] = body
	pivots["Player"] = player
	return pivots


## Loads the rigged model once: bones from its Skeleton3D, parts (Part_<Bone>) merged
## into one skinned mesh (flags in vertex colour: faces 0, edge prisms R, outline shell G;
## shaders/neon_gear.gdshader) plus per-bone faces for the shatter.
static func _load_rig() -> bool:
	if not _rig.is_empty():
		return _rig.has("mesh")
	_rig["failed"] = true
	if not ResourceLoader.exists(RIG_PATH):
		return false
	var src: Node = (load(RIG_PATH) as PackedScene).instantiate()
	var found: Array[Node] = src.find_children("*", "Skeleton3D", true, false)
	if found.is_empty():
		src.free()
		return false
	var sk: Skeleton3D = found[0]
	var bones: Array = []
	var index: Dictionary = {}
	for i: int in sk.get_bone_count():
		var nm: String = sk.get_bone_name(i).trim_prefix("mixamorig_").trim_prefix("mixamorig:")
		var parent: int = sk.get_bone_parent(i)
		var g: Vector3 = sk.get_bone_global_rest(i).origin
		var local: Vector3 = g - (sk.get_bone_global_rest(parent).origin if parent >= 0 else Vector3.ZERO)
		bones.append([nm, parent, local, g])
		index[nm] = i
	var st: SurfaceTool = SurfaceTool.new()
	st.set_skin_weight_count(SurfaceTool.SKIN_4_WEIGHTS)
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var shatter: Array = []
	for n: Node in src.find_children("Part_*", "MeshInstance3D", true, false):
		var mi: MeshInstance3D = n
		var bone_name: String = String(mi.name).trim_prefix("Part_")
		if not index.has(bone_name):
			continue
		var b: int = index[bone_name]
		var plain: ArrayMesh = _strip(mi.mesh)
		var face: ArrayMesh = NeonParts.flatten(plain)
		_append_skinned(st, face, b, Color(0, 0, 0))
		_append_skinned(st, EdgeLineBuilder.build_for_mesh(face, 0.0045, 10.0), b, Color(1, 0, 0))
		_append_skinned(st, NeonParts.smooth_normals(plain), b, Color(0, 1, 0))
		shatter.append([b, face.get_faces(), bones[b][3]])
	src.free()
	var skin: Skin = Skin.new()
	for i: int in bones.size():
		skin.add_named_bind("mixamorig_" + String(bones[i][0]), Transform3D(Basis(), -(bones[i][3] as Vector3)))
	_rig = {"bones": bones, "mesh": st.commit(), "skin": skin, "shatter": shatter}
	return true


## Vertices, normals and indices only (drops the GLB's skin arrays).
static func _strip(mesh: Mesh) -> ArrayMesh:
	var out: ArrayMesh = ArrayMesh.new()
	for si: int in mesh.get_surface_count():
		var arrays: Array = mesh.surface_get_arrays(si)
		var clean: Array = []
		clean.resize(Mesh.ARRAY_MAX)
		clean[Mesh.ARRAY_VERTEX] = arrays[Mesh.ARRAY_VERTEX]
		clean[Mesh.ARRAY_NORMAL] = arrays[Mesh.ARRAY_NORMAL]
		clean[Mesh.ARRAY_INDEX] = arrays[Mesh.ARRAY_INDEX]
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, clean)
	return out


static func _append_skinned(st: SurfaceTool, mesh: Mesh, bone: int, flags: Color) -> void:
	var bones: PackedInt32Array = PackedInt32Array([bone, 0, 0, 0])
	var weights: PackedFloat32Array = PackedFloat32Array([1.0, 0.0, 0.0, 0.0])
	for si: int in mesh.get_surface_count():
		var arrays: Array = mesh.surface_get_arrays(si)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var norms: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
		var idx: PackedInt32Array = PackedInt32Array()
		if arrays[Mesh.ARRAY_INDEX] != null:
			idx = arrays[Mesh.ARRAY_INDEX]
		var count: int = idx.size() if not idx.is_empty() else verts.size()
		for k: int in count:
			var i: int = idx[k] if not idx.is_empty() else k
			st.set_color(flags)
			st.set_normal(norms[i] if not norms.is_empty() else Vector3.UP)
			st.set_bones(bones)
			st.set_weights(weights)
			st.add_vertex(verts[i])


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
