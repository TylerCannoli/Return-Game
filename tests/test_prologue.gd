extends GdUnitTestSuite
## The prologue opening (spec 09): song sync maths, the song clock, held lobby guards,
## the backdrop culling.

const GUARD: PackedScene = preload("res://scenes/missions/lobby_guard.tscn")


func test_cutscene_starts_on_a_bar_and_lands_on_the_drop() -> void:
	var bar: float = PrologueStory.BEAT * 4.0
	var start: float = PrologueStory.DROP - PrologueStory.CUTSCENE
	assert_float(start).is_equal_approx(48.10, 0.001)
	# A whole number of bars before the drop (8 at 150 BPM).
	assert_float(fmod(PrologueStory.CUTSCENE, bar)).is_equal_approx(0.0, 0.001)
	assert_float(PrologueStory.BREAK).is_between(start, PrologueStory.DROP)
	# The loop jump lands at the first break, so every loop ends on the drop again.
	assert_float(PrologueStory.JUMP_TO).is_equal_approx(PrologueStory.BREAK, 0.001)
	assert_float(PrologueStory.JUMP_FROM).is_greater(PrologueStory.DROP)


func test_song_clock_starts_at_the_offset_and_jumps_back() -> void:
	Music.play_song(PrologueStory.SONG, 50.0, 0.0)
	assert_bool(Music.is_song(PrologueStory.SONG)).is_true()
	assert_float(Music.song_position()).is_between(49.99, 50.2)
	Music.play_song(PrologueStory.SONG, 171.45, 0.0, 171.5, 57.95)
	var start_ms: int = Time.get_ticks_msec()
	while Music.song_position() > 100.0 and Time.get_ticks_msec() - start_ms < 2000:
		await get_tree().process_frame  # Music._process jumps once 171.5 is reached
	assert_float(Music.song_position()).is_between(57.95, 58.3)
	Music.stop(0.0)
	assert_float(Music.song_position()).is_equal(-1.0)
	assert_bool(Music.is_song(PrologueStory.SONG)).is_false()


func test_held_guard_aims_but_never_fires_until_released() -> void:
	var root: Node3D = auto_free(Node3D.new())
	add_child(root)
	var target: Node3D = Node3D.new()
	target.add_to_group("player")
	target.position = Vector3(0, 0, -8)
	root.add_child(target)
	var g: LobbyGuard = GUARD.instantiate()
	root.add_child(g)
	for i: int in 90:
		await get_tree().physics_frame
	var bullets: int = root.get_children().filter(func(n: Node) -> bool: return n is EnemyBullet).size()
	assert_int(bullets).is_equal(0)
	assert_bool(g.held).is_true()
	assert_bool(g.is_in_position()).is_true()
	g.release()
	assert_bool(g.held).is_false()
	assert_int(g.state).is_not_equal(Grunt.State.IDLE)
	target.remove_from_group("player")


func test_backdrop_shows_from_the_lobby_and_above_only() -> void:
	var c: BackdropCull = auto_free(BackdropCull.new())
	c.visible_above = 4.5
	c.rects = [AABB(Vector3(-21, -1, -1), Vector3(42, 14, 32.5))]
	assert_bool(c.should_show_near(Vector3(0, 0, 20))).is_true()  # lobby
	assert_bool(c.should_show_near(Vector3(0, 0, -30))).is_false()  # server hall
	assert_bool(c.should_show_near(Vector3(-34, 60, -100))).is_true()  # executive level
