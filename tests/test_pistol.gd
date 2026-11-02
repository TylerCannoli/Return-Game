extends GdUnitTestSuite
## Pistol ammo, slide lock, reload timing, hitscan damage and viewmodel parts.
## See docs/specs/04-weapons.md and docs/specs/17-viewmodel.md.

const PISTOL_SCENE: PackedScene = preload("res://scenes/player/pistol.tscn")
const GRUNT_SCENE: PackedScene = preload("res://scenes/enemies/grunt.tscn")


## A camera at the origin looking down -Z, holding a pistol that we tick by hand.
func _spawn_pistol() -> Pistol:
	var cam: Camera3D = Camera3D.new()
	add_child(cam)
	auto_free(cam)
	var p: Pistol = PISTOL_SCENE.instantiate()
	cam.add_child(p)
	p.process_mode = Node.PROCESS_MODE_DISABLED
	return p


func _empty(p: Pistol) -> void:
	for i: int in p.mag_size:
		p._fire()
		p.tick(p.fire_interval)


func test_last_shot_locks_slide() -> void:
	var p: Pistol = _spawn_pistol()
	for i: int in p.mag_size - 1:
		p._fire()
		p.tick(p.fire_interval)
	assert_bool(p.is_slide_locked()).is_false()
	p._fire()
	assert_int(p.get_ammo()).is_equal(0)
	assert_bool(p.is_slide_locked()).is_true()


func test_reload_refills_only_after_reload_time() -> void:
	var p: Pistol = _spawn_pistol()
	_empty(p)
	p._start_reload()
	assert_bool(p.is_reloading()).is_true()
	var step: float = 0.01
	var t: float = 0.0
	while t + step < p.reload_time - 0.02:
		p.tick(step)
		t += step
	assert_int(p.get_ammo()).is_equal(0)
	assert_bool(p.is_reloading()).is_true()
	# Empty reload: the slide drops forward near the end, before the refill.
	assert_bool(p.is_slide_locked()).is_false()
	p.tick(0.05)
	assert_bool(p.is_reloading()).is_false()
	assert_int(p.get_ammo()).is_equal(p.mag_size)
	assert_bool(p.is_slide_locked()).is_false()


func test_slide_stays_locked_early_in_reload() -> void:
	var p: Pistol = _spawn_pistol()
	_empty(p)
	p._start_reload()
	p.tick(p.reload_time * 0.5)
	assert_bool(p.is_slide_locked()).is_true()


func test_full_mag_does_not_reload() -> void:
	var p: Pistol = _spawn_pistol()
	p._start_reload()
	assert_bool(p.is_reloading()).is_false()


func test_inspect_cancelled_by_fire() -> void:
	var p: Pistol = _spawn_pistol()
	p.tick(1.0)  # finish the draw
	p.inspect()
	assert_bool(p.is_inspecting()).is_true()
	p._fire()
	assert_bool(p.is_inspecting()).is_false()


func test_viewmodel_has_animated_parts() -> void:
	var p: Pistol = _spawn_pistol()
	for part: String in ["Gun", "Slide", "Trigger", "Magazine", "HandR", "IndexR", "HandL", "ArmL", "SleeveR"]:
		assert_bool(p._parts.has(part)).override_failure_message("missing " + part).is_true()


func test_slide_moves_back_on_shot() -> void:
	var p: Pistol = _spawn_pistol()
	p.tick(1.0)
	var slide: Node3D = p._parts["Slide"]
	var rest_z: float = slide.position.z
	p._fire()
	p.tick(p.slide_back_time)
	assert_float(slide.position.z - rest_z).is_equal_approx(p.slide_travel, 0.002)
	p.tick(0.2)
	assert_float(slide.position.z).is_equal_approx(rest_z, 0.0005)


func test_shot_damages_grunt() -> void:
	var p: Pistol = _spawn_pistol()
	var g: Grunt = GRUNT_SCENE.instantiate()
	add_child(g)
	g.global_position = Vector3(0.0, -1.3, -6.0)  # chest at camera height
	await get_tree().physics_frame
	await get_tree().physics_frame
	var before: float = g.health
	p._fire()
	assert_float(g.health).is_less(before)
	g.queue_free()
