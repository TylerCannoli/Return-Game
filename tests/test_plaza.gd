extends GdUnitTestSuite
## The Plaza (docs/specs/23a-plaza.md): PlazaGuard's hold / approach / scripted-target modes and
## the generated level's mission wiring.

const GRUNT_SCENE: PackedScene = preload("res://scenes/enemies/grunt.tscn")
const GUARD_SCRIPT: Script = preload("res://scripts/plaza/plaza_guard.gd")
const LEVEL: PackedScene = preload("res://scenes/levels/plaza_level.tscn")


func _guard(pos: Vector3) -> PlazaGuard:
	var g: Grunt = GRUNT_SCENE.instantiate()
	g.set_script(GUARD_SCRIPT)
	var pg: PlazaGuard = g as PlazaGuard
	pg.neutral = true
	add_child(pg)
	auto_free(pg)
	pg.global_position = pos
	return pg


func _floor() -> void:
	var body: StaticBody3D = StaticBody3D.new()
	var shape: CollisionShape3D = CollisionShape3D.new()
	var box: BoxShape3D = BoxShape3D.new()
	box.size = Vector3(40, 1, 40)
	shape.shape = box
	body.add_child(shape)
	body.position = Vector3(0, -0.5, 0)
	add_child(body)
	auto_free(body)


func _physics(n: int) -> void:
	for i: int in n:
		await get_tree().physics_frame


func test_raised_guard_holds_and_stays_neutral() -> void:
	_floor()
	var g: PlazaGuard = _guard(Vector3(0, 0, 0))
	await _physics(2)
	g.raise()
	await _physics(20)
	assert_bool(g.raised).is_true()
	assert_bool(g.is_neutral()).is_true()
	assert_bool(g.is_in_group("neutrals")).is_true()
	assert_bool(g.is_in_group("enemies")).is_false()
	assert_float(Vector2(g.global_position.x, g.global_position.z).length()).is_less(0.05)


func test_raised_guard_turns_hostile_on_alert() -> void:
	var g: PlazaGuard = _guard(Vector3(0, 0, 0))
	await _physics(2)
	g.raise()
	g.alert()
	assert_bool(g.raised).is_false()
	assert_bool(g.is_neutral()).is_false()
	assert_bool(g.is_in_group("enemies")).is_true()


func test_approach_walks_to_the_point() -> void:
	_floor()
	var g: PlazaGuard = _guard(Vector3(0, 0, 0))
	await _physics(2)
	g.approach(Vector3(0, 0, -3))
	assert_float(g.approach_left()).is_greater(2.5)
	await _physics(240)
	assert_float(g.approach_left()).is_less(0.5)
	assert_bool(g.is_neutral()).is_true()


func test_make_target_is_executable_without_waking() -> void:
	var g: PlazaGuard = _guard(Vector3(0, 0, 0))
	await _physics(2)
	g.make_target()
	assert_bool(g.is_in_group("enemies")).is_true()
	assert_bool(g.is_executable()).is_true()
	assert_bool(g.is_alert()).is_false()


func test_level_mission_wiring() -> void:
	var level: Node = LEVEL.instantiate()
	auto_free(level)
	var dir: Node = level.find_child("Director", true, false)
	assert_object(dir).is_not_null()
	var steps: int = 0
	for c: Node in dir.get_children():
		if c is MissionStep:
			steps += 1
	assert_int(steps).is_equal(4)
	for n: String in ["Dez", "CheckpointWall", "PlazaCommotion", "CheckpointSquad", "SquareEncounter",
			"StepsSquad", "EntranceEncounter", "ForecourtCrowd", "SquareCrowd", "WpDoors"]:
		assert_object(level.find_child(n, true, false)).override_failure_message("missing " + n).is_not_null()
	var dez: Node = level.find_child("Dez", true, false)
	assert_bool(dez is PlazaGuard).is_true()
	assert_array((dez as Grunt).accessories).not_contains(["Helmet", "ChestPlate"])
	# One group per area out of doors (DECISIONS #31): every door encounter is a single wave.
	for n: String in ["SquareEncounter", "EntranceEncounter"]:
		var enc: WaveSpawner = level.find_child(n, true, false) as WaveSpawner
		assert_int(enc.waves.size()).is_equal(1)
		var doors: int = 0
		for c: Node in enc.get_children():
			if c is SpawnDoor:
				doors += 1
		assert_int(doors).is_greater_equal(enc.waves[0])
	# The checkpoint and the hotel doors are inside the commotion's bounds.
	var com: Commotion = level.find_child("PlazaCommotion", true, false) as Commotion
	assert_bool(com.bounds.has_point(Vector3(0, 1, -22))).is_true()
	assert_bool(com.bounds.has_point(Vector3(-34, 1, -106))).is_true()
