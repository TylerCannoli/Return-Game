extends GdUnitTestSuite
## Fleeing grunts never block an encounter clear; chatter parsing.
## See docs/specs/09-prologue-complex.md ("Fear of Rhett").

const SPAWNER: PackedScene = preload("res://scenes/world/wave_spawner.tscn")


func _make_spawner(flee: float) -> WaveSpawner:
	var w: WaveSpawner = SPAWNER.instantiate()
	w.autostart = false
	w.waves = [3]
	w.first_delay = 0.0
	w.min_player_distance = 0.0
	w.variant_weights = {"grunt": 1.0}
	w.flee_chance = flee
	w.flee_when_left = 1
	for i: int in 3:
		var m: Marker3D = Marker3D.new()
		m.position = Vector3(i * 3.0, 0, 0)
		w.add_child(m)
	add_child(w)
	return w


func _grunts(w: WaveSpawner) -> Array[Grunt]:
	var out: Array[Grunt] = []
	for c: Node in w.get_parent().get_children():
		if c is Grunt and not (c as Grunt).is_dead():
			out.append(c)
	return out


func test_last_grunt_flees_and_encounter_clears() -> void:
	var w: WaveSpawner = auto_free(_make_spawner(1.0))
	var cleared: Array = []
	var cb: Callable = func() -> void: cleared.append(true)
	GameEvents.encounter_cleared.connect(cb)
	w.start()
	for i: int in 5:
		await get_tree().physics_frame
	var gs: Array[Grunt] = _grunts(w)
	assert_int(gs.size()).is_equal(3)
	assert_bool(gs[0].can_flee).is_true()
	gs[0].take_hit(500.0, Vector3.ZERO, Vector3.FORWARD, true)
	await get_tree().process_frame
	assert_bool(w.is_done()).is_false()
	gs[1].take_hit(500.0, Vector3.ZERO, Vector3.FORWARD, true)
	await get_tree().process_frame  # the dead leave the tree at the end of the frame
	# The survivor broke and ran: the encounter is clear while it is still alive.
	assert_bool(gs[2].is_fleeing()).is_true()
	assert_bool(gs[2].is_dead()).is_false()
	assert_bool(w.is_done()).is_true()
	assert_int(cleared.size()).is_equal(1)
	GameEvents.encounter_cleared.disconnect(cb)
	# Shooting it still kills it, and nothing re-fires.
	gs[2].take_hit(500.0, Vector3.ZERO, Vector3.FORWARD, true)
	await get_tree().process_frame
	assert_int(cleared.size()).is_equal(1)


func test_no_flee_by_default() -> void:
	var w: WaveSpawner = auto_free(_make_spawner(0.0))
	w.start()
	for i: int in 5:
		await get_tree().physics_frame
	var gs: Array[Grunt] = _grunts(w)
	assert_bool(gs[0].can_flee).is_false()
	gs[0].take_hit(500.0, Vector3.ZERO, Vector3.FORWARD, true)
	gs[1].take_hit(500.0, Vector3.ZERO, Vector3.FORWARD, true)
	await get_tree().process_frame
	assert_bool(gs[2].is_fleeing()).is_false()
	assert_bool(w.is_done()).is_false()
	gs[2].take_hit(500.0, Vector3.ZERO, Vector3.FORWARD, true)
	await get_tree().process_frame
	assert_bool(w.is_done()).is_true()


func test_fled_grunt_despawns_without_a_kill() -> void:
	var w: WaveSpawner = auto_free(_make_spawner(1.0))
	w.start()
	for i: int in 5:
		await get_tree().physics_frame
	var gs: Array[Grunt] = _grunts(w)
	gs[2].flee_timeout = 0.05
	gs[0].take_hit(500.0, Vector3.ZERO, Vector3.FORWARD, true)
	gs[1].take_hit(500.0, Vector3.ZERO, Vector3.FORWARD, true)
	var kills: Array = []
	var cb: Callable = func(e: Node3D) -> void: kills.append(e)
	GameEvents.enemy_killed.connect(cb)
	for i: int in 20:
		await get_tree().physics_frame
	GameEvents.enemy_killed.disconnect(cb)
	assert_bool(is_instance_valid(gs[2])).is_false()
	assert_int(kills.size()).is_equal(0)


func test_chatter_parse() -> void:
	assert_array(Array(Chatter.parse("GATE|It's him.", "RADIO"))).is_equal(["GATE", "It's him."])
	assert_array(Array(Chatter.parse("Hold the line!", "RADIO"))).is_equal(["RADIO", "Hold the line!"])
	assert_float(Chatter.line_seconds("x")).is_equal(2.0)
