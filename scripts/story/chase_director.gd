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


func _ready() -> void:
	_car = get_node(car_path)
	_kid = get_node(daughter_path)
	_cam = get_node(camera_path)
	_intersection = get_node_or_null(intersection_path)
	_cam.anchor = _car.driver_eye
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
		_radio.stop()  # the radio cuts, the chase score slams in
		Music.play("chase", 0.15)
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
		_heli_sound = Sfx.play_loop_3d("rotor_loop", _heli, 0.0, 20.0)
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
		_heli.rotation.y = deg_to_rad(-90.0)  # nose along its travel (+X)
		_heli.rotation.x = deg_to_rad(lerpf(9.0, -7.0, smoothstep(1.8, 3.2, hk)))  # flare, then dip away
		(_heli as VehicleProp).spin_rotors(delta * 30.0)
		if _spot != null and _heli.visible:
			_spot.look_at(car_pos + Vector3(0, 0.8, 0), Vector3.UP)
		if hk > 7.0:
			_heli.visible = false
			if _heli_sound != null:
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
	Music.stop(0.05)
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


# --- Vehicles (Blender models, spec 15) ------------------------------------------

func _box_part(size: Vector3, color: Color, glow: bool = false) -> Node3D:
	var b: BoxMesh = BoxMesh.new()
	b.size = size
	return NeonParts.create(b, color, 0.02, NeonParts.LINE_MATERIAL if glow else null)


## Builds every antagonist vehicle up front (line meshes take a moment), so
## nothing hitches when it appears.
func _prebuild() -> void:
	_pre["suv"] = VehicleProp.create("suv", BLACK, 0.014)
	(_pre["suv"] as VehicleProp).add_lamps(["LampL", "LampR"], WHITE, 2.5, 30.0, 28.0)
	_pre["bike0"] = VehicleProp.create("motorcycle", BLACK, 0.008)
	_pre["bike1"] = VehicleProp.create("motorcycle", BLACK, 0.008)
	_pre["heli"] = VehicleProp.create("helicopter", BLACK, 0.02)
	_pre["truck"] = VehicleProp.create("armored_truck", BLACK, 0.022)
	(_pre["truck"] as VehicleProp).add_lamps(["LampL", "LampR"], WHITE, 9.0, 45.0, 32.0)


func _build_suv() -> Node3D:
	return _pre["suv"]


func _build_bike() -> Node3D:
	var bike: Node3D = _pre["bike%d" % _bikes.size()]
	bike.visible = false
	return bike


func _build_heli() -> Node3D:
	var heli: VehicleProp = _pre["heli"]
	_spot = heli.part("Spot")
	if _spot != null:
		_add_spotlight(_spot)
	return heli


func _build_truck() -> Node3D:
	return _pre["truck"]


## The helicopter's searchlight: a real spot plus a faint additive beam.
func _add_spotlight(at: Node3D) -> void:
	var light: SpotLight3D = SpotLight3D.new()
	light.light_color = Color(1.0, 0.96, 0.88)
	light.light_energy = 2.5
	light.spot_range = 60.0
	light.spot_angle = 7.0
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
