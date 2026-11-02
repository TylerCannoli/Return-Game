class_name NeonParts
extends RefCounted
## Builds neon-styled visual parts (dark faces + glowing feature edges) from any
## mesh, without physics. Used for viewmodels, enemies and props.

const LINE_MATERIAL: Material = preload("res://assets/materials/neon_line.tres")
const FACE_MATERIAL: Material = preload("res://assets/materials/neon_face.tres")


## Returns a Node3D holding a face mesh and an edge-line mesh.
## [param face_material] defaults to the dark neon face; pass another for
## special looks (enemy fill, viewmodel). [param line_material] likewise.
static func create(mesh: Mesh, color: Color, thickness: float,
		face_material: Material = null, line_material: Material = null,
		angle_threshold_deg: float = 30.0) -> Node3D:
	var lines: ArrayMesh = EdgeLineBuilder.build_for_mesh(mesh, thickness, angle_threshold_deg)
	return create_from(mesh, lines, color, face_material, line_material)


## Like create(), with a prebuilt line mesh (cache it when spawning many copies).
static func create_from(mesh: Mesh, line_mesh: Mesh, color: Color,
		face_material: Material = null, line_material: Material = null) -> Node3D:
	var root: Node3D = Node3D.new()
	var faces: MeshInstance3D = MeshInstance3D.new()
	faces.name = "Faces"
	faces.mesh = mesh
	faces.material_override = face_material if face_material != null else FACE_MATERIAL
	faces.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	faces.set_instance_shader_parameter("line_color", color)
	root.add_child(faces)
	var lines: MeshInstance3D = MeshInstance3D.new()
	lines.name = "Lines"
	lines.mesh = line_mesh
	lines.material_override = line_material if line_material != null else LINE_MATERIAL
	lines.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	lines.set_instance_shader_parameter("line_color", color)
	root.add_child(lines)
	return root


## Sets an instance shader parameter on every GeometryInstance3D under [param node].
static func set_param_recursive(node: Node, param: StringName, value: Variant) -> void:
	if node is GeometryInstance3D:
		(node as GeometryInstance3D).set_instance_shader_parameter(param, value)
	for child: Node in node.get_children():
		set_param_recursive(child, param, value)


## Returns a copy of [param mesh] with flat (per-face) normals: the faceted look.
static func flatten(mesh: Mesh) -> ArrayMesh:
	var st: SurfaceTool = SurfaceTool.new()
	st.create_from(mesh, 0)
	st.deindex()
	st.generate_normals()
	return st.commit()


## Copy of [param mesh] with normals averaged across vertices that share a
## position (flat-shaded exports split them). Used for outline shells, so the
## inflated hull doesn't crack open at hard edges.
static func smooth_normals(mesh: Mesh) -> ArrayMesh:
	var out: ArrayMesh = ArrayMesh.new()
	for si: int in mesh.get_surface_count():
		var arrays: Array = mesh.surface_get_arrays(si)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var norms: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
		var sums: Dictionary = {}
		for i: int in verts.size():
			var k: Vector3i = Vector3i((verts[i] * 10000.0).round())
			sums[k] = (sums.get(k, Vector3.ZERO) as Vector3) + norms[i]
		var new_norms: PackedVector3Array = PackedVector3Array()
		new_norms.resize(verts.size())
		for i: int in verts.size():
			var k: Vector3i = Vector3i((verts[i] * 10000.0).round())
			new_norms[i] = (sums[k] as Vector3).normalized()
		var clean: Array = []
		clean.resize(Mesh.ARRAY_MAX)
		clean[Mesh.ARRAY_VERTEX] = verts
		clean[Mesh.ARRAY_NORMAL] = new_norms
		clean[Mesh.ARRAY_INDEX] = arrays[Mesh.ARRAY_INDEX]
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, clean)
	return out
