class_name PlazaStory
extends StoryScript
## The Plaza's story beats (spec 23 / 23a). ALL LINES AND NAMES ARE PLACEHOLDERS for the user.
## Runs beside the level's MissionDirector (objectives and checkpoints; step 1 waits on the flag
## plaza_kicked_off):
##   1. Rhett comes through the Plaza gate from the Neon Mile; the Silvas have closed the square
##      with a checkpoint line. Civilians are being turned away.
##   2. At the line the guards raise their guns and turn him away. One of them is Dez, an old Silva
##      soldier Rhett knew. Dez walks up; a two-shot (Rhett's double in the duster, collar and
##      fedora); Rhett screams "WHERE'S MY DAUGHTER?"; Dez puts his hands up and has no answer.
##   3. Back in first person, Rhett runs him through with the claw (a scripted execution: the rage
##      is Rhett's, not the player's choice; it also refills Surge and health for a hard fight), then
##      a forced Surge beat as the checkpoint draws on him. It kicks off: the crowds flee, the square
##      squad fights, a group comes out of the doors ahead; the men at the hotel doors raise their
##      guns and hold until Rhett crosses the drop-off line, then a second group comes out of the towers.
##   4. Fight across to the hotel doors -> end card -> the hotel.
## If Rhett starts it himself (a shot, a hit) before the talk, it kicks off without the lines.

const KICKED: String = "plaza_kicked_off"
## Rhett's look (DECISIONS #32), as in the prologue: body in the hand cyan, coat and hat violet.
const RHETT_COLOR: Color = Color(0.45, 0.85, 1.0)
const RHETT_COAT: Color = Color(0.55, 0.48, 0.78)
## Where the guards stop him (z of the checkpoint line, the spot in front of the boom).
const LINE_Z: float = -22.0
const STOP_AT: Vector3 = Vector3(-0.8, 0.0, -16.6)
const NOTICE_Z: float = -13.0

var _player: Node3D
var _head: Node3D
var _cam: Camera3D
var _double: Node3D
var _locked: bool = false
var _commotion: Commotion
var _confronting: bool = false
var _executing: bool = false
## Dev captures (tools/capture_screenshot.gd): the user arg "plaza_hold=<beat>" runs the story on
## autoplay and stops at that beat (line, dez, twoshot, scream, execute, fight) so a frame can be
## grabbed there. Never set in the game.
static var hold_beat: String = ""


func _ready() -> void:
	for a: String in OS.get_cmdline_user_args():
		if a.begins_with("plaza_hold="):
			hold_beat = a.substr(11)
			StoryScript.autoplay = true
			StoryScript.autoplay_speed = 2.0
	if MissionDirector.checkpoint <= 0:
		Progression.set_flag(KICKED, false)
	super()


func run() -> void:
	_player = player_node()
	_head = _player.find_child("Head", true, false) as Node3D if _player != null else null
	_commotion = _find("PlazaCommotion") as Commotion
	if _commotion != null:
		_commotion.kicked_off.connect(_on_kicked_off)
	var cp: int = MissionDirector.checkpoint
	if cp <= 0:
		await _arrive()
		if not _kicked():
			await _confront()
	else:
		_resume_after_kickoff()
	await _until(func() -> bool: return _mission_step() >= 3)
	await wait(0.6)
	await say("RHETT", "Hang on, Rena. I'm coming up.", 2.6)


# --- Beats ----------------------------------------------------------------------------------

func _arrive() -> void:
	await wait(1.4)
	if _kicked():
		return
	await say("RHETT", "The Zenith. Garett's hotel. She's up there somewhere.", 3.2)
	if autoplay:
		await reach(Vector3(0, 0, NOTICE_Z - 1.0), 0.5)
	await _until(func() -> bool: return _kicked() or _pos().z < NOTICE_Z or _near_line())


func _confront() -> void:
	_confronting = true
	var dez: PlazaGuard = _find("Dez") as PlazaGuard
	var guard_a: PlazaGuard = _find("GateGuardA") as PlazaGuard
	var guard_b: PlazaGuard = _find("GateGuardB") as PlazaGuard
	var guard_c: PlazaGuard = _find("GateGuardC") as PlazaGuard
	var gate: Array[PlazaGuard] = [guard_a, guard_b, guard_c]
	for g: PlazaGuard in gate:
		if g != null:
			g.raise()
	await say("SILVA", "Whoa, whoa. Plaza's closed tonight, friend. Private party at the Zenith.", 3.2)
	if _kicked():
		_abort()
		return
	# Walk him up to the boom if he stopped short (the line is where it happens).
	if _pos().distance_to(STOP_AT) > 4.0 and _player != null:
		if autoplay:
			_player.global_position = STOP_AT
		else:
			Story.say("SILVA", "You. Yeah, you. Over here, where I can see you.", 2.6)
			await _until(func() -> bool: return _kicked() or _pos().distance_to(STOP_AT) < 4.0)
			if _kicked():
				_abort()
				return
	_lock(true)
	if guard_a != null:
		await _look_at(guard_a.global_position + Vector3.UP * 1.6, 0.6)
	await _beat("line")
	await say("SILVA", "Turn around. Back to the market.", 2.2)
	await say("RHETT", "I'm going into that hotel.", 2.0)
	await say("SILVA", "Mister, the only place you're going is-", 2.0)
	if dez == null:
		_abort()
		_kick_off(_pos())
		return
	dez.approach(_dez_spot())
	Story.say("DEZ", "Hold up. Hold up. Let me see him.", 2.4)
	await _look_at(dez.global_position + Vector3.UP * 1.6, 0.8)
	var t0: int = Time.get_ticks_msec()
	while is_instance_valid(dez) and not _kicked() and dez.approach_left() > 0.45 and Time.get_ticks_msec() - t0 < 6000:
		if autoplay:
			dez.global_position = _dez_spot()
		_snap_look(dez.global_position + Vector3.UP * 1.62)
		await get_tree().process_frame
	if not is_instance_valid(dez) or dez.is_dead() or _kicked():
		_abort()
		_kick_off(_pos())
		return
	dez.lower()
	await _look_at(dez.global_position + Vector3.UP * 1.62, 0.3)
	await say("DEZ", "...Rhett? Holy- Rhett. It's me. Dez. Southside, the old man's crew.", 3.4)
	await _beat("dez")
	await say("RHETT", "Dez.", 1.4)
	await say("DEZ", "You shouldn't be here, man. Garett said you might show. Said if you did, we-", 3.4)
	# The scream: a third-person two-shot, then a push in on Rhett from behind Dez's shoulder.
	var me: Vector3 = _pos()
	var him: Vector3 = dez.global_position
	var side: Vector3 = (him - me).cross(Vector3.UP).normalized()
	var mid: Vector3 = (me + him) * 0.5
	_shot_begin()
	await _shot(mid + side * 4.2 + Vector3.UP * 1.5 - (him - me).normalized() * 0.6, mid + Vector3.UP * 1.45,
			mid + side * 3.6 + Vector3.UP * 1.45, 1.4)
	await _beat("twoshot")
	var fwd: Vector3 = (him - me).normalized()
	var face: Vector3 = me + Vector3.UP * 1.66
	var close_from: Vector3 = me + fwd * 1.5 + side * 1.05 + Vector3.UP * 1.5
	await _shot(close_from, face + Vector3.UP * -0.12, close_from.lerp(face, 0.28), 2.4)
	await _beat("scream")
	_rage(false)
	_end_shot()
	await _look_at(dez.global_position + Vector3.UP * 1.3, 0.25)
	await say("DEZ", "I- I don't know! I swear, Rhett, I just work the door-", 2.3)
	if _kicked():
		_abort()
		return
	await _execute(dez)
	_kick_off(him)
	Surge.force(2.2)
	await wait(0.4)
	await say("RHETT", "Then you're no use to me.", 1.8)
	if hold_beat == "fight":
		await get_tree().create_timer(3.0, true, false, true).timeout
		await _beat("fight")


func _execute(dez: PlazaGuard) -> void:
	dez.make_target()
	_snap_look(dez.global_position + Vector3.UP * 1.25)
	_lock(false)
	var arsenal: Arsenal = get_tree().get_first_node_in_group("arsenal") as Arsenal
	_executing = true
	var started: bool = arsenal != null and arsenal.try_execute()
	if not started:
		# Fallback (shouldn't happen: he stands in reach, in front): the claw kill without the animation.
		dez.finish_execution(dez.global_position + Vector3.UP * 1.2, (dez.global_position - _pos()).normalized())
		return
	if hold_beat == "execute":
		await get_tree().create_timer(0.45, true, false, true).timeout
		await _beat("execute")
	var t0: int = Time.get_ticks_msec()
	while is_instance_valid(dez) and not dez.is_dead() and Time.get_ticks_msec() - t0 < 4000:
		await get_tree().process_frame
	if is_instance_valid(dez) and not dez.is_dead():
		dez.finish_execution(dez.global_position + Vector3.UP * 1.2, (dez.global_position - _pos()).normalized())
	_executing = false


## It kicked off before the talk ended (Rhett shot someone): no more lines, give him his body back.
func _abort() -> void:
	_end_shot()
	_rage(false)
	_lock(false)


func _kick_off(from: Vector3) -> void:
	if _commotion != null:
		_commotion.kick_off(from)
	else:
		_on_kicked_off(from)


func _on_kicked_off(_from: Vector3) -> void:
	Progression.set_flag(KICKED)
	var wall: Node = _find("CheckpointWall")
	if wall != null:
		wall.queue_free()
	# The men at the doors raise their guns and hold the entrance until Rhett crosses the drop-off.
	var steps: Node = _find("StepsSquad")
	if steps != null:
		for c: Node in steps.get_children():
			if c is PlazaGuard:
				(c as PlazaGuard).raise()
	var was_talking: bool = _confronting
	_confronting = false
	_end_shot()
	_rage(false)
	if not _executing:
		_lock(false)
	if not was_talking:
		await wait(0.8)
		Story.say("RHETT", "So much for the front door.", 2.0)


## Checkpoint reload after the kick-off: Dez is already dead, the square already cleared of people.
func _resume_after_kickoff() -> void:
	var dez: Node = _find("Dez")
	if dez != null:
		dez.queue_free()
	_confronting = true  # no "front door" line on a reload
	_kick_off(_pos())


# --- Camera, lock, double -------------------------------------------------------------------

func _lock(on: bool) -> void:
	_locked = on
	if _player == null:
		return
	_player.set("move_locked", on)
	_player.set("look_locked", on)
	_player.set("invulnerable", on)


func _look_at(at: Vector3, seconds: float) -> void:
	if _player == null or _head == null:
		return
	var a: Vector2 = _angles_to(at)
	var tw: Tween = create_tween().set_ignore_time_scale(true).set_parallel(true)
	tw.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	var yaw: float = _player.rotation.y + wrapf(a.x - _player.rotation.y, -PI, PI)
	tw.tween_property(_player, "rotation:y", yaw, seconds)
	tw.tween_property(_head, "rotation:x", a.y, seconds)
	await tw.finished


func _snap_look(at: Vector3) -> void:
	if _player == null or _head == null:
		return
	var a: Vector2 = _angles_to(at)
	_player.rotation.y = a.x
	_head.rotation.x = a.y


func _angles_to(at: Vector3) -> Vector2:
	var eye: Vector3 = _head.global_position
	var d: Vector3 = at - eye
	return Vector2(atan2(-d.x, -d.z), atan2(d.y, Vector2(d.x, d.z).length()))


func _shot_begin() -> void:
	if _player != null:
		_player.set("armed", false)  # the viewmodel would float in the shot
	if _cam == null:
		_cam = Camera3D.new()
		_cam.fov = 55.0
		_cam.far = 900.0
		add_child(_cam)
	_show_double(true)


## A cutscene camera drifting from [param from] to [param to] while looking at [param look],
## over [param seconds] real seconds (awaitable).
func _shot(from: Vector3, look: Vector3, to: Vector3, seconds: float) -> void:
	if _cam == null:
		_shot_begin()
	_cam.global_position = from
	_cam.look_at(look)
	_cam.make_current()
	var t0: int = Time.get_ticks_usec()
	var dur: float = seconds / (autoplay_speed if autoplay else 1.0)
	while _cam != null and _cam.current:
		var k: float = clampf((Time.get_ticks_usec() - t0) / 1_000_000.0 / maxf(dur, 0.01), 0.0, 1.0)
		k = k * k * (3.0 - 2.0 * k)
		_cam.global_position = from.lerp(to, k)
		_cam.look_at(look)
		if k >= 1.0:
			break
		await get_tree().process_frame


func _end_shot() -> void:
	if _double != null and _double.visible and _player != null:
		_player.set("armed", true)
	_show_double(false)
	if _cam != null and _cam.current:
		_cam.clear_current(false)
	var pcam: Camera3D = _player.find_child("Camera", true, false) as Camera3D if _player != null else null
	if pcam != null:
		pcam.make_current()


## Rhett's stand-in body where the player stands (third-person shots only).
func _show_double(on: bool) -> void:
	if on and _double == null and _player != null:
		_double = Node3D.new()
		_double.name = "RhettDouble"
		_double.add_to_group("dynamic")
		add_child(_double)
		var piv: Dictionary = NeonMannequin.build(_double, RHETT_COLOR)
		for piece: String in ["Duster", "TallCollar", "Fedora"]:
			Outfit.attach(piv, piece, RHETT_COAT, 0.8)
		var rig: NeonRig = NeonMannequin.rig_of(piv)
		if rig != null:
			rig.set_base(&"melee_ready", 0.0)
	if _double == null:
		return
	_double.visible = on
	if on and _player != null:
		_double.global_position = _player.global_position
		_double.rotation.y = _player.rotation.y


## The red rage grade on the scream (Story overlay: desaturate, darken, double vision).
func _rage(on: bool) -> void:
	if on:
		Story.set_grade(0.2, 0.12, 0.06, 0.0)
		Sfx.play("telegraph", -2.0)
	else:
		Story.set_grade(0.0, 0.0, 0.0, 0.0)


## Dev captures: holds the story here forever when this is the requested beat.
func _beat(beat: String) -> void:
	if hold_beat != beat:
		return
	print("PlazaStory: holding at ", beat)
	if beat == "execute" or beat == "fight":
		# Freeze the world (Main runs ALWAYS, so make the scene pausable first).
		get_tree().current_scene.process_mode = Node.PROCESS_MODE_PAUSABLE
		get_tree().paused = true
	while true:
		await get_tree().process_frame


# --- helpers -----------------------------------------------------------------------------------

## Where Dez stops: in front of Rhett, inside the claw's reach.
func _dez_spot() -> Vector3:
	var me: Vector3 = _pos()
	var dez: Node3D = _find("Dez") as Node3D
	var from: Vector3 = dez.global_position if dez != null else me + Vector3(0, 0, -3)
	var d: Vector3 = from - me
	d.y = 0.0
	if d.length() < 0.1:
		d = Vector3(0, 0, -1)
	return me + d.normalized() * 1.75


func _near_line() -> bool:
	return _pos().distance_to(STOP_AT) < 5.0


func _kicked() -> bool:
	return _commotion != null and _commotion.is_kicked_off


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
