extends GdUnitTestSuite
## NeonProp: Blender prop library loading, caching, glow split, collision.
## See docs/specs/16-props.md.

const HANGING: Array[String] = ["lantern", "pendant_lamp", "string_lights", "cable_tray", "swing_seat",
	"tunnel_light", "linear_pendant", "chandelier"]
## Wall-mounted alley props: origin on the wall (Godot +Z side), not at the base (spec 21).
const WALL: Array[String] = ["ac_unit", "fire_escape", "neon_sign_vertical", "neon_sign_box", "wall_lamp",
	"laundry_line"]
## Props with a long overhang (origin at the pole, not the footprint centre).
const OVERHANG: Array[String] = ["traffic_light", "stanchion"]


func _make(prop_name: String, setup: Callable = Callable()) -> NeonProp:
	var p: NeonProp = auto_free(NeonProp.new())
	p.prop = prop_name
	if setup.is_valid():
		setup.call(p)
	add_child(p)
	return p


func _shape_count(p: Node) -> int:
	var n: int = 0
	for c: Node in p.get_children(true):
		if c is CollisionShape3D:
			n += 1
	return n


func test_every_manifest_prop_loads_with_sane_bounds() -> void:
	var entries: Array = PropGallery.read_manifest()
	assert_int(entries.size()).is_greater_equal(45)
	for entry: Dictionary in entries:
		var name: String = entry["name"]
		var p: NeonProp = _make(name)
		assert_object(p.get_faces_instance()).override_failure_message(name + ": no faces").is_not_null()
		assert_object(p.get_lines_instance()).override_failure_message(name + ": no lines").is_not_null()
		assert_int(p.get_lines_instance().mesh.get_surface_count()).override_failure_message(name + ": empty lines").is_equal(1)
		var box: AABB = p.get_aabb()
		assert_float(box.get_longest_axis_size()).override_failure_message(name + " too big").is_less(25.0)
		if name in HANGING:
			assert_float(box.end.y).override_failure_message(name + ": hang point should be the top").is_between(-0.05, 0.1)
		elif name in WALL:
			# Everything sticks out from the wall at z = 0 toward -Z.
			assert_float(box.end.z).override_failure_message(name + ": wall should be at z = 0").is_between(-0.05, 0.1)
		elif name in OVERHANG:
			assert_float(box.position.y).override_failure_message(name + ": origin should be at the base").is_between(-0.05, 0.05)
		else:
			assert_float(box.position.y).override_failure_message(name + ": origin should be at the base").is_between(-0.05, 0.05)
			# Centred on the origin in the floor plane (within a third of the footprint).
			var c: Vector3 = box.get_center()
			assert_float(absf(c.x)).override_failure_message(name + " off-centre x").is_less(box.size.x * 0.34 + 0.05)
			assert_float(absf(c.z)).override_failure_message(name + " off-centre z").is_less(box.size.z * 0.34 + 0.05)


func test_instances_share_cached_meshes() -> void:
	var a: NeonProp = _make("bench")
	var b: NeonProp = _make("bench", func(p: NeonProp) -> void: p.line_color = Color.RED)
	assert_object(a.get_faces_instance().mesh).is_same(b.get_faces_instance().mesh)
	assert_object(a.get_lines_instance().mesh).is_same(b.get_lines_instance().mesh)


func test_glow_is_merged_by_default_and_split_on_request() -> void:
	var merged: NeonProp = _make("lamp_post")
	assert_object(merged.get_glow_instance()).is_null()
	var split: NeonProp = _make("lamp_post", func(p: NeonProp) -> void: p.glow_color = Color(1, 0.8, 0.3))
	assert_object(split.get_glow_instance()).is_not_null()
	var merged_tris: int = merged.get_lines_instance().mesh.surface_get_array_len(0)
	var split_tris: int = split.get_lines_instance().mesh.surface_get_array_len(0)
	assert_int(merged_tris).is_greater(split_tris)
	assert_object(split.get_glow_instance().get_instance_shader_parameter("line_color")).is_equal(Color(1, 0.8, 0.3))


func test_collision_from_col_pieces() -> void:
	assert_int(_shape_count(_make("bench"))).is_equal(2)
	assert_int(_shape_count(_make("bench", func(p: NeonProp) -> void: p.collide = false))).is_equal(0)
	assert_int(_shape_count(_make("lantern"))).is_equal(0)  # NoCollision marker


func test_unknown_prop_is_empty_not_a_crash() -> void:
	var p: NeonProp = _make("no_such_prop")
	assert_object(p.get_faces_instance()).is_null()
	assert_int(_shape_count(p)).is_equal(0)


func test_batcher_contract_fields() -> void:
	var p: NeonProp = _make("sofa")
	assert_bool(p.solid_glow).is_false()
	assert_float(p.panel_lines).is_equal(0.0)
	p.set_visuals_visible(false)
	assert_bool(p.get_faces_instance().visible).is_false()
	assert_bool(p.get_lines_instance().visible).is_false()


func test_tree_scales_to_height_and_keeps_line_width() -> void:
	var t: NeonTree = auto_free(NeonTree.new())
	t.species = "pine"
	t.height = 7.0
	add_child(t)
	assert_str(t.prop).is_equal("tree_pine")
	assert_float(t.get_aabb().size.y * t.scale.x).is_equal_approx(7.0, 0.01)
	assert_int(_shape_count(t)).is_equal(1)


func test_swing_builds_seat_and_swings() -> void:
	var s: Swing = auto_free(Swing.new())
	add_child(s)
	assert_object(s.seat_marker).is_not_null()
	assert_float(s.seat_marker.position.y).is_equal_approx(-Swing.CHAIN_LENGTH + 0.03, 0.001)
	s.set("_vel", 2.0)
	s._physics_process(0.1)
	assert_float((s.get_node("Pivot") as Node3D).rotation.x).is_not_equal(0.0)
