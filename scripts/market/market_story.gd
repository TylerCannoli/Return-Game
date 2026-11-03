extends StoryScript
## The Night Market's story beats (spec 22). ALL LINES ARE PLACEHOLDERS for the user
## to rewrite. Runs beside the level's MissionDirector (which owns objectives and
## checkpoints through FlagConditions):
##   1. arrive from the underpass; shop and cred cards in the square
##   2. ask around: the bartender (Mags) points to the Silva crew at the Volt, Neon Mile
##      (flag market_asked); Juno in the booth offers the side task (her lucky cat on the
##      clinic roof) -> 200 cred, info, and Ironhouse's ally discount (flag ally_juno)
##   3. at the Volt the crew recognises Rhett and it kicks off (flag market_kicked_off):
##      civilians flee, the Silva men turn, more come out of the doors ahead
##   4. fight down the Mile to the Plaza entrance -> end card

const ASKED: String = "market_asked"
const KICKED: String = "market_kicked_off"
## Level-local flags cleared when the level starts fresh (not on a checkpoint reload).
const LEVEL_FLAGS: Array[String] = [ASKED, KICKED, "market_task_offered"]

var _player: Node3D
var _talking: bool = false


func _ready() -> void:
	if MissionDirector.checkpoint <= 0:
		for f: String in LEVEL_FLAGS:
			Progression.set_flag(f, false)
	super()


func run() -> void:
	_player = player_node()
	_connect_people()
	var mile: Commotion = _find("MileCommotion") as Commotion
	if mile != null:
		mile.kicked_off.connect(func(_from: Vector3) -> void: Progression.set_flag(KICKED))
	var square: Commotion = _find("SquareCommotion") as Commotion
	if square != null:
		square.kicked_off.connect(func(_from: Vector3) -> void: _square_kicked_off())
	var cp: int = MissionDirector.checkpoint
	if cp <= 0:
		await _intro()
		await _ask_around()
	if cp <= 2:
		await _volt()
	await _until(func() -> bool: return _mission_step() >= 3)
	await wait(0.8)
	await say("RHETT", "The Plaza. The Zenith's on the far side.", 3.0)


# --- Music: the Volt's speakers take over on the Mile until it kicks off --------------------

const DUCK_DB: float = -20.0
var _duck: float = 0.0
var _last_usec: int = 0


func _process(_delta: float) -> void:
	var now: int = Time.get_ticks_usec()
	var dt: float = minf((now - _last_usec) / 1_000_000.0, 0.1) if _last_usec > 0 else 0.0
	_last_usec = now
	var mile: Commotion = _mile_commotion()
	var on_mile: bool = _pos().z < -92.0 and _pos().z > -176.0 and mile != null and not mile.is_kicked_off
	_duck = move_toward(_duck, DUCK_DB if on_mile else 0.0, dt * (12.0 if on_mile else 30.0))
	var bus: int = AudioServer.get_bus_index(&"Music")
	if bus >= 0:
		AudioServer.set_bus_volume_db(bus, _duck)


func _exit_tree() -> void:
	var bus: int = AudioServer.get_bus_index(&"Music")
	if bus >= 0:
		AudioServer.set_bus_volume_db(bus, 0.0)


var _mile: Commotion = null


func _mile_commotion() -> Commotion:
	if _mile == null or not is_instance_valid(_mile):
		_mile = _find("MileCommotion") as Commotion
	return _mile


# --- Beats ----------------------------------------------------------------------------

func _intro() -> void:
	await wait(1.2)
	await say("RHETT", "Half the city shops here. Somebody saw her.", 3.0)
	await reach(Vector3(0, 0, -36), 2.5)
	tutorial("The Night Market. Nobody's fighting here... yet.", "Silva men are armed but calm. Don't start it.", 6.5)
	if not autoplay:
		await _until(func() -> bool: return _near_shop(9.0))
	tutorial("Shops: walk up to a counter.", "[E]  Browse    -    cred from jobs and from enemies", 6.0)


func _ask_around() -> void:
	if autoplay:
		await _autoplay_use("Bartender")
	await _until(func() -> bool: return Progression.has_flag(ASKED))


func _volt() -> void:
	var crew: Node3D = _find("VoltCrew") as Node3D
	var mile: Commotion = _find("MileCommotion") as Commotion
	var kicked: Callable = func() -> bool: return mile == null or mile.is_kicked_off
	if autoplay and crew != null:
		await reach(crew.global_position + Vector3(3, 0, 8), 2.0)
	await _until(func() -> bool:
		return kicked.call() or (crew != null and _pos().distance_to(crew.global_position) < 11.0))
	if not kicked.call():
		await say("SILVA", "Hey. HEY. Look who it is.", 1.8)
		if not kicked.call():
			Story.say("SILVA", "That's Rhett! Garett said he'd come sniffing. Light him up!", 2.6)
			await wait(0.6)
		if mile != null:
			mile.kick_off(crew.global_position if crew != null else _pos())
	tutorial("It's kicked off. The crowd runs; the Silvas don't.", "More are coming out of the doors ahead", 6.0)
	await wait(2.0)
	await say("RHETT", "So much for asking nicely.", 2.2)


func _square_kicked_off() -> void:
	await wait(0.6)
	Story.say("RHETT", "So much for keeping it quiet.", 2.2)


# --- The bar ------------------------------------------------------------------------------

func _connect_people() -> void:
	var mags: Interactable = _find("Bartender") as Interactable
	if mags != null:
		mags.used.connect(func(_by: Node3D) -> void: _talk_mags(mags))
	var juno: Interactable = _find("Juno") as Interactable
	if juno != null:
		juno.used.connect(func(_by: Node3D) -> void: _talk_juno(juno))
	var cat: Collectible = _find("LuckyCat") as Collectible
	if cat != null:
		cat.set_active(Progression.has_flag("market_task_offered") and not cat.is_done())
		cat.taken.connect(func(_id: String) -> void:
			if juno != null:
				juno.prompt = "GIVE JUNO THE CAT"
			tutorial("Got Juno's lucky cat.", "Take it back to her in the bar", 5.0))
		if juno != null and cat.is_done() and not Progression.has_flag("ally_juno"):
			juno.prompt = "GIVE JUNO THE CAT"


func _talk_mags(mags: Interactable) -> void:
	if _talking:
		return
	_talking = true
	mags.enabled = false
	if not Progression.has_flag(ASKED):
		await say("MAGS", "You look like a man who lost a fight with a truck.", 2.8)
		await say("RHETT", "A little girl. Yellow coat. Silva men brought her through tonight.", 3.4)
		await say("MAGS", "...No girl in here. But Silva cars were parked on the Neon Mile two hours ago.", 3.6)
		await say("MAGS", "Their crew holds court outside the Volt. They don't like questions.", 3.2)
		await say("RHETT", "They'll like mine less.", 2.0)
		await say("MAGS", "Juno's in the back booth. She's been asking for someone with your... reputation.", 3.6)
		Progression.set_flag(ASKED)
		mags.prompt = "TALK TO MAGS"
	else:
		await say("MAGS", "The Volt. Neon Mile, through the north gate. Go on, before I change my mind.", 3.4)
	mags.enabled = true
	_talking = false


func _talk_juno(juno: Interactable) -> void:
	if _talking:
		return
	_talking = true
	juno.enabled = false
	var cat: Collectible = _find("LuckyCat") as Collectible
	if Progression.has_flag("ally_juno"):
		await say("JUNO", "Ironhouse knows you're with me. Spend it well.", 2.6)
	elif Progression.has_collected("lucky_cat"):
		await say("JUNO", "My cat! You actually climbed up there.", 2.6)
		await say("JUNO", "The chip's still in it. Here, two hundred, as promised.", 3.0)
		Progression.add_cred(200)
		await say("JUNO", "And for free: the Silvas moved a kid up to the Zenith tonight. Garett's own car.", 3.8)
		await say("JUNO", "Tell Ironhouse you're with me. Twenty percent off.", 2.8)
		Progression.set_flag("ally_juno")
		Progression.set_flag("intel_zenith")
		juno.prompt = "TALK TO JUNO"
		tutorial("Juno is your ally.", "20% off at Ironhouse Arms    +200 cred", 6.0)
	elif not Progression.has_flag("market_task_offered"):
		await say("JUNO", "Rhett. THE Rhett. I need a favour, and you look like you need friends.", 3.6)
		await say("JUNO", "My courier ran from Silva boys and stashed my lucky cat on the noodle-house roof.", 3.6)
		await say("JUNO", "Stairs in the back alley, north-east corner of the square. There's a chip inside it.", 3.4)
		await say("JUNO", "Bring it back and I'll make it worth your while.", 2.6)
		Progression.set_flag("market_task_offered")
		if cat != null:
			cat.set_active(true)
		juno.prompt = "TALK TO JUNO"
		tutorial("Side task: find Juno's lucky cat.", "The noodle-house roof  -  stairs in the north-east back alley", 7.0)
	else:
		await say("JUNO", "The noodle-house roof. Stairs in the back alley. Go on.", 2.6)
	juno.enabled = true
	_talking = false


# --- Autoplay (headless checks) ----------------------------------------------------------

## Walks the player to an Interactable and uses it, then waits for the talk to end.
func _autoplay_use(node_name: String) -> void:
	var it: Interactable = _find(node_name) as Interactable
	if it == null or _player == null:
		return
	_player.global_position = it.global_position + it.global_basis.z * 1.2
	await get_tree().physics_frame
	it.use(_player)
	await _until(func() -> bool: return not _talking)


# --- helpers -----------------------------------------------------------------------------

func tutorial(title: String, keys: String, seconds: float) -> void:
	GameEvents.tutorial_shown.emit(title, keys, seconds)


func _until(cond: Callable) -> void:
	while not cond.call():
		await get_tree().process_frame


func _pos() -> Vector3:
	return _player.global_position if is_instance_valid(_player) else Vector3.ZERO


func _find(n: String) -> Node:
	var found: Node = get_tree().current_scene.find_child(n, true, false)
	if found == null or found.is_queued_for_deletion():
		return null
	return found


func _near_shop(r: float) -> bool:
	for s: Node in get_tree().get_nodes_in_group("shop_counters"):
		if (s as Node3D).global_position.distance_to(_pos()) < r:
			return true
	return false


func _mission_step() -> int:
	var d: MissionDirector = _find("Director") as MissionDirector
	return d.index if d != null else 0
