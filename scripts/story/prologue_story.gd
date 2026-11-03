class_name PrologueStory
extends StoryScript
## The prologue's opening and music (spec 09, DECISIONS #29-31). Rhett walks into the
## lobby, talks to the receptionist ("I have an appointment"), gives his name, the clerk
## says "Dear god..." and hits the alarm. The alarm starts Terminal Breach at an offset
## so the cutscene (guards filing out of the doors and taking aim, the near-silent break,
## "Weapons free on my mark." / "Mark.") ends exactly on the beat drop at 60.90 s, when
## control returns and the guards open fire. Every cutscene beat waits on the song's real
## playback position (Music.song_position()), never a separate timer.
##
## It is the condition of the mission's first step (is_done() = the fight has started)
## and keeps the song going across checkpoint reloads (a death restarts on the drop).

const SONG: String = "terminal_breach"
## The beat drop (first big low-end transient) and the start of the near-silent break.
const DROP: float = 60.90
const BREAK: float = 57.95
## Alarm -> drop: 8 bars at 150 BPM, so the song starts on a phrase (48.10 s).
const CUTSCENE: float = 12.8
## At the start of the ending's last break, jump back to the first break: the whole
## post-drop body repeats (113.55 s) and every loop lands on the drop again.
const JUMP_FROM: float = 171.50
const JUMP_TO: float = 57.95
const BEAT: float = 60.0 / 150.0

@export var clerk_path: NodePath
@export var encounter_path: NodePath
@export var posts_path: NodePath
@export var fx_path: NodePath  ## Shutters, AlarmLights, HouseLights, AlarmStrips, Beacons.
## Where Rhett stands to talk (in front of the desk) and the clerk's head.
@export var desk_point: Vector3 = Vector3(0, 0, 15.3)
@export var clerk_head: Vector3 = Vector3(0, 1.62, 12.3)
## Cutscene cameras: [position, look-at] pairs (world).
@export var shot_a: PackedVector3Array = PackedVector3Array([Vector3(0, 9, 29), Vector3(0, 1.5, 11), Vector3(0, 7.5, 25.5)])
@export var shot_b: PackedVector3Array = PackedVector3Array([Vector3(1.4, 0.95, 21.5), Vector3(0, 2.3, 11.5), Vector3(0.9, 0.9, 18.6)])
## Where Rhett looks during the break (the guards ahead).
@export var guard_focus: Vector3 = Vector3(0, 2.2, 6)

## Song position minus DROP when control came back (logged; NAN until then).
var drop_error: float = NAN

var _done: bool = false
var _player: Node3D
var _head: Node3D
var _cam: Camera3D
var _alarm: bool = false
var _alarm_level: float = 0.0
var _klaxon: AudioStreamPlayer
var _guards: Array[Node3D] = []
var _taken: Dictionary = {}  # post index -> true
var _snap_posts: bool = false
var _alarm_lights: Array[Light3D] = []
var _alarm_energy: Dictionary = {}
var _house_lights: Array[Light3D] = []
var _house_energy: Dictionary = {}
var _beacons: Array[NeonBox] = []
var _beacon_color: Dictionary = {}
var _strips: Array[NeonBox] = []
var _strip_color: Dictionary = {}
## Rhett's body for the third-person shots (the player has none).
var _double: Node3D
## Rhett's look (user, DECISIONS #32): a long duster with a tall collar and a fedora. Body in the
## viewmodel's hand cyan, coat and hat in its sleeve violet, so first and third person match.
const RHETT_COLOR: Color = Color(0.45, 0.85, 1.0)
const RHETT_COAT: Color = Color(0.55, 0.48, 0.78)


## MissionStep condition (step 1): the lobby fight has started.
func is_done() -> bool:
	return _done


## Checkpoint resume past step 1.
func mark_done() -> void:
	_done = true


func run() -> void:
	_player = player_node()
	_head = _player.find_child("Head", true, false) as Node3D if _player != null else null
	_collect_fx()
	var cp: int = MissionDirector.checkpoint
	if cp <= 0:
		await _opening()
	elif cp == 1:
		await _resume_lobby()
	else:
		_alarm_after_lobby()
		_set_shutters(true)
		_remove_clerk()
		if not Music.is_song(SONG):
			Music.play_song(SONG, BREAK, 1.0, JUMP_FROM, JUMP_TO)
	await _lobby_cleared()


# --- The opening ---------------------------------------------------------------------

func _opening() -> void:
	if _player != null:
		_player.set("armed", false)  # weapons under the coat
	Music.stop(0.5)
	await wait(1.2)
	await say("RHETT", "Last one.", 1.8)
	await interact(desk_point, 2.4, "Talk to the receptionist")
	_lock(true)
	var clerk: Clerk = get_node_or_null(clerk_path) as Clerk
	await _look_at(clerk_head, 0.7)
	await _line(clerk, "RECEPTIONIST", "Good evening, sir. I'm afraid we're closed to visitors after eight.")
	await _line(null, "RHETT", "I have an appointment.")
	await _line(clerk, "RECEPTIONIST", "At this hour? With whom?")
	await _line(null, "RHETT", "The Deputy Minister. Top floor. It was made a long time ago.")
	await _line(clerk, "RECEPTIONIST", "I... don't see anything on tonight's schedule, sir.")
	await _line(null, "RHETT", "You wouldn't. He doesn't write this kind down.")
	await _line(clerk, "RECEPTIONIST", "Of course. And your name, sir?")
	await say("RHETT", "Rhett.", 1.5)
	if clerk != null:
		clerk.shock()
	await wait(1.0)
	await say("RECEPTIONIST", "Dear god...", 1.6)
	if clerk != null:
		clerk.press_alarm(0.32)
		await clerk.pressed
	await _cutscene(DROP - CUTSCENE, clerk)


## One line, with the clerk gesturing while he speaks.
func _line(clerk: Clerk, speaker: String, text: String) -> void:
	if clerk != null and is_instance_valid(clerk):
		clerk.talk(true)
	await say(speaker, text)
	if clerk != null and is_instance_valid(clerk):
		clerk.talk(false)


## The alarm -> drop cutscene, all on the song clock. [param s0] = the song offset.
func _cutscene(s0: float, clerk: Clerk) -> void:
	Music.play_song(SONG, s0, 0.0, JUMP_FROM, JUMP_TO)
	_alarm_on()
	clear_objective()
	print("[prologue] alarm: song started at %.2f s, drop due in %.2f s" % [s0, DROP - s0])
	if clerk != null:
		await _song_at(s0 + 0.45)
		if is_instance_valid(clerk):
			clerk.flee()
	var enc: Node = get_node_or_null(encounter_path)
	await _song_at(s0 + 0.7)
	_set_shutters(false)
	_start_guards(enc)
	Chatter.play(self, ["RADIO|All units, lobby! It's him! It's RHETT!",
		"RADIO|Seal the doors. Nobody fires until he moves.",
		"RADIO|...He's just standing there."])
	await _song_at(s0 + 1.3)
	_shot(shot_a, s0 + 1.3, s0 + 5.6)
	await _song_at(s0 + 5.6)
	_shot(shot_b, s0 + 5.6, BREAK)
	await _song_at(BREAK)
	_end_shot()
	_snap_look(guard_focus)
	Story.say("COMMAND", "All units: weapons free on my mark.", 1.75)
	Sfx.play("radio_squelch", -10.0, 0.05)
	await _song_at(BREAK + 1.85)
	Story.say("RHETT", "Mark.", 1.05)
	await _song_at(DROP)
	_control()


## Death during the lobby fight: the guards are back at their posts, the song rewinds to
## the break and the fight restarts on the drop.
func _resume_lobby() -> void:
	_remove_clerk()
	_set_shutters(true)
	_lock(true)
	_alarm_on()
	_snap_posts = true
	var enc: Node = get_node_or_null(encounter_path)
	if enc != null:
		enc.set("first_delay", 0.0)
		enc.set("stagger", 0.08)
	_start_guards(enc)
	Music.play_song(SONG, BREAK - 1.2, 0.6, JUMP_FROM, JUMP_TO)
	_snap_look(guard_focus)
	await _song_at(BREAK)
	Story.say("COMMAND", "He's still standing. Weapons free on my mark.", 1.75)
	await _song_at(BREAK + 1.85)
	Story.say("RHETT", "Mark.", 1.05)
	await _song_at(DROP)
	_control()


## The drop: control back, guns out, guards released, a moment of Surge.
func _control() -> void:
	var pos: float = Music.song_position()
	drop_error = pos - DROP
	print("[prologue] control returned at song %.3f s (drop %.2f s, error %+.3f s)" % [pos, DROP, drop_error])
	_end_shot()
	_lock(false)
	if _player != null:
		_player.set("armed", true)
	# Released over ~1.6 world seconds (stretched by the drop's Surge), so twelve guns don't
	# all open up on the same frame.
	for g: Node3D in _guards:
		if is_instance_valid(g) and g.has_method("release"):
			var delay: float = randf_range(0.0, 1.6)
			get_tree().create_timer(delay, false).timeout.connect(func() -> void:
				if is_instance_valid(g):
					g.call("release"))
	Surge.force(1.4)
	_done = true
	tutorial("Full power.", "[1-3] Weapons    [G] Grenade    [RMB] Surge    [F] Dash    [X] Execute", 6.5)


func _lobby_cleared() -> void:
	var enc: Node = get_node_or_null(encounter_path)
	while enc != null and not bool(enc.call("is_done")):
		await get_tree().process_frame
	await wait(0.8)
	_alarm_after_lobby()
	await say("RHETT", "Still on schedule.", 2.0)


# --- Guards ------------------------------------------------------------------------------

func _start_guards(enc: Node) -> void:
	if enc == null:
		return
	for d: Node in enc.get_children():
		if d.has_signal("emerged") and not d.is_connected("emerged", _on_emerged):
			d.connect("emerged", _on_emerged)
	enc.call("start")


func _on_emerged(enemy: Node3D) -> void:
	_guards.append(enemy)
	var post: Marker3D = _free_post(enemy.global_position)
	if post == null or not ("post" in enemy):
		return
	enemy.set("post", post.global_position)
	if _snap_posts and enemy.has_method("snap_to_post"):
		enemy.call("snap_to_post")


## The nearest untaken post on the same level as [param from].
func _free_post(from: Vector3) -> Marker3D:
	var root: Node = get_node_or_null(posts_path)
	if root == null:
		return null
	var best: Marker3D = null
	var best_i: int = -1
	var best_d: float = INF
	var kids: Array[Node] = root.get_children()
	for i: int in kids.size():
		var m: Marker3D = kids[i] as Marker3D
		if m == null or _taken.has(i) or absf(m.global_position.y - from.y) > 1.5:
			continue
		var d: float = m.global_position.distance_to(from)
		if d < best_d:
			best_d = d
			best = m
			best_i = i
	if best_i >= 0:
		_taken[best_i] = true
	return best


# --- Camera --------------------------------------------------------------------------

func _lock(on: bool) -> void:
	if _player == null:
		return
	_player.set("move_locked", on)
	_player.set("look_locked", on)
	_player.set("invulnerable", on)


## Turns Rhett's view to [param at] over [param seconds] (awaitable).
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


## (yaw, pitch) from Rhett's eye to [param at].
func _angles_to(at: Vector3) -> Vector2:
	var eye: Vector3 = _head.global_position
	var d: Vector3 = at - eye
	return Vector2(atan2(-d.x, -d.z), atan2(d.y, Vector2(d.x, d.z).length()))


## A cutscene camera: [from, look-at, to] drifting from -> to between song times t0..t1.
func _shot(shot: PackedVector3Array, t0: float, t1: float) -> void:
	if _cam == null:
		_cam = Camera3D.new()
		_cam.fov = 62.0
		_cam.far = 900.0
		add_child(_cam)
	var from: Vector3 = shot[0]
	var look: Vector3 = shot[1]
	var to: Vector3 = shot[2] if shot.size() > 2 else shot[0]
	_cam.global_position = from
	_cam.look_at(look)
	_cam.make_current()
	_show_double(true)
	while _cam != null and _cam.current:
		var s: float = Music.song_position()
		var k: float = clampf((s - t0) / maxf(t1 - t0, 0.01), 0.0, 1.0)
		k = k * k * (3.0 - 2.0 * k)
		_cam.global_position = from.lerp(to, k)
		_cam.look_at(look)
		if s >= t1:
			break
		await get_tree().process_frame


func _end_shot() -> void:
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
			rig.set_base(&"idle_guard", 0.0)
	if _double == null:
		return
	_double.visible = on
	if on and _player != null:
		_double.global_position = _player.global_position
		_double.rotation.y = _player.rotation.y


## Waits until the song reaches [param t] (song seconds, real playback position).
func _song_at(t: float) -> void:
	while Music.song_position() < t:
		await get_tree().process_frame


# --- Alarm, lights, shutters -------------------------------------------------------------

func _collect_fx() -> void:
	var fx: Node = get_node_or_null(fx_path)
	if fx == null:
		return
	for n: Node in _children_of(fx, "AlarmLights"):
		if n is Light3D:
			_alarm_lights.append(n)
			_alarm_energy[n] = (n as Light3D).light_energy
			(n as Light3D).light_energy = 0.0
			(n as Light3D).visible = false
	for n: Node in _children_of(fx, "HouseLights"):
		if n is Light3D:
			_house_lights.append(n)
			_house_energy[n] = (n as Light3D).light_energy
	for n: Node in _children_of(fx, "Beacons"):
		if n is NeonBox:
			_beacons.append(n)
			_beacon_color[n] = (n as NeonBox).line_color
			(n as NeonBox).line_color = Color(0.05, 0.01, 0.012)
	for n: Node in _children_of(fx, "AlarmStrips"):
		if n is NeonBox:
			_strips.append(n)
			_strip_color[n] = (n as NeonBox).line_color


func _children_of(fx: Node, group_name: String) -> Array[Node]:
	var g: Node = fx.get_node_or_null(group_name)
	return g.get_children() if g != null else []


func _alarm_on() -> void:
	_alarm = true
	_alarm_level = 1.0
	for l: Light3D in _alarm_lights:
		l.visible = true
	for l: Light3D in _house_lights:
		l.light_energy = float(_house_energy[l]) * 0.25
	if _klaxon == null:
		_klaxon = Sfx.play_loop("alarm_loop", Sfx.WORLD_BUS, -9.0, self)


## After the lobby: the klaxon fades, the red lights keep pulsing low (the building is
## still on alert), the house lights come back up.
func _alarm_after_lobby() -> void:
	_alarm = true
	_alarm_level = 0.35
	for l: Light3D in _alarm_lights:
		l.visible = true
	for l: Light3D in _house_lights:
		l.light_energy = float(_house_energy[l]) * 0.7
	if _klaxon != null and is_instance_valid(_klaxon):
		var k: AudioStreamPlayer = _klaxon
		_klaxon = null
		var tw: Tween = create_tween().set_ignore_time_scale(true)
		tw.tween_property(k, "volume_db", -60.0, 2.5)
		tw.tween_callback(k.queue_free)


func _process(_delta: float) -> void:
	if not _alarm:
		return
	# Pulse on the song's beat (alarm tones change every beat too).
	var s: float = Music.song_position()
	var ph: float = fposmod(s - DROP, BEAT) / BEAT if s >= 0.0 else fposmod(Time.get_ticks_msec() / 1000.0, BEAT) / BEAT
	var pulse: float = 0.25 + 0.75 * pow(1.0 - ph, 2.0)
	for l: Light3D in _alarm_lights:
		l.light_energy = float(_alarm_energy[l]) * pulse * _alarm_level
	for b: NeonBox in _beacons:
		var c: Color = _beacon_color[b]
		b.line_color = c * (0.3 + 2.2 * pulse * _alarm_level)
	var red: Color = Color(1.0, 0.15, 0.2)
	for st: NeonBox in _strips:
		st.line_color = (_strip_color[st] as Color).lerp(red * (0.5 + 1.8 * pulse), clampf(_alarm_level * 1.5, 0.0, 1.0))


## Entrance shutters: drop them (animated) or set them down at once.
func _set_shutters(instant: bool) -> void:
	var fx: Node = get_node_or_null(fx_path)
	var root: Node = fx.get_node_or_null("Shutters") if fx != null else null
	if root == null:
		return
	var i: int = 0
	for s: Node in root.get_children():
		var n: Node3D = s as Node3D
		if n == null:
			continue
		if instant:
			n.position.y = 0.0
			continue
		var tw: Tween = create_tween()
		tw.tween_interval(i * 0.12)
		tw.tween_property(n, "position:y", 0.0, 0.85).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		tw.tween_callback(func() -> void: Sfx.play_at("thump", n.global_position + Vector3(0, 1, 0), -2.0))
		i += 1
	if not instant:
		Sfx.play_at("door", Vector3(0, 4, 29), 2.0)


func _remove_clerk() -> void:
	var clerk: Node = get_node_or_null(clerk_path)
	if clerk != null:
		clerk.queue_free()


func tutorial(title: String, keys: String, seconds: float) -> void:
	GameEvents.tutorial_shown.emit(title, keys, seconds)
