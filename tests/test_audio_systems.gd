extends GdUnitTestSuite
## Audio systems (docs/specs/18-sound-design.md): variant discovery/selection,
## footstep surfaces and cadence, music layering, ambience beds.
## Playback is skipped headless, so these test the state and the pure helpers.


# --- Sfx variants ---------------------------------------------------------------------

func test_group_variants_numbered_and_plain() -> void:
	var files: PackedStringArray = [
		"pistol_1.wav", "pistol_2.wav.import", "pistol_3.wav.remap", "pistol_2.wav",
		"hit.wav", "hit.wav.import", "step_metal_2.wav", "step_metal_1.wav", "surge_in.wav",
		"readme.txt", "music.ogg.import",
	]
	var g: Dictionary = preload("res://scripts/autoload/sfx.gd").group_variants(files, "res://x")
	assert_array(g["pistol"]).is_equal(["res://x/pistol_1.wav", "res://x/pistol_2.wav", "res://x/pistol_3.wav"])
	assert_array(g["hit"]).is_equal(["res://x/hit.wav"])
	assert_array(g["step_metal"]).is_equal(["res://x/step_metal_1.wav", "res://x/step_metal_2.wav"])
	assert_array(g["surge_in"]).is_equal(["res://x/surge_in.wav"])
	assert_bool(g.has("readme")).is_false()
	assert_bool(g.has("music")).is_false()


func test_numbered_variants_replace_a_plain_file() -> void:
	var g: Dictionary = preload("res://scripts/autoload/sfx.gd").group_variants(
			["kill.wav", "kill_1.wav", "kill_2.wav"], "res://x")
	assert_array(g["kill"]).is_equal(["res://x/kill_1.wav", "res://x/kill_2.wav"])


func test_pick_index_never_repeats() -> void:
	var sfx: GDScript = preload("res://scripts/autoload/sfx.gd")
	for count: int in [2, 3, 4]:
		var last: int = 0
		var seen: Dictionary = {}
		for i: int in 200:
			var idx: int = sfx.pick_index(count, last, randf())
			assert_int(idx).is_between(0, count - 1)
			assert_int(idx).is_not_equal(last)
			seen[idx] = true
			last = idx
		assert_int(seen.size()).is_equal(count)
	assert_int(sfx.pick_index(1, 0, 0.9)).is_equal(0)
	assert_int(sfx.pick_index(3, -1, 0.99)).is_equal(2)
	# Edge rolls with a previous pick stay in range and skip it.
	assert_int(sfx.pick_index(3, 2, 0.999)).is_equal(1)
	assert_int(sfx.pick_index(3, 0, 0.0)).is_equal(1)


func test_sfx_discovers_existing_files_and_fallbacks() -> void:
	assert_bool(Sfx.has_sound("pistol")).is_true()
	assert_bool(Sfx.has_sound("no_such_sound_xyz")).is_false()
	# Missing sounds don't error.
	Sfx.play("no_such_sound_xyz")
	Sfx.play_at("no_such_sound_xyz", Vector3.ZERO)
	assert_object(Sfx.play_loop("no_such_sound_xyz")).is_null()
	assert_object(Sfx.pick("pistol")).is_not_null()


func test_loop_helpers_make_looping_streams() -> void:
	var p: AudioStreamPlayer = Sfx.play_loop("engine_loop", &"World", -6.0)
	if p == null:  # the placeholder may be renamed by the sfx branch
		return
	assert_int((p.stream as AudioStreamWAV).loop_mode).is_equal(AudioStreamWAV.LOOP_FORWARD)
	assert_float(p.volume_db).is_equal(-6.0)
	Sfx.stop_loop(p)
	await await_idle_frame()
	assert_bool(is_instance_valid(p)).is_false()


# --- Footsteps --------------------------------------------------------------------------

func test_surface_from_collider_metadata() -> void:
	var body: StaticBody3D = auto_free(StaticBody3D.new())
	assert_str(Footsteps.surface_of(body)).is_equal("")
	assert_str(Footsteps.resolve(body, Vector3.ZERO, [])).is_equal("concrete")
	body.set_meta(&"surface", "metal")
	assert_str(Footsteps.resolve(body, Vector3.ZERO, [])).is_equal("metal")
	# An ancestor's metadata counts (props/kit pieces nest their bodies).
	var parent: Node3D = auto_free(Node3D.new())
	parent.set_meta(&"surface", "wood")
	var child: StaticBody3D = StaticBody3D.new()
	parent.add_child(child)
	assert_str(Footsteps.surface_of(child)).is_equal("wood")
	# Unknown names fall back to concrete.
	body.set_meta(&"surface", "lava")
	assert_str(Footsteps.resolve(body, Vector3.ZERO, [])).is_equal("concrete")
	assert_str(Footsteps.resolve(null, Vector3.ZERO, [])).is_equal("concrete")


func test_surface_rects_win_at_their_height() -> void:
	var ground: StaticBody3D = auto_free(StaticBody3D.new())
	ground.set_meta(&"surface", "grass")
	var rects: Array[Dictionary] = [
		{"rect": Rect2(-10, -10, 20, 20), "y": 0.0, "surface": "tile"},
		{"rect": Rect2(-2, -2, 4, 4), "y": 0.0, "surface": "wood"},
	]
	assert_str(Footsteps.resolve(ground, Vector3(5, 0, 5), rects)).is_equal("tile")
	assert_str(Footsteps.resolve(ground, Vector3(1, 0.01, 1), rects)).is_equal("wood")  # smallest wins
	assert_str(Footsteps.resolve(ground, Vector3(50, 0, 0), rects)).is_equal("grass")  # outside: collider
	assert_str(Footsteps.resolve(ground, Vector3(5, 4.5, 5), rects)).is_equal("grass")  # on a mezzanine above


func test_collect_rects_from_floor_nodes() -> void:
	var plane: MeshInstance3D = auto_free(MeshInstance3D.new())
	var pm: PlaneMesh = PlaneMesh.new()
	pm.size = Vector2(4, 6)
	plane.mesh = pm
	plane.set_meta(&"surface", "tile")
	add_child(plane)
	plane.global_position = Vector3(10, 0, 20)
	var area: Node3D = auto_free(Node3D.new())
	area.set_meta(&"surface", "wood")
	area.set_meta(&"surface_size", Vector2(2, 2))
	add_child(area)
	var rects: Array[Dictionary] = Footsteps.collect_rects([plane, area])
	assert_int(rects.size()).is_equal(2)
	assert_str(Footsteps.surface_from_rects(Vector3(11.9, 0, 22.9), rects)).is_equal("tile")
	assert_str(Footsteps.surface_from_rects(Vector3(12.1, 0, 20), rects)).is_equal("")
	assert_str(Footsteps.surface_from_rects(Vector3(0.5, 0, -0.5), rects)).is_equal("wood")


func test_stride_cadence() -> void:
	var s: Footsteps.Stride = Footsteps.Stride.new()
	var walk: float = Footsteps.stride_length(false, false)
	var sprint: float = Footsteps.stride_length(true, false)
	assert_float(walk).is_equal_approx(2.0, 0.01)
	assert_float(sprint).is_greater(walk)
	assert_float(Footsteps.stride_length(true, true)).is_less(walk)  # crouch wins
	# Walking ~10 m at 5 m/s in 60 Hz steps: 5 steps.
	var steps: int = 0
	for i: int in 121:
		if s.advance(5.0 / 60.0, walk):
			steps += 1
	assert_int(steps).is_equal(5)
	# Sprinting the same distance: fewer steps.
	s.reset()
	steps = 0
	for i: int in 121:
		if s.advance(5.0 / 60.0, sprint):
			steps += 1
	assert_int(steps).is_equal(3)
	# Standing still never steps.
	s.reset()
	assert_bool(s.advance(0.0, walk)).is_false()
	assert_float(Footsteps.step_volume_db(false, true)).is_less(Footsteps.step_volume_db(false, false))
	assert_str(Footsteps.step_sound("tile")).is_equal("step_tile")
	assert_str(Footsteps.step_sound("")).is_equal("step_concrete")


func test_landing_volume_scales_with_fall_speed() -> void:
	assert_float(Footsteps.land_volume_db(1.0)).is_equal(-INF)
	var soft: float = Footsteps.land_volume_db(4.0)
	var hard: float = Footsteps.land_volume_db(10.0)
	assert_float(hard).is_greater(soft)
	assert_float(Footsteps.land_volume_db(50.0)).is_equal(0.0)


func test_grunt_phase_steps() -> void:
	assert_int(Footsteps.phase_steps(0.1, 0.2)).is_equal(0)
	assert_int(Footsteps.phase_steps(PI - 0.01, PI + 0.01)).is_equal(1)
	assert_int(Footsteps.phase_steps(0.0, TAU + 0.1)).is_equal(2)


func test_bullet_whiz_rule() -> void:
	assert_bool(EnemyBullet.should_whiz(INF, 5.0, 1.2)).is_false()  # first sample
	assert_bool(EnemyBullet.should_whiz(2.0, 1.5, 1.2)).is_false()  # approaching
	assert_bool(EnemyBullet.should_whiz(0.8, 0.9, 1.2)).is_true()  # passed by, close
	assert_bool(EnemyBullet.should_whiz(1.5, 1.6, 1.2)).is_false()  # passed by, too far


# --- Music -----------------------------------------------------------------------------

func test_music_combat_layer_follows_encounters() -> void:
	Music.play_layered("test_explore_missing", "test_combat_missing", 0.0)
	assert_str(Music.current_slot).is_equal("test_explore_missing")
	assert_float(Music.combat_target()).is_equal(0.0)
	GameEvents.encounter_started.emit()
	assert_bool(Music.is_combat()).is_true()
	var now: int = Time.get_ticks_usec()
	Music.advance(0.5, now)
	assert_float(Music.combat_mix).is_greater(0.0)
	Music.advance(5.0, now)
	assert_float(Music.combat_mix).is_equal(1.0)
	GameEvents.encounter_cleared.emit()
	# Holds ~2 s after the clear, then fades out.
	assert_bool(Music.is_combat()).is_true()
	Music.advance(0.1, Time.get_ticks_usec() + 1_000_000)
	assert_float(Music.combat_mix).is_equal(1.0)
	Music.advance(0.1, Time.get_ticks_usec() + 2_500_000)
	assert_bool(Music.is_combat()).is_false()
	assert_float(Music.combat_mix).is_less(1.0)
	Music.advance(10.0, Time.get_ticks_usec() + 3_000_000)
	assert_float(Music.combat_mix).is_equal(0.0)
	Music.stop(0.0)


func test_music_overlapping_encounters_stay_in_combat() -> void:
	Music.play_layered("a_missing", "b_missing", 0.0)
	GameEvents.encounter_started.emit()
	GameEvents.encounter_started.emit()
	GameEvents.encounter_cleared.emit()
	Music.advance(0.1, Time.get_ticks_usec() + 5_000_000)
	assert_bool(Music.is_combat()).is_true()
	# A death restart (play_layered again) drops back to explore.
	Music.play_layered("a_missing", "b_missing", 0.0)
	assert_bool(Music.is_combat()).is_false()
	assert_float(Music.combat_mix).is_equal(0.0)
	Music.stop(0.0)


func test_missing_music_file_is_silent() -> void:
	assert_bool(Music.has_slot("definitely_not_a_track")).is_false()
	Music.play("definitely_not_a_track", 0.0)
	assert_str(Music.current_slot).is_equal("definitely_not_a_track")
	assert_bool(Music.has_track()).is_false()
	# Single tracks have no combat layer.
	GameEvents.encounter_started.emit()
	assert_bool(Music.is_combat()).is_false()
	GameEvents.encounter_cleared.emit()
	Music.stop(0.0)
	assert_str(Music.current_slot).is_equal("")


func test_music_plays_existing_track_looped() -> void:
	if not Music.has_slot("title"):
		return  # tracks arrive with the music branch
	Music.play("title", 0.0)
	assert_bool(Music.has_track()).is_true()
	Music.stop(0.0)


# --- Ambience ------------------------------------------------------------------------------

func test_ambience_default_and_zones() -> void:
	Ambience.set_default("amb_city", 0.0)
	assert_str(Ambience.current).is_equal("amb_city")
	var outer: Node = auto_free(Node.new())
	var inner: Node = auto_free(Node.new())
	Ambience.push_zone(outer.get_instance_id(), "amb_club_ext", -1000.0, 0.0)
	assert_str(Ambience.current).is_equal("amb_club_ext")
	Ambience.push_zone(inner.get_instance_id(), Ambience.NONE, -100.0, 0.0)
	assert_str(Ambience.current).is_equal("")  # smaller zone wins: silence inside the club
	Ambience.pop_zone(inner.get_instance_id(), 0.0)
	assert_str(Ambience.current).is_equal("amb_club_ext")
	Ambience.pop_zone(outer.get_instance_id(), 0.0)
	assert_str(Ambience.current).is_equal("amb_city")
	# Entering the inner zone first (same frame) still resolves by priority.
	Ambience.push_zone(inner.get_instance_id(), Ambience.NONE, -100.0, 0.0)
	Ambience.push_zone(outer.get_instance_id(), "amb_club_ext", -1000.0, 0.0)
	assert_str(Ambience.current).is_equal("")
	Ambience.pop_zone(inner.get_instance_id(), 0.0)
	Ambience.pop_zone(outer.get_instance_id(), 0.0)
	Ambience.set_default("", 0.0)
	assert_str(Ambience.current).is_equal("")
	assert_int(Ambience.zone_count()).is_equal(0)


func test_ambience_set_bed_switches() -> void:
	Ambience.set_bed("amb_market", 0.0)
	assert_str(Ambience.current).is_equal("amb_market")
	Ambience.set_bed("amb_docks", 0.0)
	assert_str(Ambience.current).is_equal("amb_docks")
	Ambience.set_bed("none", 0.0)
	assert_str(Ambience.current).is_equal("")


func test_area_zone_pushes_and_pops_its_bed() -> void:
	Ambience.set_default("amb_city", 0.0)
	var zone: AreaZone = AreaZone.new()
	zone.ambience = "amb_market"
	zone.show_banner = false
	add_child(zone)
	var player: Node3D = auto_free(Node3D.new())
	player.add_to_group("player")
	zone.body_entered.emit(player)
	assert_str(Ambience.target_bed()).is_equal("amb_market")
	zone.body_exited.emit(player)
	assert_str(Ambience.target_bed()).is_equal("amb_city")
	zone.body_entered.emit(player)
	zone.queue_free()  # leaving the tree pops it too
	await await_idle_frame()
	assert_str(Ambience.target_bed()).is_equal("amb_city")
	Ambience.set_default("", 0.0)
