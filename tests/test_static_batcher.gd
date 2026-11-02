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


func _vertex_count(mesh: Mesh) -> int:
	var n: int = 0
	for i: int in mesh.get_surface_count():
		n += (mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
	return n
