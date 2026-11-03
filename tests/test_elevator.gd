extends GdUnitTestSuite
## Elevator: moves between floors, carries a body, runs in world time; MissionStep
## condition. See docs/specs/09-prologue-complex.md ("Elevator").


class Rider extends CharacterBody3D:
	func _ready() -> void:
		add_to_group("player")
		collision_layer = 1 << 1
		collision_mask = 1
		var cs: CollisionShape3D = CollisionShape3D.new()
		var cap: CapsuleShape3D = CapsuleShape3D.new()
		cap.radius = 0.35
		cap.height = 1.8
		cs.shape = cap
		cs.position = Vector3(0, 0.9, 0)
		add_child(cs)

	func _physics_process(delta: float) -> void:
		if not is_on_floor():
			velocity.y -= 9.8 * delta
		move_and_slide()


func _box_shape(parent: Node, center: Vector3, size: Vector3) -> CollisionShape3D:
	var cs: CollisionShape3D = CollisionShape3D.new()
	var b: BoxShape3D = BoxShape3D.new()
	b.size = size
	cs.shape = b
	cs.position = center
	parent.add_child(cs)
	return cs


func _make_elevator(top: float = 10.0) -> Elevator:
	var e: Elevator = Elevator.new()
	e.floors = PackedFloat32Array([0.0, top])
	e.speed = 8.0
	e.accel = 6.0
	e.door_time = 0.1
	e.ride_delay = 0.1
	var cab: AnimatableBody3D = AnimatableBody3D.new()
	cab.name = "Cab"
	e.add_child(cab)
	_box_shape(cab, Vector3(0, -0.15, 0), Vector3(5, 0.3, 5))
	var zone: Area3D = Area3D.new()
	zone.name = "RideZone"
	cab.add_child(zone)
	_box_shape(zone, Vector3(0, 1.2, 0), Vector3(4.6, 2.2, 4.6))
	var leaf: Node3D = Node3D.new()
	leaf.name = "DoorL"
	cab.add_child(leaf)
	add_child(e)
	return e


func _wait_arrival(e: Elevator, max_frames: int = 900) -> int:
	var frames: int = 0
	while not e.is_done() and frames < max_frames:
		await get_tree().physics_frame
		frames += 1
	return frames


func test_locked_until_opened_then_rides_to_top() -> void:
	var e: Elevator = auto_free(_make_elevator())
	await get_tree().physics_frame
	e.go_to(1)
	await get_tree().physics_frame
	assert_bool(e.is_moving()).is_false()  # locked
	e.open()
	for i: int in 20:
		await get_tree().physics_frame
	e.go_to(1)
	await _wait_arrival(e)
	assert_bool(e.is_done()).is_true()
	assert_float(e.cab_height()).is_equal_approx(10.0, 0.001)
	assert_float((e.get_node("Cab") as Node3D).position.y).is_equal_approx(10.0, 0.001)
	assert_int(e.floor_index).is_equal(1)


func test_rider_in_cab_starts_ride_and_is_carried() -> void:
	var e: Elevator = auto_free(_make_elevator(12.0))
	var r: Rider = auto_free(Rider.new())
	add_child(r)
	r.global_position = Vector3(0, 0.05, 0)
	e.open_instantly()
	await _wait_arrival(e)
	assert_bool(e.is_done()).is_true()
	for i: int in 10:
		await get_tree().physics_frame
	assert_float(r.global_position.y).is_between(11.7, 12.4)
	assert_bool(r.is_on_floor()).is_true()


func test_ride_runs_in_world_time() -> void:
	var e1: Elevator = auto_free(_make_elevator(40.0))
	e1.open_instantly()
	e1.go_to(1)
	for i: int in 40:
		await get_tree().physics_frame
	var full: float = e1.cab_height()
	var e2: Elevator = auto_free(_make_elevator(40.0))
	e2.open_instantly()
	# Surge owns Engine.time_scale: force it and wait for the world to slow.
	Surge.force(30.0)
	for i: int in 2000:
		if Engine.time_scale < 0.15:
			break
		await get_tree().process_frame
	assert_float(Engine.time_scale).is_less(0.15)
	e2.go_to(1)
	for i: int in 40:
		await get_tree().physics_frame
	Surge.reset()
	assert_float(full).is_greater(0.5)
	assert_float(e2.cab_height()).is_less(full * 0.25)


func test_mark_done_parks_at_top() -> void:
	var e: Elevator = auto_free(_make_elevator(60.0))
	await get_tree().physics_frame
	e.mark_done()
	assert_bool(e.is_done()).is_true()
	assert_bool(e.locked).is_false()
	await get_tree().physics_frame  # a sync_to_physics body takes its new transform on the physics step
	await get_tree().physics_frame
	assert_float((e.get_node("Cab") as Node3D).position.y).is_equal_approx(60.0, 0.001)


func test_director_completes_condition_step() -> void:
	MissionDirector.checkpoint = 0
	var root: Node = auto_free(Node.new())
	add_child(root)
	var e: Elevator = _make_elevator(5.0)
	remove_child(e)
	e.name = "Lift"
	root.add_child(e)
	var director: MissionDirector = MissionDirector.new()
	director.end_card_delay = 0.0
	var s1: MissionStep = MissionStep.new()
	s1.condition = NodePath("../../Lift")
	var s2: MissionStep = MissionStep.new()
	s2.waypoint = NodePath("../../Lift")
	s2.condition = NodePath("../../Lift")  # still done: completes at once
	director.add_child(s1)
	director.add_child(s2)
	root.add_child(director)
	await await_idle_frame()
	assert_int(director.index).is_equal(0)
	e.open_instantly()
	e.go_to(1)
	for i: int in 300:
		await get_tree().process_frame
		if director.is_complete():
			break
	assert_bool(director.is_complete()).is_true()
	MissionDirector.checkpoint = 0
