extends GdUnitTestSuite
## Grunt damage rules and Shatter. See docs/specs/05-enemies.md.

const GRUNT_SCENE: PackedScene = preload("res://scenes/enemies/grunt.tscn")


func _spawn_grunt() -> Grunt:
	var g: Grunt = GRUNT_SCENE.instantiate()
	add_child(g)
	return g


func test_three_body_shots_kill() -> void:
	var g: Grunt = _spawn_grunt()
	var body: Hitbox = g.get_node("BodyHitbox")
	assert_bool(body.hit(25.0, Vector3.ZERO, Vector3.FORWARD)).is_false()
	assert_bool(body.hit(25.0, Vector3.ZERO, Vector3.FORWARD)).is_false()
	assert_bool(body.hit(25.0, Vector3.ZERO, Vector3.FORWARD)).is_true()
	assert_bool(g.is_dead()).is_true()


func test_one_headshot_kills() -> void:
	var g: Grunt = _spawn_grunt()
	var head: Hitbox = g.get_node("HeadHitbox")
	assert_bool(head.hit(25.0, Vector3.ZERO, Vector3.FORWARD)).is_true()


func test_kill_refills_surge_and_emits() -> void:
	var g: Grunt = _spawn_grunt()
	var surge: Node = Engine.get_main_loop().root.get_node("Surge")
	surge.meter.value = 0.25
	var events: Node = Engine.get_main_loop().root.get_node("GameEvents")
	var killed: Array = []
	var cb: Callable = func(e: Node3D) -> void: killed.append(e)
	events.enemy_killed.connect(cb)
	g.take_hit(100.0, Vector3.ZERO, Vector3.FORWARD, false)
	events.enemy_killed.disconnect(cb)
	assert_float(surge.meter.value).is_equal_approx(0.5, 0.0001)
	assert_int(killed.size()).is_equal(1)
	surge.reset()


func test_hits_after_death_are_ignored() -> void:
	var g: Grunt = _spawn_grunt()
	g.take_hit(100.0, Vector3.ZERO, Vector3.FORWARD, false)
	assert_bool(g.take_hit(100.0, Vector3.ZERO, Vector3.FORWARD, false)).is_false()


func test_shatter_makes_one_shard_per_triangle() -> void:
	var holder: Node3D = auto_free(Node3D.new())
	add_child(holder)
	var part: Node3D = NeonParts.create(BoxMesh.new(), Color.RED, 0.01)
	holder.add_child(part)
	assert_int(Shatter.collect_triangles(holder).size() / 3).is_equal(12)
	var s: Shatter = Shatter.spawn(self, holder, Color.RED, Vector3.ZERO, Vector3.FORWARD)
	assert_int(s.shard_count()).is_equal(12)
	s.queue_free()
