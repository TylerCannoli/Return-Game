extends GdUnitTestSuite
## Shoot-off armour, enemy tiers and the spawner's tier pick.
## See docs/specs/13-gear-armour.md.

const GRUNT_SCENE: PackedScene = preload("res://scenes/enemies/grunt.tscn")


func _spawn(variant: String) -> Grunt:
	var g: Grunt = GRUNT_SCENE.instantiate()
	g.variant = variant
	add_child(g)
	auto_free(g)  # leftover grunts at the origin get in later tests' rays
	return g


func _piece(g: Grunt, piece: String) -> ArmorPiece:
	for a: ArmorPiece in g.armor_pieces():
		if a.piece == piece:
			return a
	return null


func test_gear_library_loads_every_piece() -> void:
	var names: Array[String] = Outfit.piece_names()
	for p: String in Outfit.SET_HEAVY:
		assert_bool(names.has(p)).override_failure_message("missing " + p).is_true()
	for p: String in ["Cap", "Beanie", "Fedora", "Hood", "Headphones", "Shades", "Visor", "Backpack",
			"Bag", "Scarf", "Collar", "Tie", "Skirt", "Bow"]:
		assert_bool(names.has(p)).override_failure_message("missing " + p).is_true()


func test_tiers_attach_the_right_armour() -> void:
	assert_int(_spawn("grunt").armor_pieces().size()).is_equal(0)
	var armored: Grunt = _spawn("armored")
	assert_int(armored.armor_pieces().size()).is_equal(2)
	assert_object(_piece(armored, "Helmet")).is_not_null()
	assert_object(_piece(armored, "ChestPlate")).is_not_null()
	var heavy: Grunt = _spawn("heavy")
	assert_int(heavy.armor_pieces().size()).is_equal(Outfit.SET_HEAVY.size())
	assert_float(heavy.health).is_equal(120.0)
	assert_float(heavy.move_speed).is_less(3.2)


func test_armour_absorbs_damage_then_breaks() -> void:
	var g: Grunt = _spawn("armored")
	var plate: ArmorPiece = _piece(g, "ChestPlate")
	assert_bool(plate.hit(25.0, Vector3.ZERO, Vector3.FORWARD)).is_false()
	assert_float(g.health).is_equal(60.0)  # the body took nothing
	assert_float(plate.hp).is_equal(20.0)
	assert_bool(plate.is_broken()).is_false()
	assert_bool(plate.hit(25.0, Vector3.ZERO, Vector3.FORWARD)).is_false()
	assert_bool(plate.is_broken()).is_true()
	assert_float(g.health).is_equal(60.0)  # no overflow into the body
	await get_tree().process_frame
	assert_bool(is_instance_valid(plate)).is_false()  # detached and gone
	assert_int(g.armor_pieces().size()).is_equal(1)
	# The body behind it is exposed again.
	var body: Hitbox = g.get_node("BodyHitbox")
	body.hit(25.0, Vector3.ZERO, Vector3.FORWARD)
	assert_float(g.health).is_equal(35.0)


func test_helmet_protects_the_head_once() -> void:
	var g: Grunt = _spawn("armored")
	var helmet: ArmorPiece = _piece(g, "Helmet")
	assert_bool(helmet.is_head).is_false()  # no headshot marker on a helmet hit
	assert_bool(helmet.hit(25.0, Vector3.ZERO, Vector3.FORWARD)).is_false()
	assert_bool(helmet.is_broken()).is_true()
	assert_bool(g.is_dead()).is_false()
	var head: Hitbox = g.get_node("HeadHitbox")
	assert_bool(head.hit(25.0, Vector3.ZERO, Vector3.FORWARD)).is_true()


func test_armour_hit_emits_event() -> void:
	var g: Grunt = _spawn("heavy")
	var events: Node = Engine.get_main_loop().root.get_node("GameEvents")
	var hits: Array = []
	var cb: Callable = func(broke: bool) -> void: hits.append(broke)
	events.armor_hit.connect(cb)
	var helmet: ArmorPiece = _piece(g, "Helmet")  # heavy helmet: 32 hp, two shots
	helmet.hit(25.0, Vector3.ZERO, Vector3.FORWARD)
	helmet.hit(25.0, Vector3.ZERO, Vector3.FORWARD)
	events.armor_hit.disconnect(cb)
	assert_array(hits).is_equal([false, true])


func test_helmet_hit_volume_covers_the_head_hitbox() -> void:
	var g: Grunt = _spawn("armored")
	var helmet: ArmorPiece = _piece(g, "Helmet")
	var shape: CollisionShape3D = helmet.get_child(1) as CollisionShape3D
	var box: BoxShape3D = shape.shape as BoxShape3D
	var aabb: AABB = AABB(helmet.global_position + shape.position - box.size / 2.0, box.size)
	# Head sphere: radius 0.17 at y 1.73 (grunt.tscn) must sit inside the helmet volume.
	assert_bool(aabb.encloses(AABB(Vector3(-0.17, 1.56, -0.17), Vector3(0.34, 0.34, 0.34)))).is_true()


func test_dead_grunt_armour_ignores_hits() -> void:
	var g: Grunt = _spawn("armored")
	var plate: ArmorPiece = _piece(g, "ChestPlate")
	g.take_hit(100.0, Vector3.ZERO, Vector3.FORWARD, false)
	plate.hit(25.0, Vector3.ZERO, Vector3.FORWARD)
	assert_float(plate.hp).is_equal(plate.max_hp)


func test_shatter_includes_armour_facets() -> void:
	var plain: Grunt = _spawn("grunt")
	plain.accessories = []
	var heavy: Grunt = _spawn("heavy")
	var a: int = Shatter.collect_triangles(heavy.get_node("Visual")).size()
	var b: int = Shatter.collect_triangles(plain.get_node("Visual")).size()
	assert_int(a).is_greater(b)


func test_spawner_weighted_pick() -> void:
	var s: WaveSpawner = auto_free(WaveSpawner.new())
	s.variant_weights = {"grunt": 1.0, "armored": 1.0, "heavy": 2.0}
	s.heavy_from_wave = 1
	s.max_heavy_per_wave = 1
	# Wave 0: no heavies, so the draw is grunt/armored 50/50.
	assert_str(s.pick_variant(0, 0, 0.25)).is_equal("grunt")
	assert_str(s.pick_variant(0, 0, 0.75)).is_equal("armored")
	# Wave 1: heavy takes the top half.
	assert_str(s.pick_variant(1, 0, 0.9)).is_equal("heavy")
	# Heavy cap reached: back to grunt/armored.
	assert_str(s.pick_variant(1, 1, 0.9)).is_equal("armored")


func test_random_civilian_never_clashes() -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 7
	for i: int in 200:
		var look: Array[String] = Outfit.random_civilian(rng, i % 5 == 0)
		var used: Dictionary = {}
		for p: String in look:
			for slot: String in Outfit.SLOTS.get(p, []):
				assert_bool(used.has(slot)).is_false()
				used[slot] = true


func _ray(g: Grunt, from: Vector3, to: Vector3) -> Object:
	var q: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(from, to, (1 << 0) | (1 << 3))
	q.collide_with_areas = true
	q.exclude = [g.get_rid()]
	var hit: Dictionary = g.get_world_3d().direct_space_state.intersect_ray(q)
	return hit.get("collider") as Object


func test_shots_from_the_front_hit_the_armour_first() -> void:
	var g: Grunt = _spawn("armored")
	g.set_physics_process(false)
	g.global_position = Vector3(0, 0, 0)  # facing -Z
	await get_tree().physics_frame
	await get_tree().physics_frame
	var chest: Object = _ray(g, Vector3(0, 1.4, -5), Vector3(0, 1.4, 5))
	assert_bool(chest is ArmorPiece and (chest as ArmorPiece).piece == "ChestPlate").is_true()
	var head: Object = _ray(g, Vector3(0, 1.76, -5), Vector3(0, 1.76, 5))
	assert_bool(head is ArmorPiece and (head as ArmorPiece).piece == "Helmet").is_true()
	# No back plate on an armored grunt: a shot from behind hits the body.
	var back: Object = _ray(g, Vector3(0, 1.4, 5), Vector3(0, 1.4, -5))
	assert_bool(back is ArmorPiece).is_false()
	assert_bool(back is Hitbox).is_true()
