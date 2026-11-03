extends GdUnitTestSuite
## The Night Market's systems (docs/specs/22-market.md): the Progression wallet and shop
## purchases, neutral -> hostile grunts, crowd panic and the Commotion that ties them.

const ARSENAL_SCENE: PackedScene = preload("res://scenes/player/arsenal.tscn")
const GRUNT_SCENE: PackedScene = preload("res://scenes/enemies/grunt.tscn")


func before_test() -> void:
	Progression.reset()


func after_test() -> void:
	Progression.reset()


func _arsenal(loadout: Array[String]) -> Arsenal:
	var cam: Camera3D = Camera3D.new()
	add_child(cam)
	auto_free(cam)
	var a: Arsenal = ARSENAL_SCENE.instantiate()
	a.loadout = loadout
	a.process_mode = Node.PROCESS_MODE_DISABLED
	cam.add_child(a)
	return a


func _grunt(pos: Vector3, bystander: bool = false) -> Grunt:
	var g: Grunt = GRUNT_SCENE.instantiate()
	g.neutral = true
	g.bystander = bystander
	add_child(g)
	auto_free(g)
	g.global_position = pos
	return g


func _crowd(pts: Array[Vector3], links: Array[int], exits: Array[int], people: Array[Vector3]) -> Crowd:
	var c: Crowd = Crowd.new()
	c.points = PackedVector3Array(pts)
	c.links = PackedInt32Array(links)
	c.exits = PackedInt32Array(exits)
	for p: Vector3 in people:
		var cp: CrowdPerson = CrowdPerson.new()
		cp.position = p
		c.add_child(cp)
	add_child(c)
	auto_free(c)
	return c


func _physics(n: int = 2) -> void:
	for i: int in n:
		await get_tree().physics_frame


# --- Wallet and shops -------------------------------------------------------------------

func test_wallet_spends_only_what_it_has() -> void:
	assert_int(Progression.cred).is_equal(Progression.START_CRED)
	assert_bool(Progression.spend(Progression.START_CRED + 1)).is_false()
	assert_int(Progression.cred).is_equal(Progression.START_CRED)
	assert_bool(Progression.spend(50)).is_true()
	Progression.add_cred(20)
	assert_int(Progression.cred).is_equal(Progression.START_CRED - 30)


func test_buying_a_bionic_takes_cred_once() -> void:
	var price: int = ShopCatalog.price("quick_hands", "bionics")
	assert_bool(ShopCatalog.buy("quick_hands", "bionics")).is_true()
	assert_int(Progression.cred).is_equal(Progression.START_CRED - price)
	assert_int(Progression.level_of("quick_hands")).is_equal(1)
	assert_float(Progression.reload_scale()).is_equal_approx(0.8, 0.001)
	assert_str(ShopCatalog.block_reason("quick_hands", "bionics")).is_equal("INSTALLED")
	assert_bool(ShopCatalog.buy("quick_hands", "bionics")).is_false()
	assert_int(Progression.cred).is_equal(Progression.START_CRED - price)


func test_buying_a_weapon_gives_it_to_the_arsenal() -> void:
	var a: Arsenal = _arsenal(["pistol"])
	assert_str(ShopCatalog.block_reason("rifle", "arms", a)).is_equal("NO CRED")  # 250 < 300
	assert_bool(ShopCatalog.buy("rifle", "arms", a)).is_false()
	Progression.add_cred(100)
	assert_bool(ShopCatalog.buy("rifle", "arms", a)).is_true()
	assert_bool(a.has_weapon("rifle")).is_true()
	assert_bool(Progression.weapons.has("rifle")).is_true()
	assert_str(ShopCatalog.block_reason("rifle", "arms", a)).is_equal("OWNED")


func test_ally_discount_applies_at_the_arms_dealer_only() -> void:
	assert_int(ShopCatalog.price("rifle", "arms")).is_equal(300)
	Progression.set_flag(ShopCatalog.DISCOUNT_FLAG)
	assert_int(ShopCatalog.price("rifle", "arms")).is_equal(240)
	assert_int(ShopCatalog.price("surge_cell", "bionics")).is_equal(350)


func test_surge_cell_adds_a_second_of_surge() -> void:
	Progression.add_cred(200)
	assert_float(Progression.bonus_surge()).is_equal(0.0)
	assert_bool(ShopCatalog.buy("surge_cell", "bionics")).is_true()
	assert_float(Progression.bonus_surge()).is_equal(1.0)


func test_shop_ui_buys_and_pauses() -> void:
	Progression.add_cred(500)
	var ui: ShopUI = ShopUI.open_shop(self, "bionics", "TEST", "", Color.CYAN)
	assert_bool(get_tree().paused).is_true()
	assert_bool(ui.buy(0)).is_true()
	assert_int(Progression.level_of("vital_weave")).is_equal(1)
	assert_bool(ui.buy(0)).is_false()  # installed
	ui.close()
	assert_bool(get_tree().paused).is_false()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


# --- Neutral grunts -----------------------------------------------------------------------

func test_neutral_grunt_ignores_gunfire_until_provoked() -> void:
	var g: Grunt = _grunt(Vector3(0, 0, -3))
	await _physics()
	assert_bool(g.is_neutral()).is_true()
	GameEvents.noise_made.emit(g.global_position, 18.0)
	await _physics()
	assert_bool(g.is_neutral()).is_true()
	assert_bool(g.is_alert()).is_false()
	g.provoke()
	assert_bool(g.is_alert()).is_true()
	assert_bool(g.is_neutral()).is_false()


func test_hitting_a_neutral_turns_it_hostile() -> void:
	var g: Grunt = _grunt(Vector3(0, 0, -3))
	await _physics()
	g.take_hit(1.0, g.global_position + Vector3.UP, Vector3.FORWARD, false)
	assert_bool(g.is_alert()).is_true()
	assert_bool(g.is_fleeing()).is_false()


func test_bystander_runs_instead_of_fighting() -> void:
	var g: Grunt = _grunt(Vector3(0, 0, -3), true)
	await _physics()
	g.provoke()
	assert_bool(g.is_fleeing()).is_true()


func test_squad_of_neutrals_turns_together() -> void:
	var sq: Squad = Squad.new()
	sq.alert_delay = 0.05
	var a: Grunt = GRUNT_SCENE.instantiate()
	var b: Grunt = GRUNT_SCENE.instantiate()
	for g: Grunt in [a, b]:
		g.neutral = true
		sq.add_child(g)
	add_child(sq)
	auto_free(sq)
	a.global_position = Vector3(0, 0, -4)
	b.global_position = Vector3(2, 0, -4)
	await _physics()
	a.take_hit(1.0, a.global_position, Vector3.FORWARD, false)  # Rhett hits one
	await _physics(12)
	assert_bool(sq.is_alerted()).is_true()
	assert_bool(b.is_alert()).is_true()


# --- Crowds -------------------------------------------------------------------------------

func test_crowd_flees_to_the_exit_away_from_the_threat() -> void:
	var c: Crowd = _crowd([Vector3(-20, 0, 0), Vector3(0, 0, 0), Vector3(20, 0, 0)], [0, 1, 1, 2], [0, 2], [])
	var path: PackedVector3Array = c.flee_path(Vector3(1, 0, 0), Vector3(15, 0, 0))
	assert_float(path[path.size() - 1].x).is_less(-18.0)
	path = c.flee_path(Vector3(-1, 0, 0), Vector3(-15, 0, 0))
	assert_float(path[path.size() - 1].x).is_greater(18.0)


func test_crowd_panics_and_clears() -> void:
	var c: Crowd = _crowd([Vector3(-12, 0, 0), Vector3(0, 0, 0), Vector3(12, 0, 0)], [0, 1, 1, 2], [0, 2],
		[Vector3(1, 0, 1), Vector3(-2, 0, 0), Vector3(3, 0, -1)])
	await _physics()
	assert_int(c.remaining()).is_equal(3)
	var cleared: Array = []
	c.cleared.connect(func() -> void: cleared.append(true))
	c.panic(Vector3(0, 0, 5))
	assert_bool(c.is_panicked).is_true()
	for p: CrowdPerson in c.people:
		assert_bool(p.is_fleeing()).is_true()
	for i: int in 120:  # 12 s of world time
		for p: CrowdPerson in c.people:
			p.tick(0.1)
	assert_int(c.remaining()).is_equal(0)
	assert_bool(cleared.is_empty()).is_false()


func test_walker_wanders_the_lane_graph() -> void:
	var c: Crowd = Crowd.new()
	c.points = PackedVector3Array([Vector3(0, 0, 0), Vector3(0, 0, -10), Vector3(10, 0, -10)])
	c.links = PackedInt32Array([0, 1, 1, 2])
	var w: CrowdPerson = CrowdPerson.new()
	w.role = "walk"
	w.start_edge = Vector2i(0, 1)
	c.add_child(w)
	add_child(c)
	auto_free(c)
	var start: Vector3 = w.global_position
	for i: int in 20:
		w.tick(0.1)
	assert_float(w.global_position.distance_to(start)).is_greater(1.5)
	assert_float(w.global_position.z).is_less(-1.0)


func test_commotion_kicks_off_on_gunfire_inside_its_bounds() -> void:
	var c: Crowd = _crowd([Vector3(-12, 0, 0), Vector3(12, 0, 0)], [0, 1], [0, 1], [Vector3(0, 0, 0)])
	var by: Grunt = _grunt(Vector3(4, 0, -4), true)
	var com: Commotion = Commotion.new()
	com.bounds = AABB(Vector3(-10, -2, -10), Vector3(20, 10, 20))
	add_child(com)
	auto_free(com)
	com.crowds = [com.get_path_to(c)]
	com.bystanders = [com.get_path_to(by)]
	await _physics()
	GameEvents.noise_made.emit(Vector3(50, 0, 0), 18.0)  # outside: nothing
	assert_bool(com.is_kicked_off).is_false()
	GameEvents.noise_made.emit(Vector3(1, 1, 1), 18.0)
	assert_bool(com.is_kicked_off).is_true()
	assert_bool(c.is_panicked).is_true()
	assert_bool(by.is_fleeing()).is_true()
