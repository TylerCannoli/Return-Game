extends GdUnitTestSuite
## StaticBatcher merges NeonBox visuals per cell. See docs/specs/08-district-DRAFT.md.

const BOX_SCENE: PackedScene = preload("res://scenes/world/neon_box.tscn")


func _make_room(positions: Array[Vector3]) -> Node3D:
	var root: Node3D = auto_free(Node3D.new())
	add_child(root)
	for p: Vector3 in positions:
		var b: NeonBox = BOX_SCENE.instantiate()
		b.position = p
		root.add_child(b)
	return root


func test_batches_boxes_into_cells_and_hides_originals() -> void:
	var root: Node3D = _make_room([Vector3(1, 0, 1), Vector3(3, 0, 2), Vector3(40, 0, 1)])
	var batcher: StaticBatcher = StaticBatcher.new()
	batcher.enabled = false
	root.add_child(batcher)
	batcher.batch()
	assert_int(batcher.batched_box_count).is_equal(3)
	assert_int(batcher.cell_count).is_equal(2)  # two 25 m cells
	assert_int(batcher.get_child_count()).is_equal(4)  # faces + lines per cell
	for c: Node in root.get_children():
		if c is NeonBox:
			assert_bool((c as NeonBox).get_lines_instance().visible).is_false()


func test_merged_meshes_contain_all_vertices() -> void:
	# Regression: packed arrays are value types; appending through a Dictionary
	# lookup silently dropped every vertex.
	var root: Node3D = _make_room([Vector3.ZERO, Vector3(2, 0, 0)])
	var batcher: StaticBatcher = StaticBatcher.new()
	batcher.enabled = false
	root.add_child(batcher)
	batcher.batch()
	var total: int = 0
	for c: Node in batcher.get_children():
		total += _vertex_count((c as MeshInstance3D).mesh)
	var box: NeonBox = root.get_child(0)
	var per_box: int = _vertex_count(box.get_faces_instance().mesh) \
			+ _vertex_count(box.get_lines_instance().mesh)
	assert_int(total).is_equal(per_box * 2)


func test_excluded_group_is_left_alone() -> void:
	var root: Node3D = _make_room([Vector3.ZERO, Vector3(2, 0, 0)])
	(root.get_child(1) as NeonBox).add_to_group(&"dynamic")
	var batcher: StaticBatcher = StaticBatcher.new()
	batcher.enabled = false
	root.add_child(batcher)
	batcher.batch()
	assert_int(batcher.batched_box_count).is_equal(1)
	assert_bool((root.get_child(1) as NeonBox).get_lines_instance().visible).is_true()


func _add_prop(root: Node3D, prop_name: String, pos: Vector3, color: Color) -> NeonProp:
	var p: NeonProp = NeonProp.new()
	p.prop = prop_name
	p.line_color = color
	p.position = pos
	root.add_child(p)
	return p


func _prop_multimeshes(batcher: StaticBatcher) -> Array[MultiMeshInstance3D]:
	var out: Array[MultiMeshInstance3D] = []
	for c: Node in batcher.get_children():
		if c is MultiMeshInstance3D and String(c.name).contains("_Prop_"):
			out.append(c)
	return out


func test_props_batch_into_multimeshes_per_cell_and_prop() -> void:
	var root: Node3D = _make_room([])
	var red: Color = Color(1, 0.1, 0.1)
	var blue: Color = Color(0.1, 0.3, 1)
	var a: NeonProp = _add_prop(root, "bench", Vector3(1, 0, 1), red)
	_add_prop(root, "bench", Vector3(4, 0, 2), blue)
	_add_prop(root, "street_bin", Vector3(2, 0, 5), red)
	_add_prop(root, "bench", Vector3(40, 0, 1), red)  # another cell
	var batcher: StaticBatcher = StaticBatcher.new()
	batcher.enabled = false
	root.add_child(batcher)
	batcher.batch()
	assert_int(batcher.batched_prop_count).is_equal(4)
	# (cell 0: bench, bin) + (cell 1: bench), faces + lines each.
	assert_int(batcher.prop_multimesh_count).is_equal(6)
	assert_bool(a.get_lines_instance().visible).is_false()
	assert_bool(a.get_faces_instance().visible).is_false()
	# Collision is kept on the prop.
	var shapes: int = 0
	for c: Node in a.get_children(true):
		if c is CollisionShape3D:
			shapes += 1
	assert_int(shapes).is_greater(0)
	var instances: int = 0
	for mmi: MultiMeshInstance3D in _prop_multimeshes(batcher):
		instances += mmi.multimesh.instance_count
		assert_bool(mmi.multimesh.use_colors).is_true()
		assert_int((mmi.get_meta(&"instance_colors") as PackedColorArray).size()).is_equal(mmi.multimesh.instance_count)
	assert_int(instances).is_equal(8)


func test_prop_colours_are_kept_per_instance() -> void:
	var root: Node3D = _make_room([])
	var red: Color = Color(1, 0.1, 0.1)
	var blue: Color = Color(0.1, 0.3, 1)
	_add_prop(root, "bench", Vector3(1, 0, 1), red)
	_add_prop(root, "bench", Vector3(4, 0, 2), blue)
	var batcher: StaticBatcher = StaticBatcher.new()
	batcher.enabled = false
	root.add_child(batcher)
	batcher.batch()
	var seen: Array = []
	for mmi: MultiMeshInstance3D in _prop_multimeshes(batcher):
		assert_int(mmi.multimesh.instance_count).is_equal(2)
		var cols: PackedColorArray = mmi.get_meta(&"instance_colors")
		for i: int in 2:
			var c: Color = cols[i]
			seen.append(Color(c.r, c.g, c.b))
	assert_bool(_has_near(seen, red.srgb_to_linear())).is_true()
	assert_bool(_has_near(seen, blue.srgb_to_linear())).is_true()


func test_split_glow_gets_its_own_multimesh_and_colour() -> void:
	var root: Node3D = _make_room([])
	var p: NeonProp = NeonProp.new()
	p.prop = "lamp_post"
	p.line_color = Color(1, 0.8, 0.3)
	p.glow_color = Color(0.2, 1, 1)
	root.add_child(p)
	var batcher: StaticBatcher = StaticBatcher.new()
	batcher.enabled = false
	root.add_child(batcher)
	batcher.batch()
	assert_int(batcher.prop_multimesh_count).is_equal(3)  # faces, lines, glow
	var glow_found: bool = false
	for mmi: MultiMeshInstance3D in _prop_multimeshes(batcher):
		var c: Color = (mmi.get_meta(&"instance_colors") as PackedColorArray)[0]
		if _has_near([Color(c.r, c.g, c.b)], Color(0.2, 1, 1).srgb_to_linear()):
			glow_found = true
	assert_bool(glow_found).is_true()
	assert_bool(p.get_glow_instance().visible).is_false()


func test_excluded_props_and_their_children_are_untouched() -> void:
	var root: Node3D = _make_room([])
	var moving: NeonProp = _add_prop(root, "bench", Vector3.ZERO, Color.RED)
	moving.add_to_group(&"dynamic")
	var carrier: Node3D = Node3D.new()
	carrier.add_to_group(&"dynamic")
	root.add_child(carrier)
	var riding: NeonProp = _add_prop(carrier, "street_bin", Vector3(1, 0, 0), Color.RED)
	_add_prop(root, "bench", Vector3(3, 0, 0), Color.RED)
	var batcher: StaticBatcher = StaticBatcher.new()
	batcher.enabled = false
	root.add_child(batcher)
	batcher.batch()
	assert_int(batcher.batched_prop_count).is_equal(1)
	assert_bool(moving.get_lines_instance().visible).is_true()
	assert_bool(riding.get_lines_instance().visible).is_true()


func test_small_props_get_a_visibility_range() -> void:
	var root: Node3D = _make_room([])
	_add_prop(root, "street_bin", Vector3.ZERO, Color.RED)  # ~1 m: small
	_add_prop(root, "market_stall", Vector3(3, 0, 0), Color.RED)  # 3.5 m: medium
	var batcher: StaticBatcher = StaticBatcher.new()
	batcher.enabled = false
	batcher.small_prop_range = 70.0
	batcher.prop_range = 120.0
	root.add_child(batcher)
	batcher.batch()
	for mmi: MultiMeshInstance3D in _prop_multimeshes(batcher):
		var expected: float = 70.0 if String(mmi.name).contains("street_bin") else 120.0
		assert_float(mmi.visibility_range_end).is_equal(expected)


## MultiMesh colours are stored at reduced precision.
func _has_near(colors: Array, want: Color) -> bool:
	for c: Color in colors:
		if absf(c.r - want.r) < 0.01 and absf(c.g - want.g) < 0.01 and absf(c.b - want.b) < 0.01:
			return true
	return false


func _vertex_count(mesh: Mesh) -> int:
	var n: int = 0
	for i: int in mesh.get_surface_count():
		n += (mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
	return n
