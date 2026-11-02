class_name Shatter
extends MultiMeshInstance3D
## Breaks a visual into its facets: one shard per triangle, flying, spinning,
## bouncing and fading in world time (so they hang during Surge).
## See docs/specs/05-enemies.md.

const SHARD_MATERIAL: Material = preload("res://assets/materials/neon_shard.tres")
const MAX_SHARDS: int = 900
const MIN_AREA: float = 0.0001  # m^2 (1 cm^2)
const GRAVITY: float = 9.8
const RESTITUTION: float = 0.35
const FADE_TIME: float = 0.6
const SHARD_THICKNESS: float = 0.012

var _basis: Array[Basis] = []  ## Triangle shape basis (e1, e2, n*thickness).
var _pos: PackedVector3Array = PackedVector3Array()
var _vel: PackedVector3Array = PackedVector3Array()
var _axis: PackedVector3Array = PackedVector3Array()
var _spin: PackedFloat32Array = PackedFloat32Array()
var _angle: PackedFloat32Array = PackedFloat32Array()
var _life: PackedFloat32Array = PackedFloat32Array()
var _age: float = 0.0
var _max_life: float = 0.0


## Spawns a shatter of every "Faces" mesh under [param visual_root] (and every
## mesh carrying a "shatter_mesh" meta: merged gear meshes, docs/specs/13).
## [param max_shards] caps the burst (triangles are sampled evenly).
static func spawn(parent: Node, visual_root: Node3D, color: Color,
		hit_point: Vector3, hit_dir: Vector3, max_shards: int = MAX_SHARDS) -> Shatter:
	var s: Shatter = Shatter.new()
	parent.add_child(s)
	s.global_transform = Transform3D.IDENTITY
	s._build(visual_root, color, hit_point, hit_dir, max_shards)
	return s


static func collect_triangles(visual_root: Node3D) -> PackedVector3Array:
	var tris: PackedVector3Array = PackedVector3Array()
	var stack: Array[Node] = [visual_root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		stack.append_array(n.get_children())
		if not (n is MeshInstance3D):
			continue
		var mi: MeshInstance3D = n
		var source: Mesh = null
		if mi.has_meta("shatter_mesh"):
			source = mi.get_meta("shatter_mesh") as Mesh
		elif mi.name == "Faces":
			source = mi.mesh
		if source == null:
			continue
		var xf: Transform3D = mi.global_transform
		var faces: PackedVector3Array = source.get_faces()
		for v: Vector3 in faces:
			tris.append(xf * v)
	return tris


func _build(visual_root: Node3D, color: Color, hit_point: Vector3, hit_dir: Vector3,
		max_shards: int = MAX_SHARDS) -> void:
	var tris: PackedVector3Array = collect_triangles(visual_root)
	# Dense (smooth) meshes: sample triangles evenly across the whole body and
	# enlarge each shard so the burst still covers the full silhouette.
	var tri_count: int = tris.size() / 3
	var stride: int = maxi(1, ceili(float(tri_count) / max_shards))
	# (A deliberately small burst, max_shards below the cap, keeps true-size shards.)
	var grow: float = sqrt(float(stride)) * (1.3 if stride > 1 else 1.0) if max_shards >= MAX_SHARDS else 1.0
	for i: int in range(0, tris.size() - 2, 3 * stride):
		if _basis.size() >= max_shards:
			break
		var a: Vector3 = tris[i]
		var e1: Vector3 = (tris[i + 1] - a) * grow
		var e2: Vector3 = (tris[i + 2] - a) * grow
		var cross: Vector3 = e1.cross(e2)
		if cross.length() * 0.5 < MIN_AREA:
			continue
		var centroid: Vector3 = a + (e1 + e2) / 3.0
		_basis.append(Basis(e1, e2, cross.normalized() * SHARD_THICKNESS))
		_pos.append(centroid)
		var away: Vector3 = (centroid - hit_point).normalized()
		var v: Vector3 = away * randf_range(1.5, 4.0) + hit_dir.normalized() * randf_range(2.0, 5.0) \
				+ Vector3.UP * randf_range(0.5, 2.5)
		_vel.append(v)
		_axis.append(Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)).normalized())
		_spin.append(randf_range(4.0, 14.0))
		_angle.append(0.0)
		var life: float = randf_range(1.6, 2.0)
		_life.append(life)
		_max_life = maxf(_max_life, life)

	var mm: MultiMesh = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = _unit_shard_mesh()
	mm.instance_count = _basis.size()
	multimesh = mm
	material_override = SHARD_MATERIAL
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for i: int in _basis.size():
		mm.set_instance_color(i, color)
		mm.set_instance_custom_data(i, Color(1, 0, 0, 0))
		mm.set_instance_transform(i, Transform3D(_basis[i], _pos[i]))


func shard_count() -> int:
	return _basis.size()


func _process(delta: float) -> void:
	_age += delta
	if _age >= _max_life:
		queue_free()
		return
	var mm: MultiMesh = multimesh
	for i: int in _basis.size():
		var v: Vector3 = _vel[i]
		v.y -= GRAVITY * delta
		var p: Vector3 = _pos[i] + v * delta
		if p.y < 0.01 and v.y < 0.0:
			p.y = 0.01
			v.y = -v.y * RESTITUTION
			v.x *= 0.7
			v.z *= 0.7
			_spin[i] *= 0.6
		_vel[i] = v
		_pos[i] = p
		_angle[i] += _spin[i] * delta
		var rot: Basis = Basis(_axis[i], _angle[i])
		mm.set_instance_transform(i, Transform3D(rot * _basis[i], p))
		var fade: float = clampf((_life[i] - _age) / FADE_TIME, 0.0, 1.0)
		mm.set_instance_custom_data(i, Color(fade, 0, 0, 0))


## Unit triangle prism, centroid at origin: maps onto a real triangle via
## Basis(e1, e2, n * thickness).
static func _unit_shard_mesh() -> ArrayMesh:
	var c: Vector3 = Vector3(1.0 / 3.0, 1.0 / 3.0, 0.0)
	var t: Array[Vector3] = [Vector3(0, 0, 0) - c, Vector3(1, 0, 0) - c, Vector3(0, 1, 0) - c]
	var h: Vector3 = Vector3(0, 0, 0.5)
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var top: Array[Vector3] = [t[0] + h, t[1] + h, t[2] + h]
	var bot: Array[Vector3] = [t[0] - h, t[1] - h, t[2] - h]
	for v: Vector3 in [top[0], top[1], top[2], bot[0], bot[2], bot[1]]:
		st.add_vertex(v)
	for k: int in 3:
		var j: int = (k + 1) % 3
		for v: Vector3 in [top[k], bot[k], bot[j], top[k], bot[j], top[j]]:
			st.add_vertex(v)
	st.generate_normals()
	return st.commit()
