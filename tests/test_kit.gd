extends GdUnitTestSuite
## Building kit: KitLibrary meshes, KitBuilding layout, StaticBatcher kit batching.
## See docs/specs/14-building-kit.md.

const ROOF_PIECES: Array[StringName] = [&"WaterTank", &"Antenna", &"RoofAC"]


func _make(style: KitBuilding.Style, size: Vector3, seed_value: int = 7, faces: int = 15) -> KitBuilding:
	var kb: KitBuilding = auto_free(KitBuilding.new())
	kb.size = size
	kb.kit_style = style
	kb.kit_seed = seed_value
	kb.kit_faces = faces
	return kb


func _signature(list: Array[KitBuilding.Placement]) -> PackedStringArray:
	var out: PackedStringArray = PackedStringArray()
	for p: KitBuilding.Placement in list:
		out.append("%s@%s" % [p.piece, p.xform.origin.snapped(Vector3.ONE * 0.001)])
	return out


func test_library_has_every_placed_piece() -> void:
	for style: int in KitBuilding.Style.values():
		var kb: KitBuilding = _make(style, Vector3(14, 20, 10))
		for p: KitBuilding.Placement in kb.get_kit_placements():
			assert_bool(KitLibrary.has_piece(p.piece)).override_failure_message("missing piece %s" % p.piece).is_true()


func test_line_ribbons_are_four_verts_each() -> void:
	for piece: StringName in [&"Ledge", &"WinPlain", &"Balcony"]:
		var arrays: Array = KitLibrary.get_mesh(piece).surface_get_arrays(0)
		var cols: PackedColorArray = arrays[Mesh.ARRAY_COLOR]
		var line_verts: int = 0
		for c: Color in cols:
			if c.r > 0.5:
				line_verts += 1
		assert_int(KitLibrary.line_count(piece)).is_greater(0)
		assert_int(line_verts).is_equal(KitLibrary.line_count(piece) * 4)


func test_ledge_strip_prunes_its_wall_plane_edges() -> void:
	# A box strip has 12 edges. The 4 on the wall plane (z = 0) are pruned; the 4
	# depth edges are 0.22 m (over the short-edge limit), so 8 remain.
	assert_int(KitLibrary.line_count(&"Ledge")).is_equal(8)


func test_layout_is_deterministic_per_seed() -> void:
	var a: KitBuilding = _make(KitBuilding.Style.TENEMENT, Vector3(12, 18, 8), 42)
	var b: KitBuilding = _make(KitBuilding.Style.TENEMENT, Vector3(12, 18, 8), 42)
	var c: KitBuilding = _make(KitBuilding.Style.TENEMENT, Vector3(12, 18, 8), 43)
	assert_array(_signature(a.get_kit_placements())).is_equal(_signature(b.get_kit_placements()))
	assert_bool(_signature(a.get_kit_placements()) == _signature(c.get_kit_placements())).is_false()


func test_bay_and_floor_grid() -> void:
	assert_array(Array(KitBuilding.bay_centres(12.0))).is_equal([-4.0, -2.0, 0.0, 2.0, 4.0])
	assert_int(KitBuilding.bay_centres(2.4).size()).is_equal(0)
	assert_int(KitBuilding.floors(18.0)).is_equal(6)
	assert_int(KitBuilding.floors(2.5)).is_equal(0)


func test_pieces_stay_on_the_facade() -> void:
	for style: int in KitBuilding.Style.values():
		for seed_value: int in [1, 2, 3]:
			var kb: KitBuilding = _make(style, Vector3(13, 17, 9), seed_value)
			var h: Vector3 = kb.size * 0.5
			for p: KitBuilding.Placement in kb.get_kit_placements():
				var box: AABB = p.xform * KitLibrary.get_mesh(p.piece).get_aabb()
				var msg: String = "style %d piece %s at %s" % [style, p.piece, box]
				if ROOF_PIECES.has(p.piece):
					assert_float(box.position.y).override_failure_message(msg).is_greater_equal(kb.size.y - 0.05)
					assert_bool(absf(p.xform.origin.x) <= h.x and absf(p.xform.origin.z) <= h.z) \
							.override_failure_message(msg).is_true()
					continue
				# Facade pieces: within 1.5 m of the walls, no higher than the parapet.
				assert_float(box.end.y).override_failure_message(msg).is_less_equal(kb.size.y + 1.0)
				assert_float(box.position.y).override_failure_message(msg).is_greater_equal(-2.5)
				assert_bool(absf(box.get_center().x) <= h.x + 1.5 and absf(box.get_center().z) <= h.z + 1.5) \
						.override_failure_message(msg).is_true()
				# Never past a corner along the face.
				var along: float = absf(p.xform.origin.x) if absf(absf(p.xform.origin.z) - h.z) < 0.01 \
						else absf(p.xform.origin.z)
				var limit: float = (h.x if absf(absf(p.xform.origin.z) - h.z) < 0.01 else h.z)
				assert_float(along).override_failure_message(msg).is_less_equal(limit + 0.01)


func test_face_mask_is_respected() -> void:
	var kb: KitBuilding = _make(KitBuilding.Style.SHOP, Vector3(10, 12, 8), 5, KitBuilding.FACE_POS_Z)
	kb.kit_roof = false
	var list: Array[KitBuilding.Placement] = kb.get_kit_placements()
	assert_int(list.size()).is_greater(10)
	for p: KitBuilding.Placement in list:
		assert_float(p.xform.origin.z).is_equal_approx(4.0, 0.001)
		assert_float(p.xform.basis.z.z).is_equal_approx(1.0, 0.001)  # facing out of +Z


func test_kit_clear_keeps_a_doorway_free() -> void:
	var kb: KitBuilding = _make(KitBuilding.Style.WAREHOUSE, Vector3(16, 9, 12), 3, KitBuilding.FACE_POS_Z)
	kb.kit_roof = false
	kb.kit_clear = Vector3(-2.8, 2.8, 5.6)
	for p: KitBuilding.Placement in kb.get_kit_placements():
		if p.xform.origin.y < 5.6 and p.xform.basis.x.length() < 1.01:
			assert_float(absf(p.xform.origin.x)).override_failure_message(String(p.piece)).is_greater_equal(2.8)


func test_batcher_merges_kit_buildings_into_cell_multimeshes() -> void:
	var root: Node3D = auto_free(Node3D.new())
	add_child(root)
	for x: float in [0.0, 14.0, 60.0]:
		var kb: KitBuilding = KitBuilding.new()
		kb.size = Vector3(10, 12, 8)
		kb.kit_seed = int(x)
		kb.position = Vector3(x, 0, 0)
		root.add_child(kb)
	var batcher: StaticBatcher = StaticBatcher.new()
	batcher.enabled = false
	root.add_child(batcher)
	batcher.batch()
	assert_int(batcher.batched_box_count).is_equal(3)
	assert_int(batcher.kit_building_count).is_equal(3)
	assert_int(batcher.kit_multimesh_count).is_greater(0)
	var instances: int = 0
	for c: Node in batcher.get_children():
		if c is MultiMeshInstance3D:
			var mmi: MultiMeshInstance3D = c
			instances += mmi.multimesh.instance_count
			assert_float(mmi.visibility_range_end).is_equal(batcher.kit_range)
	assert_int(instances).is_equal(batcher.kit_instance_count)
	for c: Node in root.get_children():
		if c is KitBuilding:
			assert_bool((c as KitBuilding).kit_batched).is_true()
	# Buildings never draw their own pieces once batched.
	await get_tree().process_frame
	await get_tree().process_frame
	for c: Node in root.get_children():
		if c is KitBuilding:
			for k: Node in c.get_children(true):
				assert_bool(k.name.begins_with(KitBuilding.KIT_PREFIX)).is_false()


func test_unbatched_building_draws_its_own_pieces() -> void:
	var kb: KitBuilding = KitBuilding.new()
	kb.size = Vector3(10, 12, 8)
	add_child(kb)
	await get_tree().process_frame
	await get_tree().process_frame
	var own: int = 0
	for k: Node in kb.get_children(true):
		if k.name.begins_with(KitBuilding.KIT_PREFIX):
			own += 1
	assert_int(own).is_greater(0)
	kb.free()
