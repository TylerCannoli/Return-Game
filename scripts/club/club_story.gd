extends StoryScript
## The sky bridge, PRISM and the roof (spec 23 scene 3, notes in docs/specs/23c-club.md).
## ALL LINES ARE PLACEHOLDERS for the user to rewrite. Runs beside the level's
## MissionDirector (objectives, checkpoints, doors):
##   1. out of Garett's penthouse onto the glass bridge; Silva men hold the far end
##   2. into PRISM's upper level: the club in full swing, Silva men in the crowd; one
##      recognises Rhett and it kicks off upstairs (flag club_kicked_off)
##   3. the VIP lounges (Garett's lieutenant), the grand stair down to the floor, where it
##      kicks off again: the crowd runs, the house lights come up, the DJ plays on
##   4. back of house, the stairwell, the roof: Garett's helicopter lifts off
##   5. the jump (JumpAssist), the landing, the end card
## Dev args (after "--"): club_cp=N starts at checkpoint N; club_jump runs the jump by itself.

const KICKED: String = "club_kicked_off"
const STEP_ROOF: int = 6
const STEP_JUMP: int = 7

var _player: Node3D
var _heli: ClubHelicopter
var _jump: JumpAssist
var _beat: ClubBeat
var _sound: ClubSound


func _ready() -> void:
	for a: String in OS.get_cmdline_user_args():
		if a.begins_with("club_cp="):
			MissionDirector.checkpoint = a.substr(8).to_int()
	if MissionDirector.checkpoint <= 0:
		Progression.set_flag(KICKED, false)
	super()


func run() -> void:
	_player = player_node()
	_heli = _find("Helicopter") as ClubHelicopter
	_jump = _find("JumpAssist") as JumpAssist
	_beat = _find("ClubBeat") as ClubBeat
	_sound = _find("ClubSound") as ClubSound
	var upper: Commotion = _find("UpperCommotion") as Commotion
	if upper != null:
		upper.kicked_off.connect(func(_from: Vector3) -> void: Progression.set_flag(KICKED))
	var floor_c: Commotion = _find("FloorCommotion") as Commotion
	if floor_c != null:
		floor_c.kicked_off.connect(func(_from: Vector3) -> void: _floor_kicked_off())
	var vip: Squad = _find("VipSquad") as Squad
	if vip != null:
		for g: Node in vip.get_children():
			if g is Grunt:
				(g as Grunt).alerted.connect(func(_g: Grunt) -> void: _vip_alerted(), CONNECT_ONE_SHOT)
	if _jump != null:
		_jump.leap_started.connect(func() -> void:
			if _sound != null:
				_sound.leaping = true)
		_jump.missed.connect(func() -> void: Story.say("RHETT", "Again. Faster.", 1.6))
	# The bridge and roof guards stand calm (no physics) until their trigger, a hit, or gunfire nearby.
	GameEvents.noise_made.connect(_on_noise)
	var cp: int = MissionDirector.checkpoint
	if cp >= STEP_JUMP and _heli != null:
		_heli.hover_now()
	if cp >= 1:
		Progression.set_flag(KICKED, cp >= 2)
	if OS.get_cmdline_user_args().has("club_jump"):
		_dev_jump.call_deferred()
	if cp <= 0:
		await _bridge()
	if cp <= 1:
		await _arrival()
	if cp <= 4:
		_watch_floor()
	if cp <= 5:
		await _until(func() -> bool: return _mission_step() >= STEP_ROOF)
		await say("RHETT", "Rotors. He's on the roof.", 2.2)
	if cp <= STEP_ROOF:
		await _roof()
	await _until(func() -> bool: return _jump != null and _jump.is_done())
	await _aboard()


func _process(_delta: float) -> void:
	# Falling off the building: dead (the roof's launch lane has its own gentle reset).
	if _player != null and is_instance_valid(_player) and _player.global_position.y < 100.0 \
			and _player.has_method("take_damage") and not _player.call("is_dead"):
		_player.call("take_damage", 1000.0, _player.global_position)


func _on_noise(pos: Vector3, _radius: float) -> void:
	var sq: String = ""
	if pos.x < 36.0 and pos.y > 118.0 and pos.y < 126.0:
		sq = "BridgeSquad"
	elif pos.y > 127.0:
		sq = "RoofSquad"
	var squad: Squad = _find(sq) as Squad if sq != "" else null
	if squad != null and not squad.is_alerted() and not squad.is_done():
		squad.start()


# --- Beats -------------------------------------------------------------------------------

func _bridge() -> void:
	await wait(1.0)
	await say("RHETT", "The bridge to the other tower. PRISM.", 2.4)
	tutorial("The Zenith Skywalk. 120 metres up.", "Silva men hold the far end. Use the planters.", 6.0)
	var squad: Squad = _find("BridgeSquad") as Squad
	await _until(func() -> bool: return squad == null or squad.is_alerted() or squad.is_done())
	await wait(0.4)
	Story.say("RHETT", "Where is she?!", 1.6)
	await _until(func() -> bool: return squad == null or squad.is_done())
	await wait(0.6)
	await say("RHETT", "Music. Of course he'd hide her in a club.", 2.8)


func _arrival() -> void:
	await reach(Vector3(40.0, 120.0, 0.0), 2.0)
	tutorial("PRISM.", "Silva men are in the crowd. Calm, until they see you.", 6.0)
	var lookout: Node3D = _find("Lookout") as Node3D
	var upper: Commotion = _find("UpperCommotion") as Commotion
	var kicked: Callable = func() -> bool: return upper == null or upper.is_kicked_off
	if autoplay:
		await reach(Vector3(49.0, 120.0, -12.0), 1.0)
	await _until(func() -> bool:
		return kicked.call() or _pos().x > 49.5 or (lookout != null and is_instance_valid(lookout)
			and _pos().distance_to(lookout.global_position) < 9.0))
	if not kicked.call():
		await say("SILVA", "...Wait. That's Rhett. From the bridge feed.", 2.0)
		if not kicked.call():
			Story.say("SILVA", "He's here! Upstairs! Light him up!", 2.2)
			await wait(0.5)
		if upper != null:
			upper.kick_off(lookout.global_position if lookout != null and is_instance_valid(lookout) else _pos())
	tutorial("It's kicked off upstairs.", "The floor below hasn't noticed. Yet.", 5.0)
	await wait(1.5)
	await say("RHETT", "Rena! RENA!", 1.6)


## It kicks off on the floor once Rhett is down there (or makes noise there).
func _watch_floor() -> void:
	var floor_c: Commotion = _find("FloorCommotion") as Commotion
	await _until(func() -> bool:
		return floor_c == null or floor_c.is_kicked_off or (_pos().y < 113.6 and _pos().x > 42.0 and _pos().x < 88.0
			and _pos().z > -20.0 and _pos().z < 20.0))
	if floor_c != null and not floor_c.is_kicked_off:
		await say("SILVA", "There! On the stairs!", 1.4)
		floor_c.kick_off(_pos())


func _vip_alerted() -> void:
	Story.say("SILVA", "Garett said you'd make it this far. He bet against it.", 2.8)


func _floor_kicked_off() -> void:
	if _beat != null:
		_beat.panic()
	if _mission_step() > 4:
		return
	await wait(0.5)
	tutorial("The floor's running.", "The DJ isn't. Keep moving through the strobes.", 5.0)


func _roof() -> void:
	await reach(Vector3(86.0, 128.0, -22.0), 3.5)
	if _heli != null and _heli.state == ClubHelicopter.State.PARKED:
		_heli.lift_off()
	await say("GARETT", "Rhett! You always did take the stairs.", 2.4)
	await say("RHETT", "Put her down, Garett!", 1.8)
	await say("GARETT", "Come and get her.", 1.6)
	tutorial("Garett's helicopter is lifting off.", "Sprint up the ramp and jump for the open door", 7.0)


func _aboard() -> void:
	await wait(0.6)
	await say("GARETT", "...You actually jumped.", 1.8)
	await say("RHETT", "Hi, kiddo.", 1.4)
	if _heli != null:
		_heli.fly_away()
	await say("GARETT", "Pilot. Take us out to the docks.", 2.2)


## Dev: from the roof checkpoint, run up the ramp and leap (captures, unattended checks).
func _dev_jump() -> void:
	await get_tree().create_timer(1.5, true, false, true).timeout
	if OS.get_cmdline_user_args().has("clean"):
		var hud: Node = _scene().get_node_or_null("Hud")
		if hud != null:
			hud.queue_free()
		Story.visible = false
	if _heli != null:
		_heli.hover_now()
	if _jump != null and _player != null:
		_player.global_position = _jump.global_position + Vector3(-0.5, 0.2, 0.0)
		_jump.start_leap()


# --- helpers -----------------------------------------------------------------------------

func tutorial(title: String, keys: String, seconds: float) -> void:
	GameEvents.tutorial_shown.emit(title, keys, seconds)


func _until(cond: Callable) -> void:
	while not cond.call():
		await get_tree().process_frame


func _pos() -> Vector3:
	return _player.global_position if is_instance_valid(_player) else Vector3.ZERO


func _find(n: String) -> Node:
	var found: Node = _scene().find_child(n, true, false)
	if found == null or found.is_queued_for_deletion():
		return null
	return found


func _mission_step() -> int:
	var d: MissionDirector = _find("Director") as MissionDirector
	return d.index if d != null else 0


## The running scene (the tree root's last child when current_scene isn't set, e.g. dev tools).
func _scene() -> Node:
	var cs: Node = get_tree().current_scene
	return cs if cs != null else get_tree().root.get_child(get_tree().root.get_child_count() - 1)
