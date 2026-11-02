class_name ChaseDirector
extends Node3D
## Beat 2–3: the drive home becomes a chase, then the crash. On rails: the car
## runs a distance/speed profile in WORLD time, so forced Surge beats slow
## everything. See docs/specs/10-inciting-incident.md ("The chase timeline").

const NEXT_SCENE: String = "res://scenes/story/wake.tscn"
const SPEAKER_KID: String = "DAUGHTER"
const BLACK: Color = Color(0.22, 0.22, 0.27)
const RED: Color = Color(1.0, 0.1, 0.15)
const WHITE: Color = Color(1.0, 0.96, 0.85)

const CRUISE: float = 14.0
const FLAT_OUT: float = 34.0
const ACCEL: float = 8.0
const T_TAIL: float = 13.0
const T_FLOOR: float = 18.5
const T_BIKES: float = 25.0
const T_HELI: float = 32.0
const T_TRUCK_SPAWN: float = 40.0
const T_TRUCK_SURGE: float = 43.55
const T_IMPACT: float = 44.0
const TRUCK_SPEED: float = 26.0

## Lines: [time, speaker, text]
const LINES: Array = [
	[2.0, SPEAKER_KID, "Can we play my song? Pleeease?"],
	[4.6, "RHETT", "Again? Okay. Again."],
	[8.0, SPEAKER_KID, "♪ La la la, la la la la... ♪"],
	[12.0, "RHETT", "..."],
	[15.0, "RHETT", "We've got company."],
	[17.0, SPEAKER_KID, "Dad?"],
	[18.6, "RHETT", "Hold on, kiddo."],
	[22.0, SPEAKER_KID, "Dad, I'm scared!"],
	[23.6, "RHETT", "I know. Stay down. Head down."],
	[29.0, "RHETT", "Six months. They said I could walk away."],
	[37.0, "RHETT", "Almost clear. Almost—"],
	[43.55, SPEAKER_KID, "DAD!"],
]

@export var car_path: NodePath
@export var daughter_path: NodePath
@export var camera_path: NodePath
@export var intersection_path: NodePath

var t: float = 0.0
var dist: float = 0.0
var speed: float = CRUISE

var _car: NeonCar
var _kid: Daughter
var _cam: SeatedCamera
var _intersection: Node3D
var _line_i: int = 0
var _lateral: float = 0.0
var _suv: Node3D
var _bikes: Array[Node3D] = []
var _heli: Node3D
var _rotor: Node3D
var _truck: Node3D
var _crashed: bool = false
var _roll_t: float = 0.0
var _hits_done: int = 0
var _impact_pos: Vector3
var _ended: bool = false
var _floored: bool = false
var _engine: AudioStreamPlayer
var _radio: AudioStreamPlayer
var _heli_sound: AudioStreamPlayer3D
var _done_events: Dictionary = {}


func _ready() -> void:
	_car = get_node(car_path)
	_kid = get_node(daughter_path)
	_cam = get_node(camera_path)
	_intersection = get_node_or_null(intersection_path)
	_cam.anchor = _car.driver_eye
	_kid.sit_on(_car.back_seat)
	Surge.enabled = false
	GameEvents.combat_hud_visible.emit.call_deferred(false)
	_engine = _loop_player("engine_loop", -10.0)
	_radio = _loop_player("radio_loop", -8.0)
	Story.set_black(1.0)
	Story.fade_to(0.0, 1.6)


func _loop_player(sound: String, db: float) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	var stream: AudioStreamWAV = (load("res://assets/audio/sfx/%s.wav" % sound) as AudioStreamWAV).duplicate()
	stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
	stream.loop_end = int(stream.get_length() * stream.mix_rate)
	p.stream = stream
	p.volume_db = db
	p.bus = &"World"
	add_child(p)
	if DisplayServer.get_name() != "headless":
		p.play()
	return p


func _process(delta: float) -> void:
	t += delta
	_run_lines()
	if not _crashed:
		_drive(delta)
	else:
		_rollover(delta)
	_update_actors(delta)
	var k: float = clampf(Engine.time_scale, 0.05, 2.0)
	_engine.pitch_scale = clampf((0.6 + speed / FLAT_OUT * 0.9) * k, 0.05, 4.0)
	_radio.pitch_scale = k


func _run_lines() -> void:
	while _line_i < LINES.size() and t >= LINES[_line_i][0]:
		var l: Array = LINES[_line_i]
		Story.say(l[1], l[2], 1.6 + (l[2] as String).length() * 0.05)
		_line_i += 1


func _once(key: String) -> bool:
	if _done_events.has(key):
		return false
	_done_events[key] = true
	return true


func _drive(delta: float) -> void:
	if t >= T_FLOOR and _once("floor"):
		_floored = true
		_radio.stop()
		Sfx.play("rev", -2.0, 0.0)
		_cam.shake = 0.4
	var target: float = FLAT_OUT if _floored else CRUISE
	speed = move_toward(speed, target, ACCEL * delta)
	dist += speed * delta
	# Swerve around the helicopter.
	var sw: float = 0.0
	if t > T_HELI + 1.2 and t < T_HELI + 5.0:
		sw = -3.4 * sin(clampf((t - T_HELI - 1.2) / 3.8, 0.0, 1.0) * PI)
	_lateral = sw
	var pos: Vector3 = Vector3(1.8 + _lateral, 0.0, -dist)
	_car.global_position = pos
	_car.rotation = Vector3(0.0, -sw * 0.04, sin(t * 7.0) * 0.004 * speed / FLAT_OUT)
	# The distance profile is deterministic in world time (Surge doesn't change
	# it), so the impact always lands at ~1101 m: the generated cross street.
	if t >= T_IMPACT:
		_begin_crash()


func _update_actors(delta: float) -> void:
	var car_pos: Vector3 = _car.global_position
	# The tail: a black SUV closing the gap.
	if t >= T_TAIL and _suv == null:
		_suv = _build_suv()
		add_child(_suv)
	if _suv != null and not _crashed:
		var gap: float = lerpf(70.0, 13.0, clampf((t - T_TAIL) / 11.0, 0.0, 1.0)) + sin(t * 0.9) * 1.5
		_suv.global_position = Vector3(1.8 + sin(t * 0.6) * 0.6, 0, car_pos.z + gap)
	# Motorcycles launching off a roadside ramp, arcing over the car.
	if t >= T_BIKES - 0.8 and _once("ramp"):
		var ramp: Node3D = _box_part(Vector3(5.5, 0.25, 3.0), RED)
		ramp.position = Vector3(car_pos.x + 7.5, 0.9, car_pos.z - 30.0)
		ramp.rotation.z = deg_to_rad(16.0)
		add_child(ramp)
		for i: int in 2:
			var bike: Node3D = _build_bike()
			add_child(bike)
			_bikes.append(bike)
		Sfx.play("rev", 0.0, 0.1)
	if t >= T_BIKES and not _bikes.is_empty():
		for i: int in _bikes.size():
			var k: float = clampf((t - T_BIKES - i * 0.25) / 1.9, 0.0, 1.0)
			# Arc across the road ahead of the windshield (under the roof line).
			var rel: Vector3 = Vector3(lerpf(9.0, -10.0, k), 1.0 + 4.2 * sin(k * PI), lerpf(-30.0, -12.0, k))
			_bikes[i].global_position = car_pos + rel
			_bikes[i].rotation = Vector3(0.0, deg_to_rad(80.0), deg_to_rad(lerpf(-12.0, 18.0, k)))
			_bikes[i].visible = k > 0.0 and k < 1.0
	if t >= T_BIKES + 0.55 and _once("surge_bikes"):
		Surge.force(2.5)
		_cam.look_toward(car_pos + Vector3(0, 3.5, -20), 0.6)
	# Helicopter dropping in across the road ahead.
	if t >= T_HELI and _heli == null:
		_heli = _build_heli()
		add_child(_heli)
		_heli_sound = AudioStreamPlayer3D.new()
		var rs: AudioStreamWAV = (load("res://assets/audio/sfx/rotor_loop.wav") as AudioStreamWAV).duplicate()
		rs.loop_mode = AudioStreamWAV.LOOP_FORWARD
		rs.loop_end = int(rs.get_length() * rs.mix_rate)
		_heli_sound.stream = rs
		_heli_sound.unit_size = 20.0
		_heli_sound.bus = &"World"
		_heli.add_child(_heli_sound)
		if DisplayServer.get_name() != "headless":
			_heli_sound.play()
	if _heli != null:
		var hk: float = t - T_HELI
		var rel_h: Vector3
		if hk < 2.4:
			var e: float = smoothstep(0.0, 1.0, hk / 2.4)
			rel_h = Vector3(lerpf(-40.0, 1.0, e), lerpf(28.0, 4.6, e), lerpf(-90.0, -24.0, e))
		else:
			var e2: float = smoothstep(0.0, 1.0, (hk - 2.4) / 3.0)
			rel_h = Vector3(lerpf(1.0, 10.0, e2), lerpf(4.6, 30.0, e2), lerpf(-24.0, 20.0, e2))
		_heli.global_position = car_pos + rel_h if hk < 5.4 else _heli.global_position
		_heli.rotation.y = deg_to_rad(90.0)
		_rotor.rotation.y += delta * 30.0
		if hk > 7.0:
			_heli.visible = false
			_heli_sound.stop()
	if t >= T_HELI + 1.6 and _once("surge_heli"):
		Surge.force(1.6)
		_cam.look_toward(car_pos + Vector3(1, 5, -30), 0.5)
	# The armoured truck: comes from the right along the cross street.
	if t >= T_TRUCK_SPAWN and _truck == null:
		_truck = _build_truck()
		add_child(_truck)
	if _truck != null and not _crashed:
		var z_imp: float = -(dist + speed * (T_IMPACT - t))
		# Truck front is 5.8 m ahead of its centre: at impact it meets the passenger side.
		_truck.global_position = Vector3(car_pos.x + 6.9 + TRUCK_SPEED * (T_IMPACT - t), 0, z_imp)
		_truck.rotation.y = deg_to_rad(90.0)
	if t >= T_TRUCK_SURGE and _once("surge_truck"):
		Surge.force(3.0)
		_kid.reach()
		_cam.look_toward(car_pos + Vector3(12, 1.5, 0), 0.85)


func _begin_crash() -> void:
	_crashed = true
	_impact_pos = _car.global_position
	Sfx.play("crash", 4.0, 0.0)
	Story.hit(Vector2(0.75, 0.45), 9)
	Story.set_grade(0.25, 0.1, 0.0, 0.0)
	_cam.shake = 1.0
	_engine.stop()
	if _suv != null:
		_suv.visible = false


func _rollover(delta: float) -> void:
	_roll_t += delta
	var k: float = clampf(_roll_t / 2.4, 0.0, 1.0)
	var e: float = 1.0 - pow(1.0 - k, 2.0)
	var roll: float = -2.5 * TAU * e
	_car.global_position = _impact_pos + Vector3(-11.0 * e, absf(sin(roll * 0.5)) * 0.9 + 0.2 * (1.0 - k), -14.0 * e)
	_car.rotation = Vector3(0.0, deg_to_rad(25.0) * e, roll)
	if _truck != null:
		_truck.global_position += Vector3(-TRUCK_SPEED * 0.35 * delta, 0, 0)
	var hit_times: Array[float] = [0.45, 1.15, 1.85]
	if _hits_done < 3 and _roll_t >= hit_times[_hits_done]:
		_hits_done += 1
		Story.hit(Vector2(randf_range(0.3, 0.7), randf_range(0.3, 0.6)), 6 + _hits_done * 2)
		Sfx.play("thump", 2.0, 0.0)
		Story.set_grade(0.3 * _hits_done, 0.25 * _hits_done, 0.006 * _hits_done, 0.6 * _hits_done)
		_cam.shake = 1.0
	if _hits_done >= 3 and _roll_t >= 2.15 and not _ended:
		_ended = true
		_black_out()


func _black_out() -> void:
	Story.set_black(1.0)
	Story.clear_cracks()
	Story.set_grade(0.0, 0.0, 0.0, 0.0)
	if _heli_sound != null:
		_heli_sound.stop()
	Sfx.play("ringing", -6.0, 0.0)
	await get_tree().create_timer(3.5, true, false, true).timeout
	Story.reset()
	Surge.reset()
	get_tree().change_scene_to_file(NEXT_SCENE)


# --- Vehicle builders (neon boxes) ------------------------------------------------

func _box_part(size: Vector3, color: Color, glow: bool = false) -> Node3D:
	var b: BoxMesh = BoxMesh.new()
	b.size = size
	return NeonParts.create(b, color, 0.02, NeonParts.LINE_MATERIAL if glow else null)


func _assemble(parts: Array) -> Node3D:
	var root: Node3D = Node3D.new()
	for p: Array in parts:
		var n: Node3D = _box_part(p[0], p[2], p.size() > 3 and p[3])
		n.position = p[1]
		root.add_child(n)
	return root


func _build_suv() -> Node3D:
	return _assemble([
		[Vector3(2.1, 1.0, 4.8), Vector3(0, 0.85, 0), BLACK],
		[Vector3(1.9, 0.8, 2.8), Vector3(0, 1.75, 0.3), BLACK],
		[Vector3(2.0, 0.08, 0.04), Vector3(0, 1.2, -2.42), RED, true],
		[Vector3(0.5, 0.15, 0.04), Vector3(-0.7, 0.95, -2.42), WHITE, true],
		[Vector3(0.5, 0.15, 0.04), Vector3(0.7, 0.95, -2.42), WHITE, true],
		[Vector3(2.3, 0.7, 0.7), Vector3(0, 0.35, -1.6), BLACK],
		[Vector3(2.3, 0.7, 0.7), Vector3(0, 0.35, 1.6), BLACK],
	])


func _build_bike() -> Node3D:
	var bike: Node3D = _assemble([
		[Vector3(0.35, 0.45, 1.9), Vector3(0, 0.7, 0), BLACK],
		[Vector3(0.12, 0.8, 0.8), Vector3(0, 0.4, -0.75), BLACK],
		[Vector3(0.12, 0.8, 0.8), Vector3(0, 0.4, 0.75), BLACK],
		[Vector3(0.3, 0.05, 0.6), Vector3(0, 0.95, 0.2), RED, true],
		[Vector3(0.4, 0.7, 0.5), Vector3(0, 1.35, 0.1), BLACK],
		[Vector3(0.3, 0.3, 0.3), Vector3(0, 1.85, -0.05), RED],
	])
	bike.visible = false
	return bike


func _build_heli() -> Node3D:
	var heli: Node3D = _assemble([
		[Vector3(2.4, 2.2, 5.0), Vector3(0, 0, 0), BLACK],
		[Vector3(0.5, 0.5, 6.0), Vector3(0, 0.5, 5.2), BLACK],
		[Vector3(0.1, 1.6, 1.0), Vector3(0, 1.0, 8.0), BLACK],
		[Vector3(0.1, 0.1, 4.0), Vector3(-1.0, -1.5, 0), BLACK],
		[Vector3(0.1, 0.1, 4.0), Vector3(1.0, -1.5, 0), BLACK],
		[Vector3(2.45, 0.1, 0.04), Vector3(0, 0.3, -2.52), RED, true],
		[Vector3(1.8, 0.7, 0.04), Vector3(0, 0.5, -2.51), WHITE, true],
	])
	_rotor = Node3D.new()
	_rotor.position.y = 1.4
	heli.add_child(_rotor)
	for a: float in [0.0, PI * 0.5]:
		var blade: Node3D = _box_part(Vector3(13.0, 0.05, 0.35), BLACK)
		blade.rotation.y = a
		_rotor.add_child(blade)
	return heli


func _build_truck() -> Node3D:
	return _assemble([
		[Vector3(3.2, 3.4, 8.0), Vector3(0, 2.2, 1.5), BLACK],
		[Vector3(3.0, 3.0, 3.0), Vector3(0, 1.9, -4.0), BLACK],
		[Vector3(3.5, 1.3, 0.7), Vector3(0, 0.9, -5.8), BLACK],
		[Vector3(3.0, 0.1, 0.05), Vector3(0, 3.3, -5.52), RED, true],
		[Vector3(0.9, 0.5, 0.05), Vector3(-1.0, 1.9, -5.53), WHITE * 2.0, true],
		[Vector3(0.9, 0.5, 0.05), Vector3(1.0, 1.9, -5.53), WHITE * 2.0, true],
		[Vector3(3.6, 1.2, 1.2), Vector3(0, 0.6, -2.5), BLACK],
		[Vector3(3.6, 1.2, 1.2), Vector3(0, 0.6, 3.5), BLACK],
	])
