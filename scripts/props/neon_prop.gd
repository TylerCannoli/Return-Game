@tool
class_name NeonProp
extends StaticBody3D
## A Blender prop (`assets/models/props/<prop>.glb`) in the Blueprint look:
## dark faces, glowing 30-degree feature edges and solid glow pieces, one colour
## per instance. Meshes and edge lines are built once per prop and shared.
## Origin is the model's base centre. See docs/specs/16-props.md.

const PROP_DIR: String = "res://assets/models/props/"
const LINE_MATERIAL: Material = preload("res://assets/materials/neon_line.tres")
const FACE_MATERIAL: Material = preload("res://assets/materials/neon_face.tres")
const INTERNAL_PREFIX: String = "_NeonProp"
const EDGE_ANGLE: float = 30.0

## Model name (file name in assets/models/props without .glb).
@export var prop: String = "bench":
	set(value):
		prop = value
		_rebuild()
@export var line_color: Color = Color(1.0, 0.2, 0.9):
	set(value):
		line_color = value
		_apply_color()
## Alpha 0: glow pieces use [member line_color] and live in the line mesh
## (2 draw calls, batcher-friendly). Otherwise they get their own instance.
@export var glow_color: Color = Color(0, 0, 0, 0):
	set(value):
		var split_changed: bool = (value.a > 0.0) != (glow_color.a > 0.0)
		glow_color = value
		if split_changed:
			_rebuild()
		else:
			_apply_color()
## Edge-line thickness in metres (world space); 0 = automatic from the prop size.
@export_range(0.0, 0.1, 0.001, "suffix:m") var line_thickness: float = 0.0:
	set(value):
		line_thickness = value
		_rebuild()
## Collision from the model's Col_* pieces (or its bounding box if it has none).
@export var collide: bool = true:
	set(value):
		collide = value
		_rebuild()
## Faint panel lines on the faces (0 = off).
@export_range(0.0, 1.0, 0.05) var panel_lines: float = 0.0:
	set(value):
		panel_lines = value
		_apply_color()
## Hide the prop beyond this distance (0 = never). Cheap culling for small clutter.
@export_range(0.0, 500.0, 1.0, "suffix:m") var visible_range: float = 0.0:
	set(value):
		visible_range = value
		_apply_color()

## StaticBatcher contract (same fields as NeonBox): props never glow solid.
var solid_glow: bool = false

var _faces: MeshInstance3D
var _lines: MeshInstance3D
var _glow: MeshInstance3D

static var _models: Dictionary = {}  # prop name -> Dictionary (meshes, shapes, aabb)
static var _line_cache: Dictionary = {}  # "name|thickness" -> [lines, lines_with_glow]


func _ready() -> void:
	_rebuild()


## Visual mesh instances (null before ready). Used by StaticBatcher.
func get_faces_instance() -> MeshInstance3D:
	return _faces


## Edge lines (plus glow pieces when [member glow_color] is unset).
func get_lines_instance() -> MeshInstance3D:
	return _lines


## Separate glow pieces; null unless [member glow_color] is set.
func get_glow_instance() -> MeshInstance3D:
	return _glow


func set_visuals_visible(value: bool) -> void:
	for mi: MeshInstance3D in [_faces, _lines, _glow]:
		if mi != null:
			mi.visible = value


## Model-space bounding box (empty if the prop is unknown).
func get_aabb() -> AABB:
	var model: Dictionary = load_model(prop)
	return model.get("aabb", AABB()) as AABB


## True if [param prop_name] has a GLB in the library.
static func exists(prop_name: String) -> bool:
	return ResourceLoader.exists(PROP_DIR + prop_name + ".glb")


## Automatic world-space line thickness for a prop whose longest side is [param size].
static func auto_thickness(size: float) -> float:
	return clampf(0.006 + 0.0025 * size, 0.01, 0.02)


## Loads and merges a model once: {"faces", "glow", "shapes", "aabb", "nocol"}.
static func load_model(prop_name: String) -> Dictionary:
	if _models.has(prop_name):
		return _models[prop_name]
	var model: Dictionary = {}
	if not exists(prop_name):
		push_warning("NeonProp: unknown prop '%s'" % prop_name)
		_models[prop_name] = model
		return model
	var root: Node = (load(PROP_DIR + prop_name + ".glb") as PackedScene).instantiate()
	var body: Array = []
	var glow: Array = []
	var shapes: Array[Shape3D] = []
	var nocol: bool = false
	var stack: Array = [[root, Transform3D.IDENTITY]]
	while not stack.is_empty():
		var item: Array = stack.pop_back()
		var node: Node = item[0]
		var xf: Transform3D = item[1]
		if node != root and node is Node3D:
			xf = xf * (node as Node3D).transform
		var n: String = node.name
		if n.begins_with("NoCollision"):
			nocol = true
		if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
			var mesh: Mesh = (node as MeshInstance3D).mesh
			if n.begins_with("Col"):
				var shape: ConvexPolygonShape3D = ConvexPolygonShape3D.new()
				shape.points = _points(mesh, xf)
				shapes.append(shape)
			elif n.begins_with("Glow"):
				glow.append([mesh, xf])
			else:
				body.append([mesh, xf])
		for child: Node in node.get_children():
			stack.append([child, xf])
	root.free()
	var faces: ArrayMesh = merge(body)
	model["faces"] = faces
	model["glow"] = merge(glow) if not glow.is_empty() else null
	model["shapes"] = shapes
	model["nocol"] = nocol
	var box: AABB = faces.get_aabb()
	if model["glow"] != null:
		box = box.merge((model["glow"] as ArrayMesh).get_aabb())
	model["aabb"] = box
	_models[prop_name] = model
	return model


## [lines, lines_with_glow] for a prop at a model-space thickness (cached).
static func line_meshes(prop_name: String, thickness: float) -> Array:
	var key: String = "%s|%.4f" % [prop_name, thickness]
	if _line_cache.has(key):
		return _line_cache[key]
	var model: Dictionary = load_model(prop_name)
	var result: Array = [null, null]
	if model.has("faces"):
		var lines: ArrayMesh = EdgeLineBuilder.build_for_mesh(model["faces"], thickness, EDGE_ANGLE)
		result[0] = lines
		result[1] = lines
		if model["glow"] != null:
			result[1] = merge([[lines, Transform3D.IDENTITY], [model["glow"], Transform3D.IDENTITY]])
	_line_cache[key] = result
	return result


## Merges mesh surfaces ([mesh, transform] pairs) into one surface: positions + normals only.
static func merge(parts: Array) -> ArrayMesh:
	var verts: PackedVector3Array = PackedVector3Array()
	var norms: PackedVector3Array = PackedVector3Array()
	var idx: PackedInt32Array = PackedInt32Array()
	for part: Array in parts:
		var mesh: Mesh = part[0]
		var xf: Transform3D = part[1]
		var nb: Basis = xf.basis.inverse().transposed()
		for s: int in mesh.get_surface_count():
			var arrays: Array = mesh.surface_get_arrays(s)
			var v: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var nrm: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL] if arrays[Mesh.ARRAY_NORMAL] != null else PackedVector3Array()
			var ix: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
			var base: int = verts.size()
			for k: int in v.size():
				verts.append(xf * v[k])
				norms.append((nb * nrm[k]).normalized() if k < nrm.size() else Vector3.UP)
			if ix.is_empty():
				for k: int in v.size():
					idx.append(base + k)
			else:
				for k: int in ix:
					idx.append(base + k)
	var out: ArrayMesh = ArrayMesh.new()
	if verts.is_empty():
		return out
	var arrays_out: Array = []
	arrays_out.resize(Mesh.ARRAY_MAX)
	arrays_out[Mesh.ARRAY_VERTEX] = verts
	arrays_out[Mesh.ARRAY_NORMAL] = norms
	arrays_out[Mesh.ARRAY_INDEX] = idx
	out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays_out)
	return out


static func _points(mesh: Mesh, xf: Transform3D) -> PackedVector3Array:
	var pts: PackedVector3Array = PackedVector3Array()
	for s: int in mesh.get_surface_count():
		for v: Vector3 in mesh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX] as PackedVector3Array:
			pts.append(xf * v)
	return pts


## Uniform scale of this node (trees resize this way).
func _uniform_scale() -> float:
	return maxf(absf(scale.x), 0.001)


func _rebuild() -> void:
	if not is_node_ready():
		return
	_clear_internal()
	var model: Dictionary = load_model(prop)
	if not model.has("faces"):
		return
	var aabb: AABB = model["aabb"]
	var s: float = _uniform_scale()
	var world_t: float = line_thickness if line_thickness > 0.0 else auto_thickness(aabb.get_longest_axis_size() * s)
	# Model-space thickness, snapped so similar sizes share one cached line mesh.
	var t: float = snappedf(world_t / s, 0.001)
	var lm: Array = line_meshes(prop, t)
	var split: bool = glow_color.a > 0.0 and model["glow"] != null

	_faces = _make_mi("Faces", model["faces"], FACE_MATERIAL)
	_lines = _make_mi("Lines", lm[0] if split else lm[1], LINE_MATERIAL)
	if split:
		_glow = _make_mi("Glow", model["glow"], LINE_MATERIAL)

	if collide and not model["nocol"]:
		var shapes: Array[Shape3D] = model["shapes"]
		if shapes.is_empty():
			var b: BoxShape3D = BoxShape3D.new()
			b.size = aabb.size
			_add_shape(b, aabb.get_center())
		for sh: Shape3D in shapes:
			_add_shape(sh, Vector3.ZERO)
	_apply_color()


func _make_mi(part: String, mesh: Mesh, material: Material) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = INTERNAL_PREFIX + part
	mi.mesh = mesh
	mi.material_override = material
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi, false, Node.INTERNAL_MODE_FRONT)
	return mi


func _add_shape(shape: Shape3D, at: Vector3) -> void:
	var cs: CollisionShape3D = CollisionShape3D.new()
	cs.name = INTERNAL_PREFIX + "Shape"
	cs.shape = shape
	cs.position = at
	add_child(cs, false, Node.INTERNAL_MODE_FRONT)


func _apply_color() -> void:
	for mi: MeshInstance3D in [_faces, _lines, _glow]:
		if mi == null:
			continue
		mi.visibility_range_end = visible_range
		mi.set_instance_shader_parameter("line_color", glow_color if mi == _glow else line_color)
	if _faces != null:
		_faces.set_instance_shader_parameter("panel_strength", panel_lines)


func _clear_internal() -> void:
	for child: Node in get_children(true):
		if child.name.begins_with(INTERNAL_PREFIX):
			remove_child(child)
			child.queue_free()
	_faces = null
	_lines = null
	_glow = null
