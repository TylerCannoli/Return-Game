class_name StaticBatcher
extends Node3D
## Merges the visuals of every NeonBox under [member target] into a few meshes
## per spatial cell (faces + lines), with colours baked into vertex colours.
## KitBuilding facade pieces go into per-cell MultiMeshes (one per piece type,
## colours in the instance colour/custom data, neon_kit_baked) that hide past
## [member kit_range]; the plain batched box stays as the far LOD.
## Collision stays on the original boxes. Cuts draw calls by 10-50x.
## See docs/specs/08-district.md ("Tech") and docs/specs/14-building-kit.md.

const FACE_BAKED: Material = preload("res://assets/materials/neon_face_baked.tres")
const LINE_BAKED: Material = preload("res://assets/materials/neon_line_baked.tres")

## Root whose NeonBox descendants get batched. Defaults to the parent.
@export var target: NodePath = ^".."
## Cells keep frustum culling effective; each cell becomes 2 draw calls.
@export var cell_size: float = 25.0
## Boxes in this group are left alone (doors, moving props).
@export var exclude_group: StringName = &"dynamic"
@export var enabled: bool = true
## Kit pieces (windows, balconies...) are hidden beyond this camera distance.
@export var kit_range: float = 100.0
## Distance band over which kit cells fade out (0 = hard cut).
@export var kit_range_margin: float = 0.0

var batched_box_count: int = 0
var cell_count: int = 0
var kit_building_count: int = 0
var kit_instance_count: int = 0
var kit_multimesh_count: int = 0


func _ready() -> void:
	if enabled:
		batch.call_deferred()


## Builds the merged meshes and hides the original box visuals.
func batch() -> void:
	var root: Node = get_node_or_null(target)
	if root == null:
		return
	var cells: Dictionary = {}  # Vector2i -> {"faces": Arrays, "lines": Arrays}
	var to_hide: Array[NeonBox] = []
	var inv: Transform3D = global_transform.affine_inverse()
	var boxes: Array[NeonBox] = _find_boxes(root)
	_batch_kit(boxes, inv)
	for box: NeonBox in boxes:
		var key: Vector2i = Vector2i(floori(box.global_position.x / cell_size), floori(box.global_position.z / cell_size))
		if not cells.has(key):
			cells[key] = {"faces": _new_buffers(), "lines": _new_buffers()}
		var c: Dictionary = cells[key]
		var faces_mi: MeshInstance3D = box.get_faces_instance()
		var lines_mi: MeshInstance3D = box.get_lines_instance()
		if faces_mi == null or lines_mi == null:
			continue
		var col: Color = box.line_color.srgb_to_linear()
		# Solid-glow faces are emissive: they go in the line (emissive) batch.
		var face_bucket: Dictionary = c["lines"] if box.solid_glow else c["faces"]
		_append(face_bucket, faces_mi.mesh, inv * faces_mi.global_transform, Color(col, box.panel_lines))
		_append(c["lines"], lines_mi.mesh, inv * lines_mi.global_transform, Color(col, 0.0))
		to_hide.append(box)

	for key: Vector2i in cells:
		var c: Dictionary = cells[key]
		_emit_mesh("Cell%d_%d_Faces" % [key.x, key.y], c["faces"], FACE_BAKED)
		_emit_mesh("Cell%d_%d_Lines" % [key.x, key.y], c["lines"], LINE_BAKED)
	for box: NeonBox in to_hide:
		box.set_visuals_visible(false)
	batched_box_count = to_hide.size()
	cell_count = cells.size()


## Groups every KitBuilding's pieces by (cell, piece) into MultiMeshes.
func _batch_kit(boxes: Array[NeonBox], inv: Transform3D) -> void:
	var kit_cells: Dictionary = {}  # Vector2i -> {piece: [Array[Transform3D], PackedColorArray, PackedColorArray]}
	for box: NeonBox in boxes:
		if not box is KitBuilding:
			continue
		var kb: KitBuilding = box as KitBuilding
		var base: Transform3D = inv * kb.global_transform
		for p: KitBuilding.Placement in kb.get_kit_placements():
			var xf: Transform3D = base * p.xform
			var world: Vector3 = global_transform * xf.origin
			var key: Vector2i = Vector2i(floori(world.x / cell_size), floori(world.z / cell_size))
			if not kit_cells.has(key):
				kit_cells[key] = {}
			var cell: Dictionary = kit_cells[key]
			if not cell.has(p.piece):
				var xs: Array[Transform3D] = []
				cell[p.piece] = [xs, PackedColorArray(), PackedColorArray()]
			var e: Array = cell[p.piece]
			(e[0] as Array).append(xf)
			var cs: PackedColorArray = e[1]
			cs.append(p.color.srgb_to_linear())
			e[1] = cs
			var gs: PackedColorArray = e[2]
			gs.append(p.glow.srgb_to_linear())
			e[2] = gs
			kit_instance_count += 1
		kb.mark_kit_batched()
		kit_building_count += 1
	for key: Vector2i in kit_cells:
		var cell: Dictionary = kit_cells[key]
		for piece: StringName in cell:
			var e: Array = cell[piece]
			var mmi: MultiMeshInstance3D = KitLibrary.make_instance(piece, e[0], e[1], e[2])
			if mmi == null:
				continue
			mmi.name = "Cell%d_%d_Kit_%s" % [key.x, key.y, piece]
			if kit_range > 0.0:
				mmi.visibility_range_end = kit_range
				mmi.visibility_range_end_margin = kit_range_margin
				if kit_range_margin > 0.0:
					mmi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
			add_child(mmi)
			kit_multimesh_count += 1


func _find_boxes(root: Node) -> Array[NeonBox]:
	var out: Array[NeonBox] = []
	var stack: Array[Node] = [root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		stack.append_array(n.get_children())
		if n is NeonBox and not n.is_in_group(exclude_group):
			out.append(n)
	return out


static func _new_buffers() -> Dictionary:
	return {
		"v": PackedVector3Array(), "n": PackedVector3Array(),
		"c": PackedColorArray(), "i": PackedInt32Array(),
	}


static func _append(buf: Dictionary, mesh: Mesh, xf: Transform3D, color: Color) -> void:
	# Packed arrays are value types: work on locals and write them back.
	var out_v: PackedVector3Array = buf["v"]
	var out_n: PackedVector3Array = buf["n"]
	var out_c: PackedColorArray = buf["c"]
	var out_i: PackedInt32Array = buf["i"]
	var basis_n: Basis = xf.basis.inverse().transposed()
	for s: int in mesh.get_surface_count():
		var arrays: Array = mesh.surface_get_arrays(s)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var norms: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL] if arrays[Mesh.ARRAY_NORMAL] != null else PackedVector3Array()
		var idx: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
		var base: int = out_v.size()
		for k: int in verts.size():
			out_v.append(xf * verts[k])
			out_n.append((basis_n * norms[k]).normalized() if k < norms.size() else Vector3.UP)
			out_c.append(color)
		if idx.is_empty():
			for k: int in verts.size():
				out_i.append(base + k)
		else:
			for k: int in idx:
				out_i.append(base + k)
	buf["v"] = out_v
	buf["n"] = out_n
	buf["c"] = out_c
	buf["i"] = out_i


func _emit_mesh(mesh_name: String, buf: Dictionary, material: Material) -> void:
	if (buf["v"] as PackedVector3Array).is_empty():
		return
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = buf["v"]
	arrays[Mesh.ARRAY_NORMAL] = buf["n"]
	arrays[Mesh.ARRAY_COLOR] = buf["c"]
	arrays[Mesh.ARRAY_INDEX] = buf["i"]
	var mesh: ArrayMesh = ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = mesh_name
	mi.mesh = mesh
	mi.material_override = material
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
