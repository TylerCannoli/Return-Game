class_name EdgeLineBuilder
extends RefCounted
## Builds glowing line geometry along a mesh's feature edges.
## See docs/specs/01-neon-look.md.

## Positions closer than this are treated as the same vertex.
const WELD_EPSILON: float = 0.0001


## Returns feature edges as pairs [a0, b0, a1, b1, ...] in mesh-local space.
## An edge is a feature if it borders exactly one face (boundary), or if its two
## faces meet at more than [param angle_threshold_deg]. A threshold <= 0 returns
## every edge (full wireframe, triangle diagonals included).
static func find_feature_edges(mesh: Mesh, angle_threshold_deg: float = 30.0) -> PackedVector3Array:
	var cos_threshold: float = cos(deg_to_rad(angle_threshold_deg))
	var edge_normals: Dictionary = {}  # String key -> Array[Vector3] face normals
	var edge_points: Dictionary = {}  # String key -> PackedVector3Array [a, b]

	for surface: int in mesh.get_surface_count():
		var arrays: Array = mesh.surface_get_arrays(surface)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var indices: PackedInt32Array = PackedInt32Array()
		if arrays[Mesh.ARRAY_INDEX] != null:
			indices = arrays[Mesh.ARRAY_INDEX]
		if indices.is_empty():
			indices.resize(verts.size())
			for i: int in verts.size():
				indices[i] = i

		for t: int in range(0, indices.size() - 2, 3):
			var p: Array[Vector3] = [verts[indices[t]], verts[indices[t + 1]], verts[indices[t + 2]]]
			var normal: Vector3 = (p[1] - p[0]).cross(p[2] - p[0])
			if normal.length_squared() < 1e-12:
				continue  # degenerate triangle
			normal = normal.normalized()
			for e: int in 3:
				var a: Vector3 = p[e]
				var b: Vector3 = p[(e + 1) % 3]
				var ka: String = _vertex_key(a)
				var kb: String = _vertex_key(b)
				var key: String = ka + "|" + kb if ka < kb else kb + "|" + ka
				if not edge_normals.has(key):
					edge_normals[key] = []
					edge_points[key] = PackedVector3Array([a, b])
				(edge_normals[key] as Array).append(normal)

	var result: PackedVector3Array = PackedVector3Array()
	for key: String in edge_normals:
		var normals: Array = edge_normals[key]
		var is_feature: bool = normals.size() == 1 or angle_threshold_deg <= 0.0
		if normals.size() >= 2:
			# Feature if any pair of adjacent faces bends past the threshold.
			for i: int in normals.size():
				for j: int in range(i + 1, normals.size()):
					if absf((normals[i] as Vector3).dot(normals[j])) < cos_threshold:
						is_feature = true
		if is_feature:
			result.append_array(edge_points[key])
	return result


## Builds a mesh of thin square prisms, one per edge pair in [param edges].
## Prisms are extended by half the thickness at each end so corners close neatly.
static func build_line_mesh(edges: PackedVector3Array, thickness: float) -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	if edges.size() < 2:
		return mesh
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var half: float = thickness * 0.5
	for i: int in range(0, edges.size() - 1, 2):
		_add_prism(st, edges[i], edges[i + 1], half)
	st.generate_normals()
	return st.commit(mesh)


## Convenience: feature edges of [param mesh] turned straight into a line mesh.
static func build_for_mesh(mesh: Mesh, thickness: float, angle_threshold_deg: float = 30.0) -> ArrayMesh:
	return build_line_mesh(find_feature_edges(mesh, angle_threshold_deg), thickness)


static func _vertex_key(v: Vector3) -> String:
	var s: Vector3 = v.snapped(Vector3.ONE * WELD_EPSILON)
	return "%.4f,%.4f,%.4f" % [s.x, s.y, s.z]


static func _add_prism(st: SurfaceTool, a: Vector3, b: Vector3, half: float) -> void:
	var dir: Vector3 = b - a
	if dir.length_squared() < 1e-12:
		return
	dir = dir.normalized()
	var helper: Vector3 = Vector3.UP if absf(dir.y) < 0.99 else Vector3.RIGHT
	var u: Vector3 = dir.cross(helper).normalized() * half
	var v: Vector3 = dir.cross(u).normalized() * half
	var start: Vector3 = a - dir * half
	var end: Vector3 = b + dir * half
	var ring: Array[Vector3] = [u + v, u - v, -u - v, -u + v]
	for k: int in 4:
		var c0: Vector3 = ring[k]
		var c1: Vector3 = ring[(k + 1) % 4]
		_quad(st, start + c0, start + c1, end + c1, end + c0)
	# End caps.
	_quad(st, start + ring[0], start + ring[3], start + ring[2], start + ring[1])
	_quad(st, end + ring[0], end + ring[1], end + ring[2], end + ring[3])


static func _quad(st: SurfaceTool, p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3) -> void:
	st.add_vertex(p0)
	st.add_vertex(p1)
	st.add_vertex(p2)
	st.add_vertex(p0)
	st.add_vertex(p2)
	st.add_vertex(p3)
