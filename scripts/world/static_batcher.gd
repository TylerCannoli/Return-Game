class_name StaticBatcher
extends Node3D
## Merges the visuals of every NeonBox under [member target] into a few meshes
## per spatial cell (faces + lines), with colours baked into vertex colours.
## KitBuilding facade pieces go into per-cell MultiMeshes (one per piece type,
## colours in the instance colour/custom data, neon_kit_baked) that hide past
## [member kit_range]; the plain batched box stays as the far LOD.
## NeonProp nodes (Blender props) share meshes per prop, so they become per-cell
## MultiMeshes too: one per (cell, mesh) for faces, lines and split glow pieces,
## with the line/glow colour in the instance colour (neon_*_baked shaders read
## vertex COLOR x instance colour). Small props hide past [member small_prop_range].
## Collision stays on the original boxes/props. Cuts draw calls by 10-50x.
## Anything in [member exclude_group] is left alone, and so are props below a node
## in that group (moving parents). See docs/specs/08-district.md ("Tech"),
## docs/specs/14-building-kit.md and docs/specs/16-props.md.

const FACE_BAKED: Material = preload("res://assets/materials/neon_face_baked.tres")
const LINE_BAKED: Material = preload("res://assets/materials/neon_line_baked.tres")
## Alpha of line-batch colours = readability tier (ReadabilityGrade, neon_line.gdshaderinc).
const TIER_ARCH: float = 0.0
const TIER_PROP: float = 0.5
const TIER_GLOW: float = 1.0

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
## Props whose longest side (world) is below this count as small clutter...
@export var small_prop_size: float = 2.0
## ...and are hidden beyond this camera distance (0 = never). Fog hides them anyway.
## A prop's own visible_range, when set, wins.
@export var small_prop_range: float = 60.0
## Props below this size (and not small) are hidden beyond [member prop_range];
## bigger ones (cranes, containers stacks...) always draw.
@export var large_prop_size: float = 10.0
@export var prop_range: float = 110.0

var batched_box_count: int = 0
var cell_count: int = 0
var kit_building_count: int = 0
var kit_instance_count: int = 0
var kit_multimesh_count: int = 0
var batched_prop_count: int = 0
var prop_multimesh_count: int = 0

## Source mesh -> copy with white vertex colours (so COLOR = the instance colour).
static var _white_meshes: Dictionary = {}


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
	var props: Array[NeonProp] = []
	var boxes: Array[NeonBox] = _find_boxes(root, props)
	_batch_kit(boxes, inv)
	_batch_props(props, inv)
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
		# Line-batch alpha marks the readability tier (neon_line.gdshaderinc): 0 architecture, 1 glow.
		if box.solid_glow:
			_append(c["lines"], faces_mi.mesh, inv * faces_mi.global_transform, Color(col, TIER_GLOW))
		else:
			_append(c["faces"], faces_mi.mesh, inv * faces_mi.global_transform, Color(col, box.panel_lines))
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


## Per-(cell, mesh) MultiMeshes for every NeonProp; hides the props' visuals.
func _batch_props(props: Array[NeonProp], inv: Transform3D) -> void:
	var buckets: Dictionary = {}  # String -> [mesh, material, range, Array[Transform3D], PackedColorArray]
	for p: NeonProp in props:
		var faces_mi: MeshInstance3D = p.get_faces_instance()
		var lines_mi: MeshInstance3D = p.get_lines_instance()
		if faces_mi == null or lines_mi == null:
			continue
		var gp: Vector3 = p.global_position
		var cell: Vector2i = Vector2i(floori(gp.x / cell_size), floori(gp.z / cell_size))
		var vis: float = p.visible_range
		if vis <= 0.0:
			var world_size: float = p.get_aabb().get_longest_axis_size() * p.global_basis.get_scale().x
			if world_size < small_prop_size:
				vis = small_prop_range
			elif world_size < large_prop_size:
				vis = prop_range
		var col: Color = p.line_color.srgb_to_linear()
		var parts: Array = [
			[faces_mi, FACE_BAKED, Color(col, p.panel_lines)],
			[lines_mi, LINE_BAKED, Color(col, TIER_PROP)],
		]
		var glow_mi: MeshInstance3D = p.get_glow_instance()
		if glow_mi != null:
			parts.append([glow_mi, LINE_BAKED, Color(p.glow_color.srgb_to_linear(), TIER_GLOW)])
		for part: Array in parts:
			var mi: MeshInstance3D = part[0]
			if mi.mesh == null:
				continue
			var key: String = "%d_%d|%d|%d|%.1f" % [cell.x, cell.y, mi.mesh.get_instance_id(),
					(part[1] as Material).get_instance_id(), vis]
			if not buckets.has(key):
				var xs: Array[Transform3D] = []
				buckets[key] = [mi.mesh, part[1], vis, xs, PackedColorArray(), cell, p.prop]
			var b: Array = buckets[key]
			(b[3] as Array).append(inv * mi.global_transform)
			var cs: PackedColorArray = b[4]
			cs.append(part[2])
			b[4] = cs
		p.set_visuals_visible(false)
		batched_prop_count += 1
	for key: String in buckets:
		var b: Array = buckets[key]
		var xforms: Array[Transform3D] = b[3]
		var colors: PackedColorArray = b[4]
		var mm: MultiMesh = MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.mesh = _white_mesh(b[0])
		mm.instance_count = xforms.size()
		for i: int in xforms.size():
			mm.set_instance_transform(i, xforms[i])
			mm.set_instance_color(i, colors[i])
		var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
		var cell: Vector2i = b[5]
		mmi.name = "Cell%d_%d_Prop_%s_%d" % [cell.x, cell.y, b[6], prop_multimesh_count]
		mmi.multimesh = mm
		mmi.material_override = b[1]
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mmi.visibility_range_end = b[2]
		# Kept for tests/debugging: the dummy renderer (headless) does not store instance data.
		mmi.set_meta(&"instance_colors", colors)
		add_child(mmi)
		prop_multimesh_count += 1


## A copy of [param mesh] with white vertex colours (cached per source mesh).
static func _white_mesh(mesh: Mesh) -> Mesh:
	if _white_meshes.has(mesh):
		return _white_meshes[mesh]
	var out: ArrayMesh = ArrayMesh.new()
	for s: int in mesh.get_surface_count():
		var arrays: Array = mesh.surface_get_arrays(s)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var cols: PackedColorArray = PackedColorArray()
		cols.resize(verts.size())
		cols.fill(Color.WHITE)
		arrays[Mesh.ARRAY_COLOR] = cols
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	_white_meshes[mesh] = out
	return out


## NeonBoxes to batch; NeonProps go into [param props]. Nodes in the exclude group
## are skipped; props below an excluded node too (they may move with it).
func _find_boxes(root: Node, props: Array[NeonProp] = []) -> Array[NeonBox]:
	var out: Array[NeonBox] = []
	var stack: Array = [[root, false]]
	while not stack.is_empty():
		var item: Array = stack.pop_back()
		var n: Node = item[0]
		var excluded: bool = n.is_in_group(exclude_group)
		var under: bool = item[1] or excluded
		for c: Node in n.get_children():
			stack.append([c, under])
		if n is NeonBox and not excluded:
			out.append(n)
		elif n is NeonProp and not under:
			props.append(n)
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
