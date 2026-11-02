class_name KitLibrary
extends RefCounted
## Building-kit piece cache: loads assets/models/kit/kit.glb once and turns each
## piece into one combined mesh (dark faces + glowing edge ribbons + glow parts,
## roles in vertex COLOR) drawn with neon_kit_baked through MultiMeshes.
## See docs/specs/14-building-kit.md.

const KIT_PATH: String = "res://assets/models/kit/kit.glb"
const SHADER: Shader = preload("res://shaders/neon_kit_baked.gdshader")
## Line width in metres (set on the material; the shader expands the ribbons).
const LINE_THICKNESS: float = 0.022
const ANGLE_THRESHOLD: float = 30.0
const GLOW_PREFIX: String = "Glow_"
## Pieces whose origin is not on a wall (no wall-plane pruning).
const FREE_STANDING: Array[StringName] = [&"WaterTank", &"Antenna", &"RoofAC", &"Parapet"]
const WALL_EPS: float = 0.004
const SHORT_DEPTH_EDGE: float = 0.1

## Set false (before levels load) to skip all kit detail (benchmark "nokit").
static var enabled: bool = true

static var _meshes: Dictionary = {}  # StringName -> ArrayMesh
static var _line_edges: Dictionary = {}  # StringName -> int (ribbon count)
static var _material: ShaderMaterial = null
static var _loaded: bool = false


## Combined mesh for [param piece], or null if the kit has no such piece.
static func get_mesh(piece: StringName) -> ArrayMesh:
	_ensure_loaded()
	return _meshes.get(piece, null)


static func has_piece(piece: StringName) -> bool:
	_ensure_loaded()
	return _meshes.has(piece)


static func piece_names() -> Array[StringName]:
	_ensure_loaded()
	var out: Array[StringName] = []
	for k: StringName in _meshes:
		out.append(k)
	return out


## Number of line ribbons built for [param piece] (after merging and pruning).
static func line_count(piece: StringName) -> int:
	_ensure_loaded()
	return _line_edges.get(piece, 0)


static func material() -> ShaderMaterial:
	if _material == null:
		_material = ShaderMaterial.new()
		_material.shader = SHADER
		_material.set_shader_parameter(&"line_half_width", LINE_THICKNESS * 0.5)
	return _material


## One MultiMeshInstance3D drawing [param piece] at each transform (in the parent's
## space). [param colors] are line colours, [param glows] glow colours (both linear).
static func make_instance(piece: StringName, xforms: Array[Transform3D], colors: PackedColorArray,
		glows: PackedColorArray) -> MultiMeshInstance3D:
	var mesh: ArrayMesh = get_mesh(piece)
	if mesh == null or xforms.is_empty():
		return null
	var mm: MultiMesh = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = mesh
	mm.instance_count = xforms.size()
	for i: int in xforms.size():
		mm.set_instance_transform(i, xforms[i])
		mm.set_instance_color(i, colors[i])
		mm.set_instance_custom_data(i, glows[i])
	var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
	mmi.name = "Kit_" + String(piece)
	mmi.multimesh = mm
	mmi.material_override = material()
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mmi


static func _ensure_loaded() -> void:
	if _loaded:
		return
	_loaded = true
	var scene: PackedScene = load(KIT_PATH) as PackedScene
	if scene == null:
		push_error("KitLibrary: missing " + KIT_PATH)
		return
	var root: Node = scene.instantiate()
	var found: Dictionary = {}  # name -> Mesh
	var stack: Array[Node] = [root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		stack.append_array(n.get_children())
		if n is MeshInstance3D and (n as MeshInstance3D).mesh != null:
			found[String(n.name)] = (n as MeshInstance3D).mesh
	root.free()
	for key: String in found:
		if key.begins_with(GLOW_PREFIX):
			continue
		var piece: StringName = StringName(key)
		var glow: Mesh = found.get(GLOW_PREFIX + key, null)
		_meshes[piece] = _combine(piece, found[key], glow)


static func _combine(piece: StringName, faces: Mesh, glow: Mesh) -> ArrayMesh:
	var v: PackedVector3Array = PackedVector3Array()
	var n: PackedVector3Array = PackedVector3Array()
	var c: PackedColorArray = PackedColorArray()
	var uv: PackedVector2Array = PackedVector2Array()
	var idx: PackedInt32Array = PackedInt32Array()
	_append_surfaces(faces, Color(0, 0, 0, 0), v, n, c, uv, idx)
	_line_edges[piece] = _append_lines(faces, not FREE_STANDING.has(piece), v, n, c, uv, idx)
	if glow != null:
		_append_surfaces(glow, Color(0, 0, 0, 1), v, n, c, uv, idx)
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = v
	arrays[Mesh.ARRAY_NORMAL] = n
	arrays[Mesh.ARRAY_COLOR] = c
	arrays[Mesh.ARRAY_TEX_UV] = uv
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh: ArrayMesh = ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.resource_name = String(piece)
	return mesh


## Appends a mesh's triangles, dropping back faces lying flat on the wall (never seen).
static func _append_surfaces(mesh: Mesh, role: Color, v: PackedVector3Array, n: PackedVector3Array,
		c: PackedColorArray, uv: PackedVector2Array, idx: PackedInt32Array) -> void:
	for s: int in mesh.get_surface_count():
		var arrays: Array = mesh.surface_get_arrays(s)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var norms: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
		var ind: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
		var base: int = v.size()
		v.append_array(verts)
		n.append_array(norms)
		var cols: PackedColorArray = PackedColorArray()
		cols.resize(verts.size())
		cols.fill(role)
		c.append_array(cols)
		var uvs: PackedVector2Array = PackedVector2Array()
		uvs.resize(verts.size())
		uv.append_array(uvs)
		if ind.is_empty():
			ind.resize(verts.size())
			for k: int in verts.size():
				ind[k] = k
		for t: int in range(0, ind.size() - 2, 3):
			var i0: int = ind[t]
			var i1: int = ind[t + 1]
			var i2: int = ind[t + 2]
			if absf(verts[i0].z) < WALL_EPS and absf(verts[i1].z) < WALL_EPS and absf(verts[i2].z) < WALL_EPS \
					and norms[i0].z < -0.9:
				continue
			idx.append_array(PackedInt32Array([base + i0, base + i1, base + i2]))


## Feature edges as camera-facing ribbons: 4 verts + 2 triangles each, expanded
## to LINE_THICKNESS in neon_kit_baked's vertex shader (world space, so stretched
## strips keep their width). Line verts carry the edge direction in NORMAL and
## (side, end) in UV. Collinear touching segments are merged first. Edges lying
## on the wall plane (z = 0) and short depth edges are pruned for wall pieces:
## the front outlines carry the shape. Returns the ribbon count.
static func _append_lines(mesh: Mesh, prune_wall: bool, v: PackedVector3Array, n: PackedVector3Array,
		c: PackedColorArray, uv: PackedVector2Array, idx: PackedInt32Array) -> int:
	var edges: PackedVector3Array = EdgeLineBuilder.find_feature_edges(mesh, ANGLE_THRESHOLD)
	var groups: Dictionary = {}  # key -> [dir, p0, Array of Vector2 intervals]
	for i: int in range(0, edges.size() - 1, 2):
		var a: Vector3 = edges[i]
		var b: Vector3 = edges[i + 1]
		var d: Vector3 = b - a
		if d.length_squared() < 1e-10:
			continue
		if prune_wall:
			if absf(a.z) < WALL_EPS and absf(b.z) < WALL_EPS:
				continue
			if absf(d.normalized().z) > 0.99 and d.length() < SHORT_DEPTH_EDGE:
				continue
		d = d.normalized()
		if d.x < -1e-4 or (absf(d.x) <= 1e-4 and (d.y < -1e-4 or (absf(d.y) <= 1e-4 and d.z < 0.0))):
			d = -d
		var p0: Vector3 = a - d * a.dot(d)
		var key: String = "%.3f,%.3f,%.3f|%.3f,%.3f,%.3f" % [d.x, d.y, d.z, p0.x, p0.y, p0.z]
		var ta: float = a.dot(d)
		var tb: float = b.dot(d)
		if not groups.has(key):
			groups[key] = [d, p0, []]
		(groups[key][2] as Array).append(Vector2(minf(ta, tb), maxf(ta, tb)))
	var count: int = 0
	for key: String in groups:
		var g: Array = groups[key]
		var d: Vector3 = g[0]
		var p0: Vector3 = g[1]
		var spans: Array = g[2]
		spans.sort_custom(func(x: Vector2, y: Vector2) -> bool: return x.x < y.x)
		var cur: Vector2 = spans[0]
		for k: int in range(1, spans.size()):
			var s: Vector2 = spans[k]
			if s.x <= cur.y + 1e-3:
				cur.y = maxf(cur.y, s.y)
			else:
				_ribbon(p0 + d * cur.x, p0 + d * cur.y, d, v, n, c, uv, idx)
				count += 1
				cur = s
		_ribbon(p0 + d * cur.x, p0 + d * cur.y, d, v, n, c, uv, idx)
		count += 1
	return count


static func _ribbon(a: Vector3, b: Vector3, d: Vector3, v: PackedVector3Array, n: PackedVector3Array,
		c: PackedColorArray, uv: PackedVector2Array, idx: PackedInt32Array) -> void:
	var base: int = v.size()
	v.append_array(PackedVector3Array([a, a, b, b]))
	n.append_array(PackedVector3Array([d, d, d, d]))
	c.append_array(PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 0), Color(1, 1, 1, 0), Color(1, 1, 1, 0)]))
	uv.append_array(PackedVector2Array([Vector2(-1, -1), Vector2(1, -1), Vector2(-1, 1), Vector2(1, 1)]))
	# Clockwise (Godot front face) as seen from the camera the shader turns it to.
	idx.append_array(PackedInt32Array([base, base + 3, base + 1, base, base + 2, base + 3]))
