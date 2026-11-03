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
const SLOW_MAX_SHARDS: int = 2400
## Slow mode: brightness of a held facet, and of the crack front passing through it.
const HOLD_GLOW: float = 0.06
const CRACK_GLOW: float = 1.5

var _basis: Array[Basis] = []  ## Triangle shape basis (e1, e2, n*thickness).
var _pos: PackedVector3Array = PackedVector3Array()
var _vel: PackedVector3Array = PackedVector3Array()
var _axis: PackedVector3Array = PackedVector3Array()
var _spin: PackedFloat32Array = PackedFloat32Array()
var _angle: PackedFloat32Array = PackedFloat32Array()
var _life: PackedFloat32Array = PackedFloat32Array()
var _age: float = 0.0
var _max_life: float = 0.0
## Slow (execution) mode: each shard holds until its release time (spec 21).
var _release: PackedFloat32Array = PackedFloat32Array()
var _slow: bool = false
var _adopted: Node3D = null  ## Slow mode: the victim's own line model, faded out as it cracks.
var _adopt_fade: float = 1.0
var _adopt_color: Color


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


## Execution shatter (spec 21): the body cracks outward from [param wound]; each facet
## holds in place until the crack front reaches it, flashes, then drops off with little
## speed, so the pieces fall around the blade. Still world time.
static func spawn_slow(parent: Node, visual_root: Node3D, color: Color, wound: Vector3,
		blade_dir: Vector3, spread_time: float = 1.25) -> Shatter:
	var s: Shatter = Shatter.new()
	parent.add_child(s)
	s.global_transform = Transform3D.IDENTITY
	s._slow = true
	# True-size facets (no enlarging): the held body must read as the same figure.
	s._build(visual_root, color, wound, blade_dir, SLOW_MAX_SHARDS)
	s._make_slow(wound, blade_dir, spread_time)
	s._adopt(visual_root, color, spread_time)
	return s


static func collect_triangles(visual_root: Node3D) -> PackedVector3Array:
	var tris: PackedVector3Array = PackedVector3Array()
	var stack: Array[Node] = [visual_root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		stack.append_array(n.get_children())
		if n is NeonRig:  # the rigged body: one skinned mesh, faces per bone at the current pose
			(n as NeonRig).append_shatter_triangles(tris)
			continue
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
	var grow: float = sqrt(float(stride)) * (1.3 if stride > 1 else 1.0) if max_shards == MAX_SHARDS else 1.0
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


func _make_slow(wound: Vector3, blade_dir: Vector3, spread_time: float) -> void:
	var n: int = _basis.size()
	_release.resize(n)
	var far: float = 0.01
	for i: int in n:
		far = maxf(far, _pos[i].distance_to(wound))
	var flat: Vector3 = Vector3(blade_dir.x, 0.0, blade_dir.z).normalized()
	_max_life = 0.0
	for i: int in n:
		var d: float = _pos[i].distance_to(wound) / far
		var t: float = 0.08 + pow(d, 0.8) * spread_time + randf_range(0.0, 0.22)
		_release[i] = t
		var away: Vector3 = _pos[i] - wound
		away.y = 0.0
		var out: Vector3 = away.normalized() if away.length() > 0.01 else Vector3.ZERO
		# A gentle drop: mostly gravity, a little drift away from the blade line.
		_vel[i] = out * randf_range(0.15, 0.7) + flat * randf_range(-0.2, 0.35) + Vector3.UP * randf_range(-0.2, 0.4)
		_spin[i] = randf_range(1.5, 6.0)
		_life[i] = t + randf_range(1.3, 1.8)
		_max_life = maxf(_max_life, _life[i])


## Keeps the victim's line model (edges + outline) on screen while the body cracks,
## with its faces hidden (the held facets stand in for them), fading out as facets go.
func _adopt(visual_root: Node3D, color: Color, spread_time: float) -> void:
	var xf: Transform3D = visual_root.global_transform
	visual_root.get_parent().remove_child(visual_root)
	add_child(visual_root)
	visual_root.global_transform = xf
	for n: Node in visual_root.find_children("*", "", true, false):
		if n.name == "Faces":
			(n as MeshInstance3D).visible = false
		elif n is NeonRig:
			(n as NeonRig).freeze()  # hold the last pose while the facets crack
	NeonParts.set_param_recursive(visual_root, "hide_faces", 1.0)
	_adopted = visual_root
	_adopt_fade = spread_time
	_adopt_color = color


## Seconds until the last facet lets go (slow mode), else 0.
func release_span() -> float:
	var m: float = 0.0
	for t: float in _release:
		m = maxf(m, t)
	return m


func shard_count() -> int:
	return _basis.size()


func _process(delta: float) -> void:
	_age += delta
	if _age >= _max_life:
		queue_free()
		return
	if _adopted != null:
		var k: float = clampf(1.0 - (_age - 0.1) / _adopt_fade, 0.0, 1.0)
		if k <= 0.0:
			_adopted.queue_free()
			_adopted = null
		else:
			NeonParts.set_param_recursive(_adopted, "line_color", _adopt_color * (0.4 + 0.8 * k) * k)
	var mm: MultiMesh = multimesh
	for i: int in _basis.size():
		if _slow and _age < _release[i]:
			# Holding: the crack front brightens the facet just before it goes.
			var lead: float = _release[i] - _age
			var glow: float = HOLD_GLOW + (CRACK_GLOW - HOLD_GLOW) * clampf(1.0 - lead / 0.18, 0.0, 1.0)
			mm.set_instance_custom_data(i, Color(glow, 0, 0, 0))
			continue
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
