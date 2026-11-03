extends GdUnitTestSuite
## The Alley's systems (docs/specs/21-alley.md): claw executions, the slow shatter,
## weapon pickups (Arsenal.give), melee thugs and unaware idlers.

const ARSENAL_SCENE: PackedScene = preload("res://scenes/player/arsenal.tscn")
const PISTOL_SCENE: PackedScene = preload("res://scenes/player/pistol.tscn")
const GRUNT_SCENE: PackedScene = preload("res://scenes/enemies/grunt.tscn")


func _arsenal(loadout: Array[String]) -> Arsenal:
	var cam: Camera3D = Camera3D.new()
	add_child(cam)
	auto_free(cam)
	var a: Arsenal = ARSENAL_SCENE.instantiate()
	a.loadout = loadout
	a.process_mode = Node.PROCESS_MODE_DISABLED
	cam.add_child(a)
	return a


func _grunt(pos: Vector3, variant: String = "grunt", kind: String = "gun", unaware: bool = false) -> Grunt:
	var g: Grunt = GRUNT_SCENE.instantiate()
	g.variant = variant
	g.weapon_kind = kind
	g.unaware = unaware
	add_child(g)
	auto_free(g)
	g.global_position = pos
	return g


func _physics() -> void:
	await get_tree().physics_frame
	await get_tree().physics_frame


func test_give_adds_a_spare_weapon_mid_level() -> void:
	var a: Arsenal = _arsenal([])
	assert_int(a.weapons.size()).is_equal(0)
	assert_object(a.current_weapon()).is_null()
	assert_bool(a.give("pistol", false)).is_true()
	assert_bool(a.has_weapon("pistol")).is_true()
	assert_object(a.current_weapon()).is_not_null()
	assert_bool(a.give("rocket_launcher")).is_false()


func test_execution_target_needs_no_armour_and_reach() -> void:
	var a: Arsenal = _arsenal([])
	var plain: Grunt = _grunt(Vector3(0.0, -1.6, -2.0))
	await _physics()
	assert_object(a.find_execution_target()).is_same(plain)
	plain.queue_free()
	var armored: Grunt = _grunt(Vector3(0.0, -1.6, -2.0), "armored")
	var far: Grunt = _grunt(Vector3(0.0, -1.6, -6.0))
	await _physics()
	var blocked: Array = []
	assert_object(a.find_execution_target(blocked)).is_null()
	assert_array(blocked).contains([armored])
	armored.queue_free()
	far.queue_free()


func test_impaled_grunt_freezes_then_dies_slowly() -> void:
	var g: Grunt = _grunt(Vector3(0, 0, -3))
	await _physics()
	assert_bool(g.is_executable()).is_true()
	g.impale(Vector3.ZERO)
	assert_bool(g.is_executable()).is_false()
	g.finish_execution(g.global_position + Vector3.UP * 1.2, Vector3.FORWARD)
	assert_bool(g.is_dead()).is_true()
	var shatters: Array = find_children("*", "Shatter", true, false)
	assert_int(shatters.size()).is_greater(0)
	for s: Node in shatters:
		s.queue_free()


func test_slow_shatter_cracks_outward_from_the_wound() -> void:
	var root: Node3D = Node3D.new()
	add_child(root)
	auto_free(root)
	var faces: MeshInstance3D = MeshInstance3D.new()
	faces.name = "Faces"
	var box: BoxMesh = BoxMesh.new()
	box.size = Vector3(0.6, 1.8, 0.4)
	box.subdivide_height = 8
	faces.mesh = box
	root.add_child(faces)
	var wound: Vector3 = Vector3(0, 0.6, 0.2)
	var s: Shatter = Shatter.spawn_slow(self, root, Color.ORANGE, wound, Vector3.FORWARD, 1.0)
	assert_int(s.shard_count()).is_greater(20)
	# Near facets let go before far ones (on average), and all of them within ~1.3 s.
	var near: Array[float] = []
	var far: Array[float] = []
	for i: int in s.shard_count():
		var d: float = s._pos[i].distance_to(wound)
		(near if d < 0.4 else far).append(s._release[i])
	assert_float(_mean(near)).is_less(_mean(far))
	assert_float(s.release_span()).is_less(1.35)
	s.queue_free()


func test_melee_thug_has_no_gun_and_swings_close() -> void:
	var g: Grunt = _grunt(Vector3(0, 0, -3), "grunt", "pipe")
	await _physics()
	assert_bool(g.is_melee()).is_true()
	assert_float(g.move_speed).is_greater(3.2)


func test_unaware_grunt_wakes_on_noise() -> void:
	var g: Grunt = _grunt(Vector3(0, 0, -3), "grunt", "pipe", true)
	await _physics()
	assert_bool(g.is_alert()).is_false()
	GameEvents.noise_made.emit(Vector3(0, 0, 5), 18.0)
	assert_bool(g.is_alert()).is_true()


func _mean(xs: Array[float]) -> float:
	var t: float = 0.0
	for x: float in xs:
		t += x
	return t / maxf(xs.size(), 1)
