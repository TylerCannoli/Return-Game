extends GdUnitTestSuite
## The Zenith Hotel (docs/specs/23b-hotel.md): the generated level's structure (lifts,
## mission steps, encounters, culling rects), Rena's bow, the Plaza beacons and doors.

const LEVEL: PackedScene = preload("res://scenes/levels/hotel_level.tscn")

var _level: Node3D


func before() -> void:
	_level = LEVEL.instantiate() as Node3D


func after() -> void:
	if _level != null:
		_level.free()


func _culls() -> Array[BackdropCull]:
	var out: Array[BackdropCull] = []
	for c: Node in _level.get_children():
		if c is BackdropCull:
			out.append(c)
	return out


func _cull_for(path: String) -> BackdropCull:
	for c: BackdropCull in _culls():
		if String(c.near_backdrop) == "../" + path:
			return c
	return null


func test_lifts_climb_to_the_penthouse() -> void:
	var service: Elevator = _level.get_node("Lifts/ServiceLift") as Elevator
	var glass: Elevator = _level.get_node("Lifts/GlassLift") as Elevator
	var priv: Elevator = _level.get_node("Lifts/PrivateLift") as Elevator
	assert_array(Array(service.floors)).is_equal([0.0, 36.0])
	assert_array(Array(glass.floors)).is_equal([36.0, 84.0])
	assert_array(Array(priv.floors)).is_equal([96.0, 120.0])
	assert_bool(service.locked).is_false()  # behind the staff door
	assert_bool(glass.locked).is_true()
	assert_bool(priv.locked).is_true()
	# Each landing of one lift is the next lift's start or a floor of its own.
	assert_float(priv.floors[1]).is_greater_equal(115.0)


func test_mission_has_ten_steps_with_checkpoints() -> void:
	var dir: MissionDirector = _level.get_node("Mission/Director") as MissionDirector
	var steps: Array[Node] = dir.get_children()
	assert_int(steps.size()).is_equal(10)
	for s: Node in steps:
		var step: MissionStep = s as MissionStep
		assert_object(step.get_node_or_null(step.checkpoint_spawn)).override_failure_message(step.text).is_not_null()
		assert_object(step.get_node_or_null(step.waypoint)).override_failure_message(step.text).is_not_null()
		if not step.condition.is_empty():
			assert_bool(step.get_node(step.condition).has_method("is_done")).is_true()
		if not step.encounter.is_empty():
			assert_object(step.get_node_or_null(step.encounter)).is_not_null()
	# The moment's flag opens the bridge door.
	var find: MissionStep = steps[8] as MissionStep
	assert_str(String((find.get_node(find.condition) as FlagCondition).flag)).is_equal(HotelStory.BOW_FLAG)
	assert_str(find.get_node(find.opens).name).is_equal("DoorBridge")


func test_one_group_per_area_out_of_doors() -> void:
	var expected: Dictionary = {"LobbyEncounter": 7, "GuestEncounter": 9, "AuroraEncounter": 10, "SecurityEncounter": 9}
	var total: int = 0
	for n: String in expected:
		var w: WaveSpawner = _level.get_node("Encounters/" + n) as WaveSpawner
		assert_array(Array(w.waves)).override_failure_message(n).is_equal([expected[n]])
		var doors: int = 0
		for c: Node in w.get_children():
			if c is SpawnDoor:
				doors += 1
		assert_int(doors).override_failure_message(n + " doors").is_greater_equal(5)
		total += int(expected[n])
	var holders: int = 0
	for c: Node in _level.get_node("Encounters/LobbyHolders").get_children():
		if c is Grunt:
			holders += 1
	assert_int(holders).is_equal(6)
	assert_int(total + holders).is_equal(41)


func test_each_fight_is_visible_from_its_trigger() -> void:
	var pairs: Dictionary = {
		"GuestEncounter": "Levels/GuestFloor", "AuroraEncounter": "Levels/Aurora",
		"SecurityEncounter": "Levels/Security", "LobbyEncounter": "Levels/Lobby"}
	for enc: String in pairs:
		var trig: Node3D = _level.get_node("Encounters/%s/Trigger" % enc) as Node3D
		var cull: BackdropCull = _cull_for(pairs[enc])
		assert_object(cull).override_failure_message(pairs[enc]).is_not_null()
		var p: Vector3 = trig.transform.origin + (_level.get_node("Encounters/" + enc) as Node3D).position
		assert_bool(cull.should_show_near(p)).override_failure_message(enc).is_true()


func test_floors_hide_when_far_away() -> void:
	var lobby: BackdropCull = _cull_for("Levels/Lobby")
	var ph: BackdropCull = _cull_for("Levels/Penthouse")
	assert_bool(lobby.should_show_near(Vector3(0, 0, -10))).is_true()
	assert_bool(lobby.should_show_near(Vector3(0, 120, -10))).is_false()
	assert_bool(ph.should_show_near(Vector3(0, 120, -10))).is_true()
	assert_bool(ph.should_show_near(Vector3(0, 120, 3.5))).is_true()  # the sky bay
	assert_bool(ph.should_show_near(Vector3(0, 36, -36))).is_false()
	# The Plaza shows from the lobby and the penthouse, not from the windowless security floor.
	var near: BackdropCull = _cull_for("Outside/Near")
	assert_bool(near.should_show_near(Vector3(0, 0, -10))).is_true()
	assert_bool(near.should_show_near(Vector3(0, 120, 3.5))).is_true()
	assert_bool(near.should_show_near(Vector3(-4, 96, -30))).is_false()


func test_bow_spot_is_on_the_couch_in_the_penthouse() -> void:
	var spot: Node3D = _level.find_child("BowSpot", true, false) as Node3D
	assert_object(spot).is_not_null()
	var p: Vector3 = spot.transform.origin
	assert_float(p.y).is_between(120.2, 120.6)
	assert_bool(_cull_for("Levels/Penthouse").should_show_near(p)).is_true()


func test_locked_doors_close_their_opening() -> void:
	for n: String in ["DoorService", "DoorStairs", "DoorBridge"]:
		var d: Door = _level.get_node("Doors/" + n) as Door
		var l: Node3D = d.get_node("LeafL") as Node3D
		var r: Node3D = d.get_node("LeafR") as Node3D
		var axis: Vector3 = Vector3.BACK if d.axis_z else Vector3.RIGHT
		# Leaves sit at -/+ width/4, each width/2 wide: together they span the doorway.
		assert_float(l.position.dot(axis)).is_equal_approx(-d.width * 0.25, 0.01)
		assert_float(r.position.dot(axis)).is_equal_approx(d.width * 0.25, 0.01)


func test_make_bow_builds_her_yellow_bow() -> void:
	var parent: Node3D = auto_free(Node3D.new())
	add_child(parent)
	var bow: Node3D = HotelStory.make_bow(parent, 2.0)
	assert_object(bow).is_not_null()
	assert_vector(bow.scale).is_equal_approx(Vector3.ONE * 2.0, Vector3.ONE * 0.001)
	var meshes: Array[Node] = bow.find_children("*", "MeshInstance3D", true, false)
	assert_int(meshes.size()).is_greater(0)
	var mi: MeshInstance3D = meshes[0] as MeshInstance3D
	var c: Color = mi.get_instance_shader_parameter("line_color")
	assert_bool(c.r > c.b and c.g > c.b).override_failure_message("bow should be yellow").is_true()
	# Centred on its own bounds.
	assert_float((mi.position + mi.mesh.get_aabb().get_center()).length()).is_less(0.001)


func test_beacon_double_flash_alternates() -> void:
	assert_bool(BeaconBlink.lit(0.02, 0.0)).is_true()
	assert_bool(BeaconBlink.lit(0.13, 0.0)).is_false()
	assert_bool(BeaconBlink.lit(0.2, 0.0)).is_true()
	assert_bool(BeaconBlink.lit(0.02, 0.5)).is_false()
	assert_bool(BeaconBlink.lit(0.52, 0.5)).is_true()
