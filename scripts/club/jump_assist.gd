class_name JumpAssist
extends Node3D
## The roof jump (spec 23c). Sits on the launch lip at PRISM's roof edge; its local -Z
## points out over the drop. Each frame it judges Rhett's leap ([method evaluate]):
## sprinting off the ramp toward the helicopter (a forgiving window: speed, lane, angle)
## or any leap that brings him near the open door (the near-miss catch) hands over to a
## scripted assist: forced Surge slow motion, the leap carried along an arc into the
## cabin, a third-person beat of Rhett mid-air (duster, collar, fedora) between two
## first-person moments, then the landing. A miss (falling well below the lip) fades out
## and puts him back on the roof checkpoint: no death, no reload.
## is_done() (a MissionStep condition) turns true on landing.

signal leap_started
signal landed
signal missed

enum Verdict { NONE, ASSIST, MISS }

## Lane half-width around the lip centre (m), minimum outward speed (m/s, player time;
## sprint 8.5, walk 5), maximum angle between the run and the door (deg).
@export var lane_half: float = 3.2
@export var min_speed: float = 5.6
@export var max_angle_deg: float = 40.0
## Any airborne point this close to the door is caught.
@export var catch_radius: float = 3.6
## Below the lip by this much (m) = a miss.
@export var fail_drop: float = 8.0
## Real seconds of the scripted leap.
@export var leap_time: float = 2.3
@export var apex: float = 1.6

const RHETT_COLOR: Color = Color(0.45, 0.85, 1.0)
const RHETT_COAT: Color = Color(0.55, 0.48, 0.78)

var done: bool = false
var leaping: bool = false
var _heli: ClubHelicopter
var _player: CharacterBody3D
var _p0: Vector3
var _start_usec: int = 0
var _cam: Camera3D
var _double: Node3D
var _double_piv: Dictionary = {}
var _cam_side: Vector3
var _resetting: bool = false
var _landed_usec: int = 0
## Dev/captures: "club_leap_t=0.45" holds the leap at that progress.
var _hold_t: float = -1.0


func _ready() -> void:
	_heli = get_parent().get_node_or_null("Helicopter") as ClubHelicopter
	for a: String in OS.get_cmdline_user_args():
		if a.begins_with("club_leap_t="):
			_hold_t = a.substr(12).to_float()


func is_done() -> bool:
	return done


## Marks the jump done (checkpoint resume past it).
func mark_done() -> void:
	done = true


## Judges a leap in the lip's own space (-Z = out, y = 0 at the lip top): the player's
## feet [param p], velocity [param v] (player time), whether on the floor, and the door.
static func evaluate(p: Vector3, v: Vector3, on_floor: bool, door: Vector3, lane: float, speed_min: float,
		angle_max_deg: float, catch_r: float, drop: float) -> Verdict:
	# Only a fall out past the lip counts (falls elsewhere are the level's business).
	if p.y < -drop and -p.z > 0.3 and absf(p.x) < lane * 3.0:
		return Verdict.MISS
	if on_floor:
		return Verdict.NONE
	if p.distance_to(door) <= catch_r:
		return Verdict.ASSIST
	var out: float = -p.z
	if out < -1.2 or out > 7.0 or absf(p.x) > lane or p.y < -2.5:
		return Verdict.NONE
	var hv: Vector2 = Vector2(v.x, v.z)
	if -v.z < speed_min:
		return Verdict.NONE
	var to_door: Vector2 = Vector2(door.x - p.x, door.z - p.z)
	if rad_to_deg(absf(hv.angle_to(to_door))) > angle_max_deg:
		return Verdict.NONE
	return Verdict.ASSIST


## A point on the leap's arc at [param t] (0..1): a quadratic Bezier from [param a] to
## [param b] whose top is [param rise] above the higher end.
static func arc_point(a: Vector3, b: Vector3, rise: float, t: float) -> Vector3:
	var peak: float = maxf(a.y, b.y) + rise
	var c: Vector3 = (a + b) * 0.5
	c.y = 2.0 * peak - (a.y + b.y) * 0.5
	var u: float = 1.0 - t
	return a * (u * u) + c * (2.0 * u * t) + b * (t * t)


func _process(_delta: float) -> void:
	if _player == null or not is_instance_valid(_player):
		_player = get_tree().get_first_node_in_group("player") as CharacterBody3D
		return
	if done:
		_ride()
		return
	if leaping:
		_tick_leap()
		return
	if _heli == null or _resetting or _heli.state == ClubHelicopter.State.PARKED:
		return
	var inv: Transform3D = global_transform.affine_inverse()
	var vel: Variant = _player.get("_velocity_p")
	var v: Vector3 = vel if vel is Vector3 else _player.velocity
	var verdict: Verdict = evaluate(inv * _player.global_position, inv.basis * v, _player.is_on_floor(),
		inv * _heli.door_point(), lane_half, min_speed, max_angle_deg, catch_radius, fail_drop)
	if verdict == Verdict.ASSIST:
		start_leap()
	elif verdict == Verdict.MISS:
		_reset_to_roof()


## Takes over: slow motion, the scripted arc into the cabin.
func start_leap() -> void:
	if leaping or done or _player == null:
		return
	leaping = true
	_p0 = _player.global_position
	_start_usec = Time.get_ticks_usec()
	_player.process_mode = Node.PROCESS_MODE_DISABLED
	_player.set("invulnerable", true)
	Surge.force(leap_time + 0.6)
	Sfx.play("jump", -6.0, 0.0)
	Sfx.play("surge_in", -4.0, 0.0)
	_build_cinematic()
	leap_started.emit()


func leap_progress() -> float:
	var t: float = clampf((Time.get_ticks_usec() - _start_usec) / 1_000_000.0 / leap_time, 0.0, 1.0)
	if _hold_t >= 0.0:
		t = minf(t, _hold_t)
		Surge.force(1.0)
	return t


func _tick_leap() -> void:
	var t: float = leap_progress()
	var target: Vector3 = _heli.door_point()
	var e: float = t * (1.15 - 0.15 * t)  # a touch faster off the lip, settling into the door
	var pos: Vector3 = arc_point(_p0, target, apex, e)
	_player.global_position = pos
	var head: Node3D = _player.find_child("Head", true, false) as Node3D
	var pcam: Camera3D = _player.find_child("Camera", true, false) as Camera3D
	# First person: turn toward the doorway.
	var look: Vector3 = _heli.door_centre() + Vector3(0.0, 0.2, 0.0) if t < 0.7 else _heli.garett_face()
	var to: Vector3 = look - (pos + Vector3.UP * 1.6)
	var yaw: float = atan2(-to.x, -to.z)
	var pitch: float = atan2(to.y, Vector2(to.x, to.z).length())
	var k: float = clampf(t * 4.0, 0.0, 1.0)
	_player.rotation.y = lerp_angle(_player.rotation.y, yaw, 0.25 * k + 0.02)
	if head != null:
		head.rotation.x = lerpf(head.rotation.x, pitch, 0.2 * k + 0.02)
	# The third-person beat in the middle of the leap.
	var cine: bool = t > 0.2 and t < 0.68
	if _cam != null:
		if cine and not _cam.current:
			_cam.make_current()
		elif not cine and _cam.current and pcam != null:
			pcam.make_current()
		if cine:
			_cam.global_position = _cam_side + (pos - _p0) * 0.35
			_cam.look_at(pos.lerp(target, 0.45) + Vector3(0, 0.6, 0))
	_set_viewmodel(not cine)
	if _double != null:
		_double.visible = cine
		_double.global_position = pos
		var d: Vector3 = target - _p0
		_double.rotation.y = atan2(-d.x, -d.z)
		(_double_piv.get("Visual", _double) as Node3D).rotation.x = lerpf(-0.45, 0.25, t)
	if t >= 1.0:
		_land()


func _land() -> void:
	leaping = false
	done = true
	_landed_usec = Time.get_ticks_usec()
	_set_viewmodel(true)
	if _double != null:
		_double.queue_free()
		_double = null
	if _cam != null:
		_cam.queue_free()
		_cam = null
	var pcam: Camera3D = _player.find_child("Camera", true, false) as Camera3D
	if pcam != null:
		pcam.make_current()
	Sfx.play("land", 0.0, 0.0)
	Sfx.play("thump", -4.0, 0.05)
	landed.emit()


## After landing: Rhett rides in the doorway, crouched, the camera settling.
func _ride() -> void:
	if _heli == null:
		return
	var since: float = (Time.get_ticks_usec() - _landed_usec) / 1_000_000.0
	var dip: float = -0.45 * exp(-since * 4.0)
	_player.global_position = _heli.door_point() + Vector3(0.0, dip - 0.6, 0.0)
	var head: Node3D = _player.find_child("Head", true, false) as Node3D
	var to: Vector3 = _heli.garett_face() - (_player.global_position + Vector3.UP * 1.65)
	_player.rotation.y = lerp_angle(_player.rotation.y, atan2(-to.x, -to.z), 0.15)
	if head != null:
		head.rotation.x = lerpf(head.rotation.x, atan2(to.y, Vector2(to.x, to.z).length()), 0.15)


func _set_viewmodel(on: bool) -> void:
	var arsenal: Node3D = _player.find_child("Arsenal", true, false) as Node3D
	if arsenal != null:
		arsenal.visible = on


## The side camera and Rhett's stand-in (third-person shots only, DECISIONS #32).
func _build_cinematic() -> void:
	var target: Vector3 = _heli.door_point()
	var mid: Vector3 = (_p0 + target) * 0.5
	var across: Vector3 = (target - _p0).cross(Vector3.UP).normalized()
	if across.z < 0.0:
		across = -across  # from the Plaza side, the city behind
	_cam_side = mid + across * 12.0 + Vector3(0.0, 2.6, 0.0) - (target - _p0) * 0.35
	_cam = Camera3D.new()
	_cam.fov = 58.0
	_cam.near = 0.05
	_cam.far = 2000.0
	_scene().add_child(_cam)
	_cam.global_position = _cam_side
	_double = Node3D.new()
	_double.name = "RhettDouble"
	_double.add_to_group("dynamic")
	_scene().add_child(_double)
	_double_piv = NeonMannequin.build(_double, RHETT_COLOR)
	for piece: String in ["Duster", "TallCollar", "Fedora"]:
		Outfit.attach(_double_piv, piece, RHETT_COAT, 0.8)
	pose_leap(_double_piv)
	_double.visible = false


## A flying leap in the rig's manual mode: lead leg tucked, trail leg back, arms reaching.
static func pose_leap(p: Dictionary) -> void:
	var rot: Dictionary = {"HipL": 70.0, "KneeL": -95.0, "HipR": -30.0, "KneeR": -55.0,
		"ShoulderL": 115.0, "ShoulderR": 95.0, "ElbowL": -25.0, "ElbowR": -35.0}
	for k: String in rot:
		var n: Node3D = p.get(k) as Node3D
		if n != null:
			n.rotation.x = deg_to_rad(rot[k])


func _reset_to_roof() -> void:
	_resetting = true
	missed.emit()
	await Story.fade_to(1.0, 0.35)
	var cp: Node3D = _scene().find_child("CpRoof", true, false) as Node3D
	if cp != null and _player != null:
		_player.global_position = cp.global_position + Vector3(0.0, 0.4, 0.0)
		_player.rotation.y = cp.global_rotation.y
		_player.velocity = Vector3.ZERO
		_player.set("_velocity_p", Vector3.ZERO)
	await get_tree().create_timer(0.3, true, false, true).timeout
	GameEvents.tutorial_shown.emit("Sprint up the ramp and jump.", "Hold SHIFT, aim for the open door", 5.0)
	await Story.fade_to(0.0, 0.5)
	_resetting = false


## The running scene (the tree root's last child when current_scene isn't set, e.g. dev tools).
func _scene() -> Node:
	var cs: Node = get_tree().current_scene
	return cs if cs != null else get_tree().root.get_child(get_tree().root.get_child_count() - 1)
