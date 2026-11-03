extends GdUnitTestSuite
## Rifle, shotgun, blade melee, grenades and weapon switching (docs/specs/19-arsenal.md).

const RIFLE_SCENE: PackedScene = preload("res://scenes/player/rifle.tscn")
const SHOTGUN_SCENE: PackedScene = preload("res://scenes/player/shotgun.tscn")
const ARSENAL_SCENE: PackedScene = preload("res://scenes/player/arsenal.tscn")
const GRUNT_SCENE: PackedScene = preload("res://scenes/enemies/grunt.tscn")


## Counts hits forwarded by a Hitbox child.
class MockTarget:
	extends Node3D
	var hits: int = 0
	var total: float = 0.0

	func take_hit(damage: float, _point: Vector3, _dir: Vector3, _is_head: bool) -> bool:
		hits += 1
		total += damage
		return false


func _camera() -> Camera3D:
	var cam: Camera3D = Camera3D.new()
	add_child(cam)
	auto_free(cam)
	return cam


func _spawn(scene: PackedScene) -> Node:
	var cam: Camera3D = _camera()
	var n: Node = scene.instantiate()
	n.process_mode = Node.PROCESS_MODE_DISABLED
	cam.add_child(n)
	return n


## A big target wall (4 x 8 x 8 m hitbox) centred at [param pos].
func _wall(pos: Vector3) -> MockTarget:
	var t: MockTarget = MockTarget.new()
	add_child(t)
	auto_free(t)
	t.global_position = pos
	var hb: Hitbox = Hitbox.new()
	var shape: CollisionShape3D = CollisionShape3D.new()
	var box: BoxShape3D = BoxShape3D.new()
	box.size = Vector3(8.0, 8.0, 0.5)
	shape.shape = box
	hb.add_child(shape)
	t.add_child(hb)
	return t


func _grunt(pos: Vector3, variant: String = "grunt") -> Grunt:
	var g: Grunt = GRUNT_SCENE.instantiate()
	g.variant = variant
	add_child(g)
	g.global_position = pos
	return g


func _physics() -> void:
	await get_tree().physics_frame
	await get_tree().physics_frame


func _gone(g: Grunt) -> bool:
	return not is_instance_valid(g) or g.is_dead()


# ------------------------------------------------------------------ rifle

func test_rifle_full_auto_rate() -> void:
	var r: Rifle = _spawn(RIFLE_SCENE)
	assert_bool(r.auto).is_true()
	r.tick(1.0)  # finish the draw
	# Hold the trigger for one second of player time.
	for i: int in 100:
		r.pull_trigger(i == 0)
		r.tick(0.01)
	var rpm: float = r.shots_fired() * 60.0
	assert_float(rpm).is_between(600.0, 720.0)
	assert_int(r.get_ammo()).is_equal(r.mag_size - r.shots_fired())


func test_rifle_bloom_grows_and_recovers() -> void:
	var r: Rifle = _spawn(RIFLE_SCENE)
	var base: float = r.current_spread()
	for i: int in 10:
		r._fire()
		r.tick(r.fire_interval)
	assert_float(r.current_spread()).is_greater(base + 1.0)
	r.tick(1.0)
	assert_float(r.current_spread()).is_equal_approx(base, 0.01)


func test_rifle_locks_bolt_and_reloads() -> void:
	var r: Rifle = _spawn(RIFLE_SCENE)
	for i: int in r.mag_size:
		r._fire()
		r.tick(r.fire_interval)
	assert_bool(r.is_slide_locked()).is_true()
	r._start_reload()
	r.tick(r.reload_time + 0.05)
	assert_int(r.get_ammo()).is_equal(30)
	assert_bool(r.is_slide_locked()).is_false()


# ------------------------------------------------------------------ shotgun

func test_shotgun_fires_nine_pellets() -> void:
	var s: Shotgun = _spawn(SHOTGUN_SCENE)
	var t: MockTarget = _wall(Vector3(0.0, 0.0, -3.0))
	await _physics()
	s._fire()
	assert_int(t.hits).is_equal(9)
	assert_float(t.total).is_equal_approx(9.0 * s.damage, 0.01)


func test_shotgun_falloff() -> void:
	var s: Shotgun = _spawn(SHOTGUN_SCENE)
	assert_float(s.damage_at(2.0)).is_equal(s.damage)
	assert_float(s.damage_at(6.0)).is_equal(s.damage)
	assert_float(s.damage_at(14.0)).is_between(s.damage * s.falloff_min, s.damage)
	assert_float(s.damage_at(22.0)).is_equal_approx(s.damage * s.falloff_min, 0.001)
	assert_float(s.damage_at(40.0)).is_equal_approx(s.damage * s.falloff_min, 0.001)
	# At range the same shot does far less.
	var far: MockTarget = _wall(Vector3(0.0, 0.0, -30.0))
	await _physics()
	s._fire()
	assert_int(far.hits).is_equal(9)
	assert_float(far.total).is_less(9.0 * s.damage * 0.3)


func test_shotgun_kills_grunt_up_close() -> void:
	var s: Shotgun = _spawn(SHOTGUN_SCENE)
	var g: Grunt = _grunt(Vector3(0.0, -1.3, -4.0))
	await _physics()
	s._fire()
	assert_bool(_gone(g)).is_true()


func test_shotgun_pumps_after_shot_and_loads_shells() -> void:
	var s: Shotgun = _spawn(SHOTGUN_SCENE)
	s.tick(1.0)
	s._fire()
	s.tick(0.2)
	assert_bool(s.is_pumping()).is_true()
	s.tick(1.0)
	assert_bool(s.is_pumping()).is_false()
	s._fire()
	s.tick(1.0)
	s.tick(1.0)
	assert_int(s.get_ammo()).is_equal(6)
	s._start_reload()
	assert_bool(s.is_reloading()).is_true()
	for i: int in 72:
		s.tick(0.01)
	assert_int(s.get_ammo()).is_equal(7)
	for i: int in 40:
		s.tick(0.05)
	assert_int(s.get_ammo()).is_equal(8)
	assert_bool(s.is_reloading()).is_false()


# ------------------------------------------------------------------ melee

func test_melee_hits_in_front_within_reach() -> void:
	var a: Arsenal = _spawn(ARSENAL_SCENE)
	var g: Grunt = _grunt(Vector3(0.3, -1.4, -2.4))
	await _physics()
	assert_int(a.melee_strike()).is_equal(1)
	assert_bool(_gone(g)).is_true()


func test_melee_misses_beside_and_beyond_reach() -> void:
	var a: Arsenal = _spawn(ARSENAL_SCENE)
	var beside: Grunt = _grunt(Vector3(2.2, -1.4, 0.4))
	var far: Grunt = _grunt(Vector3(0.0, -1.4, -4.5))
	await _physics()
	assert_int(a.melee_strike()).is_equal(0)
	assert_bool(_gone(beside)).is_false()
	assert_bool(_gone(far)).is_false()
	beside.queue_free()
	far.queue_free()


func test_melee_wide_arc_hits_two_and_breaks_armour() -> void:
	var a: Arsenal = _spawn(ARSENAL_SCENE)
	var left: Grunt = _grunt(Vector3(-1.4, -1.4, -1.6), "heavy")
	var right: Grunt = _grunt(Vector3(1.4, -1.4, -1.6))
	await _physics()
	assert_int(left.armor_pieces().size()).is_greater(0)
	assert_int(a.melee_strike()).is_equal(2)
	assert_bool(_gone(right)).is_true()
	# The heavy (120 HP) survives the 110 slash, but the plates the blade reached are gone.
	assert_bool(_gone(left)).is_false()
	assert_float(left.health).is_equal_approx(10.0, 0.01)
	assert_int(left.armor_pieces().size()).is_less(9)
	left.queue_free()


func test_melee_cooldown() -> void:
	var a: Arsenal = _spawn(ARSENAL_SCENE)
	assert_bool(a.start_melee()).is_true()
	assert_bool(a.start_melee()).is_false()
	a.tick(a.melee_cooldown + 0.01)
	assert_float(a.melee_ready_fraction()).is_equal(1.0)
	assert_bool(a.start_melee()).is_true()


# ------------------------------------------------------------------ grenades

func test_grenade_radial_falloff() -> void:
	assert_float(Explosion.damage_falloff(0.5, 6.5, 1.5)).is_equal(1.0)
	assert_float(Explosion.damage_falloff(4.0, 6.5, 1.5)).is_equal_approx(0.5, 0.001)
	assert_float(Explosion.damage_falloff(7.0, 6.5, 1.5)).is_equal(0.0)
	var near: Grunt = _grunt(Vector3(1.0, 0.0, 0.0))
	var mid: Grunt = _grunt(Vector3(5.2, 0.0, 0.0))
	var far: Grunt = _grunt(Vector3(8.0, 0.0, 0.0))
	var heavy: Grunt = _grunt(Vector3(0.0, 0.0, 3.0), "heavy")
	await _physics()
	var res: Dictionary = Explosion.apply_blast(self_node(), Vector3(0.0, 0.85, 0.0), 6.5, 160.0)
	assert_bool(_gone(near)).is_true()
	assert_bool(_gone(mid)).is_false()
	assert_float(mid.health).is_between(1.0, 59.0)
	assert_float(far.health).is_equal(far.max_health)
	assert_int(heavy.armor_pieces().size()).is_equal(0)
	assert_int(int(res.hit)).is_equal(3)
	mid.queue_free()
	far.queue_free()
	if is_instance_valid(heavy):
		heavy.queue_free()


func test_explosion_colour_cycle_order() -> void:
	Explosion.color_index = 0
	var seen: Array[Color] = []
	for i: int in 6:
		seen.append(Explosion.next_color())
	var p: Array[Color] = Explosion.PALETTE
	var expect: Array[int] = [0, 1, 2, 3, 4, 0]
	for i: int in 6:
		assert_bool(seen[i] == p[expect[i]]).override_failure_message("colour %d out of order" % i).is_true()
	# red, magenta, green, blue, orange
	assert_bool(p[0].r > 0.9 and p[0].g < 0.3 and p[0].b < 0.3).is_true()
	assert_bool(p[1].r > 0.9 and p[1].b > 0.7 and p[1].g < 0.3).is_true()
	assert_bool(p[2].g > 0.9 and p[2].r < 0.4).is_true()
	assert_bool(p[3].b > 0.9 and p[3].r < 0.4).is_true()
	assert_bool(p[4].r > 0.9 and p[4].g > 0.4 and p[4].b < 0.2).is_true()


func test_grenade_explodes_and_advances_colour() -> void:
	Explosion.color_index = 3
	var g: Grenade = Grenade.throw(self_node(), Vector3(0.0, 5.0, 0.0), Vector3.ZERO)
	g.explode()
	assert_bool(g.has_exploded()).is_true()
	assert_int(Explosion.color_index).is_equal(4)
	await get_tree().process_frame
	for c: Node in self_node().get_children():
		if c is Explosion:
			assert_bool((c as Explosion).color == Explosion.PALETTE[3]).is_true()
			c.queue_free()


func test_throw_uses_a_grenade() -> void:
	var a: Arsenal = _spawn(ARSENAL_SCENE)
	a.grenades = 1
	var g: Grenade = a.throw_grenade()
	assert_object(g).is_not_null()
	assert_int(a.grenade_count()).is_equal(0)
	a.tick(a.throw_cooldown + a.throw_time)
	assert_object(a.throw_grenade()).is_null()
	g.queue_free()


# ------------------------------------------------------------------ switching

func _tick_arsenal(a: Arsenal, seconds: float) -> void:
	var t: float = 0.0
	while t < seconds:
		a.tick(0.02)
		t += 0.02


func test_switching_keeps_ammo() -> void:
	var a: Arsenal = _spawn(ARSENAL_SCENE)
	assert_int(a.weapons.size()).is_equal(3)
	a.select(1)
	assert_bool(a.is_switching()).is_true()
	_tick_arsenal(a, 0.6)
	assert_bool(a.is_switching()).is_false()
	var rifle: Weapon = a.current_weapon()
	assert_str(rifle.weapon_name).is_equal("RIFLE")
	assert_bool(rifle.visible).is_true()
	assert_bool(a.weapons[0].visible).is_false()
	for i: int in 5:
		rifle._fire()
		rifle.tick(rifle.fire_interval)
	a.select(0)
	_tick_arsenal(a, 0.6)
	assert_str(a.current_weapon().weapon_name).is_equal("PISTOL")
	assert_int(a.current_weapon().get_ammo()).is_equal(12)
	a.cycle(-1)  # wraps to the shotgun
	_tick_arsenal(a, 0.6)
	assert_str(a.current_weapon().weapon_name).is_equal("SHOTGUN")
	a.select(1)
	_tick_arsenal(a, 0.6)
	assert_object(a.current_weapon()).is_same(rifle)
	assert_int(rifle.get_ammo()).is_equal(25)


func test_loadout_filters_weapons() -> void:
	var cam: Camera3D = _camera()
	var a: Arsenal = ARSENAL_SCENE.instantiate()
	a.loadout.assign(["pistol", "shotgun"])
	a.process_mode = Node.PROCESS_MODE_DISABLED
	cam.add_child(a)
	assert_int(a.weapons.size()).is_equal(2)
	assert_str(a.weapons[1].weapon_name).is_equal("SHOTGUN")


func self_node() -> Node3D:
	var n: Node3D = get_node_or_null("BlastRoot") as Node3D
	if n == null:
		n = Node3D.new()
		n.name = "BlastRoot"
		add_child(n)
	return n
