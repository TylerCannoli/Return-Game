class_name ChaseDirector
extends Node3D
## Beat 2–3: the drive home becomes a chase, then the crash. On rails: the car
## runs a speed profile along a fixed path (main road north, the hard left into
## the side street) in WORLD time, so forced Surge beats slow everything. The set
## pieces (ramp, side street, cross street) are placed by tools/gen_chase.py with
## the same numbers. See docs/specs/10-inciting-incident.md ("The chase timeline").

const NEXT_SCENE: String = "res://scenes/story/wake.tscn"
const SPEAKER_KID: String = "DAUGHTER"
const BLACK: Color = Color(0.22, 0.22, 0.27)
const RED: Color = Color(1.0, 0.1, 0.15)
const WHITE: Color = Color(1.0, 0.96, 0.85)

# --- Speed profile ---------------------------------------------------------------------
const CRUISE: float = 14.0
const FLAT_OUT: float = 34.0
const ACCEL: float = 8.0
const V_TURN: float = 16.0      ## Speed through the hard left.
const BRAKE: float = 16.0
const SIDE_SPEED: float = 30.0  ## Flooring it again in the side street.
const SIDE_ACCEL: float = 7.0
const T_TAIL: float = 13.0
const T_FLOOR: float = 18.5

# --- The path (shared with tools/gen_chase.py) -------------------------------------------
const LANE: float = 1.8
const SIDE_Z: float = -880.0
const CROSS_X: float = -48.0
const TURN_R: float = 10.0
const TURN_Z: float = SIDE_Z - LANE + TURN_R         ## Where the turn starts (main road).
const S_TURN: float = -TURN_Z
const S_TURN_END: float = S_TURN + PI * 0.5 * TURN_R
const SIDE_RUN: float = 40.0                          ## Side street, turn end -> impact.
const S_IMPACT: float = S_TURN_END + SIDE_RUN
const S_BRAKE: float = S_TURN - (FLAT_OUT * FLAT_OUT - V_TURN * V_TURN) / (2.0 * BRAKE)
## The car's centre at impact and the wreck's resting offset from it (the wake scene).
const IMPACT_POS: Vector3 = Vector3(LANE - TURN_R - SIDE_RUN, 0.0, SIDE_Z - LANE)
const ROLL_OFFSET: Vector3 = Vector3(-3.0, 0.0, 13.0)

# --- The bike jump (ramp from gen_chase.py) ----------------------------------------------
const T_BIKES: float = 25.0        ## First bike leaves the lip.
const RAMP_LIP: Vector3 = Vector3(4.8, 1.6, -480.0)
const RAMP_YAW: float = 18.0
const RAMP_PITCH: float = 16.6
const RAMP_LEN: float = 5.6
const BIKE_APPROACH: float = 45.0  ## m/s up the shoulder (they overtake the car).
const BIKE_UP: float = 30.0        ## m/s up the ramp.
const BIKE_FLY: float = 1.15       ## Seconds in the air.
const BIKE_RANGE: float = 28.0     ## Metres along the jump line.
const BIKE_APEX: float = 3.6

# --- Helicopter, truck -------------------------------------------------------------------
const T_HELI: float = 32.5
const HELI_HOVER: Vector3 = Vector3(0.0, 5.2, SIDE_Z - 13.0)
const TRUCK_SPEED: float = 26.0
const TRUCK_FRONT: float = 5.95
const BEAM_LENGTH: float = 26.0
const BEAM_SHADER: String = """
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled;
void fragment() {
	float along = 1.0 - UV.y;
	float rim = pow(abs(dot(NORMAL, VIEW)), 1.5);
	ALBEDO = vec3(1.0, 0.95, 0.85) * 0.09 * along * rim;
}
"""

## Lines: [time, speaker, text]. "Hang on!" and "DAD!" fire on their beats.
const LINES: Array = [
	[2.0, SPEAKER_KID, "Can we play my song? Pleeease?"],
	[4.6, "RHETT", "Again? Okay. Again."],
	[8.0, SPEAKER_KID, "♪ La la la, la la la la... ♪"],
	[12.0, "RHETT", "..."],
	[15.0, "RHETT", "We've got company."],
	[17.0, SPEAKER_KID, "Dad?"],
	[18.6, "RHETT", "Hold on, kiddo."],
	[21.0, SPEAKER_KID, "Dad, I'm scared!"],
	[22.6, "RHETT", "I know. Stay down. Head down."],
	[28.4, "RHETT", "Six months. They said I could walk away."],
	[34.6, SPEAKER_KID, "Daddy, the light!"],
	[38.8, "RHETT", "Almost clear. Almost—"],
]

@export var car_path: NodePath
@export var daughter_path: NodePath
@export var camera_path: NodePath

var t: float = 0.0
var dist: float = 0.0
var speed: float = CRUISE

var _car: NeonCar
var _kid: Daughter
var _cam: SeatedCamera
var _line_i: int = 0
var _suv: Node3D
var _bikes: Array[VehicleProp] = []
var _riders: Array[Dictionary] = []
var _heli: Node3D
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
var _pre: Dictionary = {}
var _spot: Node3D
var _t_impact: float = 0.0  ## Predicted from the profile (truck timing).
var _pitch: float = 0.0
var _roll: float = 0.0
var _heli_from: Vector3


func _ready() -> void:
	_car = get_node(car_path)
	_kid = get_node(daughter_path)
	_cam = get_node(camera_path)
	_cam.anchor = _car.driver_eye
	_t_impact = predict_impact_time()
	_prebuild()
	_kid.sit_on(_car.back_seat)
	Surge.enabled = false
	GameEvents.combat_hud_visible.emit.call_deferred(false)
	Music.stop(1.0)
	Ambience.set_default("", 1.0)  # no bed: the engine and the radio fill the car
	_engine = _loop_player("engine_loop", -10.0)
	_radio = _radio_player()
	Story.set_black(1.0)
	Story.fade_to(0.0, 1.6)
	_place_car()


## Prebuilt vehicles that never entered the tree (the scene ended first) are freed here.
func _exit_tree() -> void:
	for v: Variant in _pre.values():
		var n: Node = v as Node
		if is_instance_valid(n) and not n.is_inside_tree() and n.get_parent() == null:
			n.free()


## A looping in-car sound on the World bus (its pitch follows the time scale in _process).
## Missing file: a silent player, so the rest of the director needn't check.
func _loop_player(sound: String, db: float) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = Sfx.play_loop(sound, &"World", db, self)
	if p == null:
		p = AudioStreamPlayer.new()
		add_child(p)
	return p


## The car radio: her song (music/radio_song.ogg) if it exists, else the radio_loop placeholder.
func _radio_player() -> AudioStreamPlayer:
	if not Music.has_slot("radio_song"):
		return _loop_player("radio_loop", -8.0)
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.stream = Sfx.make_loop_stream(load(Music.slot_path("radio_song")) as AudioStream)
	p.volume_db = -10.0
	p.bus = &"World"
	p.tree_exiting.connect(p.stop)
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


## Dev/capture: runs the chase forward to world time [param target] in fixed steps.
func seek(target: float, step: float = 1.0 / 60.0) -> void:
	while t < target and not _ended:
		_process(step)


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


# --- Path and profile -------------------------------------------------------------------

## The car's ground position at path distance [param s] (negative s: behind the start).
static func path_pos(s: float) -> Vector3:
	if s <= S_TURN:
		return Vector3(LANE, 0.0, -s)
	if s <= S_TURN_END:
		var a: float = (s - S_TURN) / TURN_R
		return Vector3(LANE - TURN_R + TURN_R * cos(a), 0.0, TURN_Z - TURN_R * sin(a))
	return Vector3(LANE - TURN_R - (s - S_TURN_END), 0.0, TURN_Z - TURN_R)


## Heading (yaw, radians; 0 = north/-Z, PI/2 = west/-X) at path distance [param s].
static func path_yaw(s: float) -> float:
	return clampf((s - S_TURN) / TURN_R, 0.0, PI * 0.5)


## One step of the speed profile: returns the new speed.
static func profile_speed(s: float, v: float, floored: bool, delta: float) -> float:
	var target: float = FLAT_OUT if floored else CRUISE
	var acc: float = ACCEL
	if s >= S_TURN_END:
		target = SIDE_SPEED
		acc = SIDE_ACCEL
	elif s >= S_BRAKE:
		target = V_TURN
		acc = BRAKE
	return move_toward(v, target, acc * delta)


## World time at which the car reaches the impact point (the profile is deterministic).
static func predict_impact_time() -> float:
	var step: float = 1.0 / 240.0
	var tt: float = 0.0
	var s: float = 0.0
	var v: float = CRUISE
	while s < S_IMPACT and tt < 120.0:
		v = profile_speed(s, v, tt >= T_FLOOR, step)
		s += v * step
		tt += step
	return tt


## Seconds until impact: exact in the side street (constant acceleration), else predicted.
func _eta() -> float:
	if dist < S_TURN_END:
		return _t_impact - t
	var r: float = maxf(S_IMPACT - dist, 0.0)
	return (-speed + sqrt(speed * speed + 2.0 * SIDE_ACCEL * r)) / SIDE_ACCEL


func _drive(delta: float) -> void:
	if t >= T_FLOOR and _once("floor"):
		_floored = true
		_radio.stop()  # the radio cuts, the chase score slams in
		Music.play("chase", 0.15)
		Sfx.play("rev", -2.0, 0.0)
		_cam.shake = 0.4
	if dist >= S_BRAKE and _once("brake"):
		# The helicopter's in the road: stand on the brakes and throw it left.
		Sfx.play("tyre_screech", 0.0, 0.0)
		Story.say("RHETT", "Hang on!", 1.4)
		_cam.shake = 0.7
	if dist >= S_TURN_END and _once("side"):
		Sfx.play("rev", 0.0, 0.0)
	speed = profile_speed(dist, speed, _floored, delta)
	dist += speed * delta
	_place_car(delta)
	if dist >= S_IMPACT:
		_begin_crash()


## Puts the car on the path with body motion: nose dive under braking, roll in the turn.
func _place_car(delta: float = 0.0) -> void:
	var braking: bool = dist >= S_BRAKE and dist < S_TURN_END
	var turning: bool = dist >= S_TURN and dist < S_TURN_END
	var k: float = 1.0 - exp(-8.0 * delta)
	_pitch = lerpf(_pitch, -0.035 if braking and not turning else 0.0, k)
	_roll = lerpf(_roll, -0.075 if turning else 0.0, k)
	_car.global_position = path_pos(dist)
	_car.rotation = Vector3(_pitch, path_yaw(dist), _roll + sin(t * 7.0) * 0.004 * speed / FLAT_OUT)
	if braking:
		# Look into the turn.
		_cam.look_toward(path_pos(dist + 16.0) + Vector3(0, 1.2, 0), 0.06)


# --- Actors ----------------------------------------------------------------------------

func _update_actors(delta: float) -> void:
	var car_pos: Vector3 = _car.global_position
	# The tail: a black SUV closing the gap, following the same path.
	if t >= T_TAIL and _suv == null:
		_suv = _pre["suv"]
		add_child(_suv)
	if _suv != null and not _crashed:
		var gap: float = lerpf(70.0, 13.0, clampf((t - T_TAIL) / 11.0, 0.0, 1.0)) + sin(t * 0.9) * 1.5
		var sd: float = dist - gap
		_suv.global_position = path_pos(sd) + Vector3(sin(t * 0.6) * 0.5, 0, 0).rotated(Vector3.UP, path_yaw(sd))
		_suv.rotation.y = path_yaw(sd)
	_update_bikes(car_pos)
	_update_heli(car_pos, delta)
	_update_truck(car_pos)


## The two Silva elites: up the right shoulder past the car, off the road-works ramp,
## across the market-lane junction, and down in the left lane ahead.
func _update_bikes(car_pos: Vector3) -> void:
	if t >= T_BIKES - 3.4 and _once("bikes"):
		for i: int in 2:
			var bike: VehicleProp = _pre["bike%d" % i]
			add_child(bike)
			_bikes.append(bike)
		Sfx.play("rev", 0.0, 0.1)
	if _bikes.is_empty():
		return
	var d: Vector3 = Vector3(-sin(deg_to_rad(RAMP_YAW)), 0.0, -cos(deg_to_rad(RAMP_YAW)))
	var run: float = RAMP_LEN * cos(deg_to_rad(RAMP_PITCH))
	var base: Vector3 = Vector3(RAMP_LIP.x, 0.0, RAMP_LIP.z) - d * run
	var t_up: float = RAMP_LEN / BIKE_UP
	for i: int in _bikes.size():
		var bike: VehicleProp = _bikes[i]
		var tau: float = t - (T_BIKES + i * 0.32)
		var range_i: float = BIKE_RANGE + i * 2.5
		var pos: Vector3
		var yaw: float = deg_to_rad(RAMP_YAW)
		var pitch: float = 0.0
		var lean: float = 0.0
		if tau < -t_up:
			pos = base + Vector3(0.0, 0.0, BIKE_APPROACH * (-t_up - tau))
			yaw = deg_to_rad(RAMP_YAW) * clampf(1.0 + (tau + t_up) / 0.25, 0.0, 1.0)
		elif tau < 0.0:
			var u: float = (tau + t_up) / t_up
			pos = base.lerp(Vector3(RAMP_LIP.x, 0.0, RAMP_LIP.z), u) + Vector3(0, RAMP_LIP.y * u, 0)
			pitch = deg_to_rad(RAMP_PITCH)
		elif tau < BIKE_FLY:
			var k: float = tau / BIKE_FLY
			var flat: Vector3 = Vector3(RAMP_LIP.x, 0.0, RAMP_LIP.z) + d * range_i * k
			pos = flat + Vector3(0, RAMP_LIP.y * (1.0 - k) + 4.0 * BIKE_APEX * k * (1.0 - k), 0)
			var dy: float = (-RAMP_LIP.y + 4.0 * BIKE_APEX * (1.0 - 2.0 * k)) / range_i
			pitch = atan(dy) * 0.8
			lean = sin(k * PI) * 0.12 * (1 if i == 0 else -1)
		else:
			var tl: float = tau - BIKE_FLY
			var land: Vector3 = Vector3(RAMP_LIP.x, 0.0, RAMP_LIP.z) + d * range_i
			var e: float = smoothstep(0.0, 0.9, tl)
			var x: float = lerpf(land.x, -3.4 - i * 1.4, e)
			var along: float = (BIKE_RANGE / BIKE_FLY) * tl + 9.0 * tl * tl
			pos = Vector3(x, 0.0, land.z + d.z * along)
			yaw = deg_to_rad(RAMP_YAW) * (1.0 - e)
			pitch = -0.08 * maxf(0.0, 1.0 - tl / 0.2)  # front end compresses on landing
			bike.visible = tl < 3.6
			if i == 0 and tl > 0.35 and tl < 3.2:
				VehicleCrew.pose_aiming(_riders[i], bike, car_pos + Vector3(0, 1.1, 0))
			elif i == 0 and tl >= 3.2 and _once("bike_bars"):
				VehicleCrew.pose_riding(_riders[i], bike)
		if tau < BIKE_FLY:
			bike.visible = true
		bike.global_position = pos
		bike.rotation = Vector3(pitch, yaw, lean)
	if t >= T_BIKES + 0.3 and _once("surge_bikes"):
		Surge.force(2.5)
		_cam.look_toward(RAMP_LIP + d * 13.0 + Vector3(0, 3.0, 0), 0.6)


## The helicopter drops into the main road beyond the side street, nose and searchlight
## at the car: the road is blocked, so Rhett takes the hard left. Then it climbs to follow.
func _update_heli(car_pos: Vector3, delta: float) -> void:
	if t >= T_HELI and _heli == null:
		_heli = _pre["heli"]
		add_child(_heli)
		_heli_sound = Sfx.play_loop_3d("rotor_loop", _heli, 0.0, 20.0)
	if _heli == null or not _heli.visible:
		return
	var hk: float = t - T_HELI
	var hp: Vector3
	var pitch: float = 0.0
	var yaw: float = PI
	if hk < 3.3:
		var e: float = smoothstep(0.0, 1.0, hk / 3.3)
		hp = Vector3(0.0, 55.0, SIDE_Z - 170.0).lerp(HELI_HOVER, e)
		pitch = deg_to_rad(lerpf(-6.0, 14.0, smoothstep(0.45, 0.95, e)))  # nose down in, flare at the end
		yaw = PI + deg_to_rad(-22.0 * (1.0 - e))
		_heli_from = hp
	elif dist < S_TURN_END + 6.0:
		hp = HELI_HOVER + Vector3(sin(t * 1.3) * 0.4, sin(t * 2.1) * 0.3, 0)
		pitch = deg_to_rad(4.0 * maxf(0.0, 1.0 - (hk - 3.3) / 0.8))
		var to: Vector3 = car_pos - hp
		yaw = atan2(-to.x, -to.z)
		_heli_from = hp
	else:
		if _once("heli_climb"):
			_done_events["heli_climb_t"] = t
		var ck: float = smoothstep(0.0, 1.0, (t - float(_done_events["heli_climb_t"])) / 3.0)
		hp = _heli_from.lerp(Vector3(-1.5, 40.0, SIDE_Z - 14.0), ck)  # straight up out of the canyon
		var to2: Vector3 = car_pos - hp
		yaw = atan2(-to2.x, -to2.z)
		pitch = deg_to_rad(-8.0 * sin(ck * PI))
	_heli.global_position = hp
	_heli.rotation = Vector3(pitch, yaw, 0.0)
	(_heli as VehicleProp).spin_rotors(delta * 30.0)
	if _spot != null:
		_spot.look_at(car_pos + Vector3(0, 0.8, 0), Vector3.UP)
	if hk >= 3.5 and _once("surge_heli"):
		Surge.force(1.6)
		_cam.look_toward(HELI_HOVER + Vector3(0, -0.5, 0), 0.7)


## The armoured truck (driver + Garett in the cab) comes down the cross street's north
## arm and T-bones the car's passenger side as it crosses.
func _update_truck(car_pos: Vector3) -> void:
	var eta: float = _eta()
	if not _crashed and _truck == null and eta <= 3.2:
		_truck = _pre["truck"]
		add_child(_truck)
	if _truck != null and not _crashed:
		var hit_z: float = IMPACT_POS.z - 0.95 - TRUCK_FRONT
		_truck.global_position = Vector3(IMPACT_POS.x, 0.0, hit_z - TRUCK_SPEED * maxf(eta, 0.0))
		_truck.rotation.y = PI  # nose south (+Z)
	if _truck != null and eta <= 0.45 and _once("surge_truck"):
		Surge.force(3.0)
		_kid.reach()
		Story.say(SPEAKER_KID, "DAD!", 1.8)
		_cam.look_toward(_truck.global_position + Vector3(0, 2.4, 3.6), 0.85)


func _begin_crash() -> void:
	_crashed = true
	_impact_pos = _car.global_position
	Sfx.play("crash", 4.0, 0.0)
	Story.hit(Vector2(0.75, 0.45), 9)
	Story.set_grade(0.25, 0.1, 0.0, 0.0)
	_cam.shake = 1.0
	_engine.stop()
	Music.stop(0.05)
	if _suv != null:
		_suv.visible = false


## 2.5 rolls, shoved toward the car's left (the truck's direction) and sliding on a little.
func _rollover(delta: float) -> void:
	_roll_t += delta
	var k: float = clampf(_roll_t / 2.4, 0.0, 1.0)
	var e: float = 1.0 - pow(1.0 - k, 2.0)
	var roll: float = 2.5 * TAU * e
	_car.global_position = _impact_pos + ROLL_OFFSET * e + Vector3(0, absf(sin(roll * 0.5)) * 0.9 + 0.2 * (1.0 - k), 0)
	_car.rotation = Vector3(0.0, PI * 0.5 + deg_to_rad(25.0) * e, roll)
	if _truck != null:
		_truck.global_position += Vector3(0, 0, TRUCK_SPEED * 0.3 * (1.0 - k) * delta)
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


# --- Vehicles (Blender models, spec 15) ------------------------------------------

## Builds every antagonist vehicle and its crew up front (line meshes take a moment),
## so nothing hitches when it appears.
func _prebuild() -> void:
	_pre["suv"] = VehicleProp.create("suv", BLACK, 0.014)
	(_pre["suv"] as VehicleProp).add_lamps(["LampL", "LampR"], WHITE, 2.5, 30.0, 28.0)
	for i: int in 2:
		var bike: VehicleProp = VehicleProp.create("motorcycle", BLACK, 0.008)
		bike.add_to_group("dynamic")
		bike.visible = false
		_riders.append(VehicleCrew.seat_rider(bike))
		_pre["bike%d" % i] = bike
	var heli: VehicleProp = VehicleProp.create("helicopter", BLACK, 0.02)
	_spot = heli.part("Spot")
	if _spot != null:
		_add_spotlight(_spot)
	_pre["heli"] = heli
	var truck: VehicleProp = VehicleProp.create("armored_truck", BLACK, 0.022)
	truck.add_lamps(["LampL", "LampR"], WHITE, 9.0, 45.0, 32.0)
	VehicleCrew.seat_truck_crew(truck)
	var cab_light: OmniLight3D = OmniLight3D.new()  # dash glow so the crew reads through the glass
	cab_light.light_color = Color(1.0, 0.55, 0.4)
	cab_light.light_energy = 0.6
	cab_light.omni_range = 2.2
	cab_light.position = Vector3(0, 2.3, -4.6)
	truck.add_child(cab_light)
	_pre["truck"] = truck
	for k: String in ["suv", "heli", "truck"]:
		(_pre[k] as Node).add_to_group("dynamic")


## The helicopter's searchlight: a real spot plus a faint additive beam.
func _add_spotlight(at: Node3D) -> void:
	var light: SpotLight3D = SpotLight3D.new()
	light.light_color = Color(1.0, 0.96, 0.88)
	light.light_energy = 4.0
	light.spot_range = 70.0
	light.spot_angle = 8.0
	light.spot_attenuation = 0.4
	light.shadow_enabled = false
	at.add_child(light)
	var cone: CylinderMesh = CylinderMesh.new()
	cone.top_radius = 0.12
	cone.bottom_radius = 3.6
	cone.height = BEAM_LENGTH
	cone.radial_segments = 16
	cone.rings = 1
	cone.cap_top = false
	cone.cap_bottom = false
	var beam: MeshInstance3D = MeshInstance3D.new()
	beam.name = "Beam"
	beam.mesh = cone
	beam.rotation.x = PI * 0.5  # cylinder top (narrow) at the lamp, wide end along -Z
	beam.position.z = -BEAM_LENGTH * 0.5
	beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var sh: Shader = Shader.new()
	sh.code = BEAM_SHADER
	var mat: ShaderMaterial = ShaderMaterial.new()
	mat.shader = sh
	beam.material_override = mat
	light.add_child(beam)
