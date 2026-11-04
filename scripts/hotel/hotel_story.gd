class_name HotelStory
extends StoryScript
## The Zenith Hotel and Garett's penthouse (spec 23 scene 2, notes in docs/specs/23b-hotel.md).
## ALL LINES ARE PLACEHOLDERS for the user to rewrite. Runs beside the level's MissionDirector
## (which owns objectives, doors, lifts and checkpoints):
##   1. Rhett is just inside the doors; the lobby is held. A beat, then it kicks off (the guests
##      run, the holders turn, more come out of the doors ahead).
##   2. The service lift (power cut at twelve), floor 12, the scenic lift: arriving at the Aurora
##      kicks off Garett's gala (the guests run, security comes out of the kitchen).
##   3. Garett's lift to the penthouse: the music drops out. The room is empty. Rena's bow on the
##      couch, her soft yellow the only warm colour in the room. [E] -> Rhett's moment (a
##      third-person shot), then the radio on the coffee table: they moved her across the sky
##      bridge to PRISM. The bridge door opens (flag hotel_bow_found -> the mission step).

const BOW_FLAG: String = "hotel_bow_found"
## Level-local flags cleared when the level starts fresh (not on a checkpoint reload).
const LEVEL_FLAGS: Array[String] = [BOW_FLAG]
## Her yellow (the wake scene's seat belt, spec 10), soft.
const RENA_YELLOW: Color = Color(1.0, 0.9, 0.5)
## Mission step indices (tools/gen_hotel.py `steps`).
const STEP_FIND_RENA: int = 8
## Rhett's look for the third-person shot (DECISIONS #32, as in PrologueStory).
const RHETT_COLOR: Color = Color(0.45, 0.85, 1.0)
const RHETT_COAT: Color = Color(0.55, 0.48, 0.78)
## The wide shot of the moment: camera position and look-at, relative to the bow spot.
const SHOT_FROM: Vector3 = Vector3(3.6, 1.9, -4.2)
const SHOT_LOOK: Vector3 = Vector3(-0.6, 0.9, 1.6)
## The bow's facing in the gear piece (tools/blender/build_gear.py `face`, Blender -> Godot axes).
const BOW_FACE: Vector3 = Vector3(-0.3, 0.5, -0.8)

## The moment is over and the bridge is open (tests and autoplay checks read this).
var moment_done: bool = false

var _player: Node3D
var _head: Node3D
var _bow: Node3D
var _bow_light: OmniLight3D
var _radio: Node3D
var _radio_led: Node3D
var _radio_loop: AudioStreamPlayer3D
var _double: Node3D
var _cam: Camera3D


func _ready() -> void:
	if MissionDirector.checkpoint <= 0:
		for f: String in LEVEL_FLAGS:
			Progression.set_flag(f, false)
	super()


func run() -> void:
	_player = player_node()
	_head = _player.find_child("Head", true, false) as Node3D if _player != null else null
	_connect_lifts()
	_build_props()
	_watch("AuroraEncounter", "AuroraCommotion")
	var cp: int = MissionDirector.checkpoint
	if cp > 0:
		_settle_crowd("LobbyGuests", Vector3(0, 0, -2))
	if cp > 4:
		_settle_crowd("GalaGuests", Vector3(-20, 84, -2))
	if cp >= STEP_FIND_RENA:
		Music.stop(0.5)
	if cp <= 0:
		await _lobby()
	await _until(func() -> bool: return _mission_step() >= STEP_FIND_RENA)
	if Progression.has_flag(BOW_FLAG):
		_take_bow_instantly()
		return
	await _penthouse()


# --- 1. The lobby ---------------------------------------------------------------------------

func _lobby() -> void:
	var com: Commotion = _find("LobbyCommotion") as Commotion
	await wait(0.9)
	tutorial("The Zenith. Garett's hotel.", "Fight your way up to the penthouse", 5.0)
	Story.say("RHETT", "Garett. I'm coming up.", 2.2)
	var t0: int = Time.get_ticks_msec()
	await _until(func() -> bool:
		return com == null or com.is_kicked_off or Time.get_ticks_msec() - t0 > 2600 \
			or _pos().z < -6.0)
	# Only when Rhett is actually in the lobby (dev tools drop the player on other floors).
	if com != null and not com.is_kicked_off and _pos().y < 10.0:
		com.kick_off(_pos())


# --- 2. Lift arrivals ---------------------------------------------------------------------------

func _connect_lifts() -> void:
	var service: Elevator = _find("ServiceLift") as Elevator
	if service != null:
		service.arrived.connect(func(i: int) -> void:
			if i == 1:
				Chatter.play(self, ["RADIO|Power's cut. He's stuck on twelve.", "RHETT|Then I'll walk."], "RADIO", 0.8))
	var glass: Elevator = _find("GlassLift") as Elevator
	if glass != null:
		glass.arrived.connect(func(i: int) -> void:
			if i == 1:
				_aurora_arrival())
	var priv: Elevator = _find("PrivateLift") as Elevator
	if priv != null:
		priv.departed.connect(func(_i: int) -> void: Music.stop(6.0))
		priv.arrived.connect(func(i: int) -> void:
			if i == 1:
				_penthouse_arrival())


## If a fight starts before its story beat (e.g. Rhett walks straight into the trigger), its
## Commotion follows: the guests run as soon as the first door opens.
func _watch(encounter_name: String, commotion_name: String) -> void:
	var enc: WaveSpawner = _find(encounter_name) as WaveSpawner
	var com: Commotion = _find(commotion_name) as Commotion
	if enc == null or com == null:
		return
	while is_instance_valid(com) and not com.is_kicked_off and not enc.is_done():
		if enc.alive_count() > 0:
			com.kick_off(_pos())
			return
		await wait(0.25)


func _aurora_arrival() -> void:
	await wait(0.5)
	var com: Commotion = _find("AuroraCommotion") as Commotion
	if com == null or com.is_kicked_off:
		return
	Story.say("SECURITY", "Sir- sir! This is a private event!", 1.8)
	await wait(1.1)
	if not com.is_kicked_off:
		com.kick_off(_pos())


func _penthouse_arrival() -> void:
	Music.stop(2.0)
	await wait(2.4)
	await say("RHETT", "...Rena?", 2.0)


# --- 3. The penthouse ---------------------------------------------------------------------------

func _penthouse() -> void:
	if _bow == null:
		return
	var at: Vector3 = _bow.global_position
	# From in front of the couch (between it and the coffee table), not from behind it.
	await interact(Vector3(at.x, at.y - 0.3, at.z + 1.3), 1.8, "Her bow")
	_lock(true)
	Story.set_prompt("")
	await _look_at(_bow.global_position, 1.2)
	await wait(0.6)
	await say("RHETT", "...Her bow.", 2.2)
	_hold_bow()
	await wait(0.8)
	await say("RHETT", "She was here. She was right here.", 2.8)
	# The wide shot: Rhett at the couch, the Plaza far below through the glass.
	_wide_shot(true)
	await wait(3.2)
	await say("RHETT", "I'm close, kiddo. Hold on.", 2.6)
	await wait(0.6)
	_wide_shot(false)
	# The radio on the coffee table.
	await _radio_talk()
	_show_screen()
	await wait(0.6)
	await say("RHETT", "PRISM.", 1.6)
	Progression.set_flag(BOW_FLAG)
	moment_done = true
	_pocket_bow()
	_lock(false)
	tutorial("The sky bridge.", "They took her across to PRISM", 5.5)


func _radio_talk() -> void:
	if _radio != null:
		_radio_loop = Sfx.play_loop_3d("radio_loop", _radio, -14.0, 3.0)
	_set_led(true)
	var lines: Array[String] = [
		"RADIO|...Zenith, this is PRISM. The package is across. Seal the bridge behind us.",
		"RADIO|Copy. And the bow?",
		"RADIO|Mister Silva says leave it. He wants him to find it.",
		"GARETT|You found it, then. She asked for you, Rhett. Twice.",
		"GARETT|Come across the bridge. We'll talk like old friends.",
	]
	await Chatter.play(self, lines, "RADIO", 0.4)
	await wait(0.4)
	_set_led(false)
	if _radio_loop != null:
		Sfx.stop_loop(_radio_loop, 1.2)
		_radio_loop = null


## Rhett pockets the bow: the arm drops away and the gun comes back up.
func _pocket_bow() -> void:
	var arsenal: Arsenal = _player.find_child("Arsenal", true, false) as Arsenal if _player != null else null
	if arsenal != null and arsenal.is_holding():
		arsenal.release_item(true)
		Sfx.play("cloth", -6.0)


## Checkpoint resume past the moment: the bow is already in Rhett's pocket.
func _take_bow_instantly() -> void:
	if _bow != null:
		_bow.visible = false
	moment_done = true
	_show_screen()


# --- Props built in code: the bow, the radio, the desk screen -----------------------------------

func _build_props() -> void:
	var spot: Node3D = _find("BowSpot") as Node3D
	if spot != null:
		_bow = make_bow(spot, 2.4)
		# Lay it on the cushion with its loops facing up (the piece faces forward-left on the head).
		_bow.quaternion = Quaternion(BOW_FACE.normalized(), Vector3.UP)
		# A faint warm glow on the cushion: hers is the only warm light in the room.
		_bow_light = OmniLight3D.new()
		_bow_light.light_color = RENA_YELLOW
		_bow_light.light_energy = 0.3
		_bow_light.omni_range = 1.4
		_bow_light.shadow_enabled = false
		_bow_light.position = Vector3(0, 0.15, 0)
		spot.add_child(_bow_light)
	var rs: Node3D = _find("RadioSpot") as Node3D
	if rs != null:
		_radio = Node3D.new()
		_radio.name = "Radio"
		rs.add_child(_radio)
		var body: BoxMesh = BoxMesh.new()
		body.size = Vector3(0.07, 0.04, 0.16)
		_radio.add_child(NeonParts.create(body, Color(0.75, 0.8, 1.0), 0.004))
		var ant: BoxMesh = BoxMesh.new()
		ant.size = Vector3(0.012, 0.012, 0.1)
		var a: Node3D = NeonParts.create(ant, Color(0.75, 0.8, 1.0), 0.003)
		a.position = Vector3(0.02, 0.0, -0.12)
		_radio.add_child(a)
		var led: BoxMesh = BoxMesh.new()
		led.size = Vector3(0.015, 0.008, 0.015)
		var ln: Node3D = NeonParts.create(led, Color(0.4, 0.6, 1.0), 0.004, NeonParts.LINE_MATERIAL)
		ln.position = Vector3(-0.02, 0.022, -0.05)
		_radio.add_child(ln)
		_radio_led = ln


## Rena's hair bow (gear piece "Bow", tools/blender/build_gear.py) as a loose object: the
## piece centred on its own bounds under a holder at [param parent], scaled up a little.
static func make_bow(parent: Node3D, scale_by: float) -> Node3D:
	var holder: Node3D = Node3D.new()
	holder.name = "RenaBow"
	holder.add_to_group("dynamic")
	parent.add_child(holder)
	var inner: Node3D = Node3D.new()
	holder.add_child(inner)
	var nodes: Array[Node3D] = Outfit.attach({"Head": inner}, "Bow", RENA_YELLOW * 1.3, 1.0)
	for n: Node3D in nodes:
		var mi: MeshInstance3D = n as MeshInstance3D
		if mi != null and mi.mesh != null:
			mi.position = -mi.mesh.get_aabb().get_center()
	holder.scale = Vector3.ONE * scale_by
	return holder


## The bow held up to Rhett's eyes: its face turned toward the camera, a slight tilt.
static func bow_in_hand_basis() -> Basis:
	var face: Basis = Basis(Quaternion(BOW_FACE.normalized(), Vector3.BACK))
	return (Basis(Vector3.BACK, deg_to_rad(-12.0)) * face).scaled(Vector3.ONE * 0.55)


func _hold_bow() -> void:
	if _bow == null or _player == null:
		return
	var cam: Camera3D = _player.find_child("Camera", true, false) as Camera3D
	if cam == null:
		return
	if _bow_light != null:
		_bow_light.visible = false
	var arsenal: Arsenal = _player.find_child("Arsenal", true, false) as Arsenal
	if arsenal == null:
		return
	# In his left fist, the loops standing up out of it, turned to face him.
	arsenal.hold_item(_bow, bow_in_hand_basis())


func _show_screen() -> void:
	var at: Node3D = _find("DeskScreen") as Node3D
	if at == null or at.get_node_or_null("BridgeCam") != null:
		return
	var l: Label3D = Label3D.new()
	l.name = "BridgeCam"
	l.text = "CAM 31-B  .  SKY BRIDGE\nTRANSFER LOGGED  23:41\nZENITH  >>  PRISM"
	l.font_size = 40
	l.pixel_size = 0.006
	l.modulate = Color(0.55, 0.75, 1.0) * 2.0
	l.shaded = false
	l.double_sided = false
	l.outline_size = 0
	at.add_child(l)


func _set_led(on: bool) -> void:
	if _radio_led != null:
		NeonParts.set_param_recursive(_radio_led, &"line_color", Color(0.5, 0.75, 1.0) * (3.0 if on else 0.3))


# --- Camera and Rhett's stand-in ------------------------------------------------------------------

func _wide_shot(on: bool) -> void:
	if not on:
		if _double != null:
			_double.visible = false
		if _cam != null and _cam.current:
			_cam.clear_current(false)
		var pcam: Camera3D = _player.find_child("Camera", true, false) as Camera3D if _player != null else null
		if pcam != null:
			pcam.make_current()
		if _bow != null:
			_bow.visible = true
		return
	if _player == null:
		return
	if _double == null:
		_double = Node3D.new()
		_double.name = "RhettDouble"
		_double.add_to_group("dynamic")
		add_child(_double)
		var piv: Dictionary = NeonMannequin.build(_double, RHETT_COLOR)
		for piece: String in ["Duster", "TallCollar", "Fedora"]:
			Outfit.attach(piv, piece, RHETT_COAT, 0.8)
		var rig: NeonRig = NeonMannequin.rig_of(piv)
		if rig != null:
			rig.set_base(&"idle", 0.0)
		var hand: Node3D = piv.get("HandL") as Node3D
		if hand != null:
			var b: Node3D = make_bow(hand, 1.1)
			b.position = Vector3(0.0, -0.08, -0.04)
	_double.visible = true
	_double.global_position = Vector3(_player.global_position.x, _player.global_position.y, _player.global_position.z)
	_double.rotation.y = _player.rotation.y
	if _bow != null:
		_bow.visible = false
	if _cam == null:
		_cam = Camera3D.new()
		_cam.fov = 58.0
		_cam.far = 1200.0
		add_child(_cam)
	var base: Vector3 = _player.global_position
	_cam.global_position = base + SHOT_FROM
	_cam.look_at(base + SHOT_LOOK)
	_cam.make_current()
	# A slow push toward Rhett (real time).
	var tw: Tween = create_tween().set_ignore_time_scale(true)
	tw.tween_property(_cam, "global_position", base + SHOT_FROM * 0.82, 3.6 / (autoplay_speed if autoplay else 1.0))


func _lock(on: bool) -> void:
	if _player == null:
		return
	_player.set("move_locked", on)
	_player.set("look_locked", on)
	_player.set("invulnerable", on)


func _look_at(at: Vector3, seconds: float) -> void:
	if _player == null or _head == null:
		return
	var eye: Vector3 = _head.global_position
	var d: Vector3 = at - eye
	var yaw: float = atan2(-d.x, -d.z)
	var pitch: float = atan2(d.y, Vector2(d.x, d.z).length())
	var tw: Tween = create_tween().set_ignore_time_scale(true).set_parallel(true)
	tw.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	tw.tween_property(_player, "rotation:y", _player.rotation.y + wrapf(yaw - _player.rotation.y, -PI, PI), seconds)
	tw.tween_property(_head, "rotation:x", pitch, seconds)
	await tw.finished


# --- helpers ------------------------------------------------------------------------------------

func _settle_crowd(node_name: String, from: Vector3) -> void:
	var c: Crowd = _find(node_name) as Crowd
	if c != null:
		c.panic(from)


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


func _mission_step() -> int:
	var d: MissionDirector = _find("Director") as MissionDirector
	return d.index if d != null else 0
