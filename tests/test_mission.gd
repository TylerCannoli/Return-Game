extends GdUnitTestSuite
## Door + MissionDirector behaviour. See docs/specs/09-prologue-complex.md.

const BOX_SCENE: PackedScene = preload("res://scenes/world/neon_box.tscn")


class FakeEncounter extends Node:
	var done: bool = false
	func is_done() -> bool:
		return done


class FakeTarget extends Node:
	signal died(t: Node)


func _make_door() -> Door:
	var d: Door = Door.new()
	for leaf: String in ["LeafL", "LeafR"]:
		var b: NeonBox = BOX_SCENE.instantiate()
		b.name = leaf
		d.add_child(b)
	add_child(d)
	return d


func test_door_starts_locked_and_opens() -> void:
	var d: Door = auto_free(_make_door())
	assert_bool(d.is_open).is_false()
	assert_that((d.get_node("LeafL") as NeonBox).line_color).is_equal(d.locked_color)
	d.open_instantly()
	assert_bool(d.is_open).is_true()
	assert_that((d.get_node("LeafL") as NeonBox).line_color).is_equal(d.open_color)
	assert_float((d.get_node("LeafR") as NeonBox).position.x).is_equal_approx(d.width * 0.75, 0.001)


func test_director_advances_on_encounter_then_target() -> void:
	MissionDirector.checkpoint = 0
	var root: Node = auto_free(Node.new())
	add_child(root)
	var enc: FakeEncounter = FakeEncounter.new()
	enc.name = "Enc"
	root.add_child(enc)
	var tgt: FakeTarget = FakeTarget.new()
	tgt.name = "Tgt"
	root.add_child(tgt)
	var door: Door = _make_door()
	remove_child(door)
	door.name = "Door"
	root.add_child(door)
	var director: MissionDirector = MissionDirector.new()
	director.end_card_delay = 0.0
	var s1: MissionStep = MissionStep.new()
	s1.encounter = NodePath("../../Enc")
	s1.opens = NodePath("../../Door")
	var s2: MissionStep = MissionStep.new()
	s2.target = NodePath("../../Tgt")
	director.add_child(s1)
	director.add_child(s2)
	root.add_child(director)
	await await_idle_frame()
	assert_int(director.index).is_equal(0)
	enc.done = true
	GameEvents.encounter_cleared.emit()
	assert_int(director.index).is_equal(1)
	assert_bool(door.is_open).is_true()
	assert_int(MissionDirector.checkpoint).is_equal(1)
	tgt.died.emit(tgt)
	assert_bool(director.is_complete()).is_true()
	MissionDirector.checkpoint = 0
