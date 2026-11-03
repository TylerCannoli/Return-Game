class_name Pistol
extends Node3D
## Hitscan pistol with neon viewmodel. Child of the player Camera3D.
## Timing runs in player time (unaffected by Surge); VFX run in world time.
## See docs/specs/04-weapons.md and docs/specs/17-viewmodel.md (hands + animation).

const TRACER_SCENE: PackedScene = preload("res://scenes/combat/tracer.tscn")
const SPARKS_SCENE: PackedScene = preload("res://scenes/combat/impact_sparks.tscn")
const CASING_SCENE: PackedScene = preload("res://scenes/combat/casing.tscn")
const VM_LINE: Material = preload("res://assets/materials/viewmodel_line.tres")
const VM_FACE: Material = preload("res://assets/materials/viewmodel_face.tres")
const RAY_MASK: int = (1 << 0) | (1 << 3)  # world + hitboxes
const MODEL_SCENE: String = "res://assets/models/pistol/pistol.glb"
const INSPECT_ACTION: StringName = &"inspect"
## Reload sounds at reload progress p, matching _reload_pose: the mag drops at
## 0.12, the new one seats at 0.7 (the slap), the slide releases at 0.85 (empty reloads only).
const RELOAD_CUES: Array = [[0.12, "mag_out", false], [0.7, "mag_in", false], [0.85, "slide", true]]
## Meshes that move together with the left wrist (PivotL in the model).
const LEFT_RIG: Array[String] = ["HandL", "ArmL", "SleeveL", "GlowL"]
## Model-space point the viewmodel poses rotate around (the gripping hands).
const POSE_PIVOT: Vector3 = Vector3(0.0, -0.06, 0.03)

## Viewmodel line style (style test, docs/specs/11-art-style.md):
## BLUEPRINT = feature edges only; WIREFRAME = every edge; HYBRID = bright
## feature edges over a faint full wireframe; BOXES = the original placeholder.
enum ViewStyle { BLUEPRINT, WIREFRAME, HYBRID, BOXES }

@export_group("Stats")
@export var damage: float = 25.0
@export var fire_interval: float = 0.14
@export var mag_size: int = 12
@export var reload_time: float = 1.1
@export var max_range: float = 120.0

@export_group("Feel")
@export var view_style: ViewStyle = ViewStyle.BLUEPRINT
@export var model_color: Color = Color(0.88, 0.84, 1.0)
@export var hand_color: Color = Color(0.45, 0.85, 1.0)
@export var sleeve_color: Color = Color(0.55, 0.48, 0.78)
@export var tracer_color: Color = Color(1.0, 0.9, 1.0)
@export var spark_color: Color = Color(1.0, 0.85, 0.95)
@export var glow_boost: float = 1.3
@export var recoil_pitch_deg: float = 1.2
@export var recoil_recover_speed: float = 14.0
@export var kick_back: float = 0.045
@export var kick_up_deg: float = 7.0
@export var kick_recover_speed: float = 16.0
@export var flash_duration_real: float = 0.05
## Rest orientation of the viewmodel (pitch, yaw, roll), applied on top of %Model's position.
@export var rest_angles_deg: Vector3 = Vector3(5.0, 18.0, 5.0)

@export_group("Animation")
@export var slide_travel: float = 0.022
@export var slide_back_time: float = 0.02
@export var slide_return_time: float = 0.07
@export var trigger_pull_deg: float = 16.0
@export var trigger_time: float = 0.08
@export var sway_amount: float = 0.035
@export var bob_amount: float = 0.007
@export var sprint_lower: float = 1.0
@export var inspect_time: float = 2.2
@export var draw_time: float = 0.45

var _in_mag: int = 12
var _cooldown: float = 0.0
var _reload_left: float = 0.0
var _kick: float = 0.0  ## 0..1 viewmodel kick amount
var _camera_recoil: float = 0.0  ## radians currently applied to camera pitch
var _flash_until_usec: int = 0
var _model_rest: Transform3D
var _slide_locked: bool = false
var _since_shot: float = 99.0
var _reload_empty: bool = false  ## this reload started with the slide locked
var _reload_cue: int = 0  ## reload sound cues already played (index into RELOAD_CUES)
var _inspect_left: float = 0.0
var _draw_left: float = 0.0
var _sprint: float = 0.0  ## 0..1 smoothed sprint pose
var _bob_phase: float = 0.0
var _bob_weight: float = 0.0
var _sway: Vector2 = Vector2.ZERO  ## smoothed look lag (yaw, pitch), radians
var _prev_cam_basis: Basis = Basis.IDENTITY
var _parts: Dictionary = {}  ## part name -> Node3D holder
var _rest: Dictionary = {}  ## part name -> rest Transform3D
var _left_rig: Node3D = null

@onready var _camera: Camera3D = get_parent() as Camera3D
@onready var _model: Node3D = %Model
@onready var _muzzle: Marker3D = %Muzzle
@onready var _eject: Marker3D = %Eject
@onready var _flash: Node3D = %Flash


func _ready() -> void:
	_in_mag = mag_size
	_ensure_inspect_action()
	_build_viewmodel()
	_model.rotation_degrees = rest_angles_deg
	_model_rest = _model.transform
	_flash.visible = false
	if _camera != null:
		_prev_cam_basis = _camera.global_basis
	visibility_changed.connect(_on_visibility_changed)
	play_draw()
	GameEvents.ammo_changed.emit.call_deferred(_in_mag, mag_size)


func _process(delta: float) -> void:
	var pdt: float = delta * Surge.player_time_scale()
	var owner_body: Node = _find_owner_body()
	var alive: bool = owner_body == null or not owner_body.has_method("is_dead") or not owner_body.is_dead()
	var captured: bool = alive and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED
	if captured and Input.is_action_just_pressed("reload"):
		_start_reload()
	if captured and Input.is_action_just_pressed("fire"):
		if _in_mag <= 0:
			Sfx.play("dry_fire", -6.0)
			_start_reload()
		elif _cooldown <= 0.0 and _reload_left <= 0.0:
			_fire()
	if captured and InputMap.has_action(INSPECT_ACTION) and Input.is_action_just_pressed(INSPECT_ACTION):
		inspect()
	tick(pdt)


## Advances timers and the viewmodel by [param pdt] seconds of player time.
## Called from _process; tests and capture tools call it directly.
func tick(pdt: float) -> void:
	_cooldown = maxf(_cooldown - pdt, 0.0)
	_since_shot += pdt
	if _reload_left > 0.0:
		_reload_left -= pdt
		_play_reload_cues(_reload_progress() if _reload_left > 0.0 else 1.0)
		if _reload_empty and _reload_progress() >= 0.85:
			_slide_locked = false
		if _reload_left <= 0.0:
			_reload_left = 0.0
			_slide_locked = false
			_in_mag = mag_size
			GameEvents.ammo_changed.emit(_in_mag, mag_size)
	_inspect_left = maxf(_inspect_left - pdt, 0.0)
	_draw_left = maxf(_draw_left - pdt, 0.0)
	_update_feel(pdt)


func is_reloading() -> bool:
	return _reload_left > 0.0


func is_slide_locked() -> bool:
	return _slide_locked


func is_inspecting() -> bool:
	return _inspect_left > 0.0


func get_ammo() -> int:
	return _in_mag


## Starts the inspect animation (bound to the `inspect` action, T by default).
func inspect() -> void:
	if _reload_left > 0.0 or _draw_left > 0.0:
		return
	_inspect_left = inspect_time


## Plays the draw (raise) animation. Runs on ready and when the pistol is shown.
func play_draw() -> void:
	_draw_left = draw_time
	_inspect_left = 0.0


func _start_reload() -> void:
	if _reload_left > 0.0 or _in_mag == mag_size:
		return
	_reload_left = reload_time
	_reload_empty = _slide_locked
	_inspect_left = 0.0
	_reload_cue = 0


## Plays each reload cue once as progress [param p] passes it.
func _play_reload_cues(p: float) -> void:
	while _reload_cue < RELOAD_CUES.size() and p >= float(RELOAD_CUES[_reload_cue][0]):
		var cue: Array = RELOAD_CUES[_reload_cue]
		_reload_cue += 1
		if bool(cue[2]) and not _reload_empty:
			continue
		Sfx.play(cue[1], -5.0, 0.04)


func _fire() -> void:
	_in_mag -= 1
	_cooldown = fire_interval
	_since_shot = 0.0
	_inspect_left = 0.0
	if _in_mag <= 0:
		_slide_locked = true
	Sfx.play("pistol", -3.0, 0.06)
	GameEvents.ammo_changed.emit(_in_mag, mag_size)

	var from: Vector3 = _camera.global_position
	var dir: Vector3 = -_camera.global_basis.z
	var to: Vector3 = from + dir * max_range
	var query: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(from, to, RAY_MASK)
	query.collide_with_areas = true
	var body: CollisionObject3D = _find_owner_body()
	if body != null:
		query.exclude = [body.get_rid()]
	var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(query)

	var end_point: Vector3 = to
	if not hit.is_empty():
		end_point = hit.position
		var collider: Object = hit.collider
		if collider is Hitbox:
			var hb: Hitbox = collider
			var killed: bool = hb.hit(damage, end_point, dir)
			GameEvents.hit_confirmed.emit(killed, hb.is_head)
			if hb.is_head:
				Sfx.play("headshot", -4.0, 0.03)
			elif not killed:
				Sfx.play("hit", -8.0, 0.0)
		else:
			var sparks: ImpactSparks = SPARKS_SCENE.instantiate()
			_fx_parent().add_child(sparks)
			sparks.setup(end_point, hit.normal, spark_color)

	var tracer: Tracer = TRACER_SCENE.instantiate()
	_fx_parent().add_child(tracer)
	tracer.setup(_muzzle.global_position, end_point, tracer_color)

	_spawn_casing()
	_kick = 1.0
	_camera_recoil += deg_to_rad(recoil_pitch_deg)
	_flash_until_usec = Time.get_ticks_usec() + int(flash_duration_real * 1_000_000.0)
	_flash.rotation.z = randf() * TAU
	_flash.scale = Vector3.ONE * randf_range(0.8, 1.2)


func _spawn_casing() -> void:
	var casing: Casing = CASING_SCENE.instantiate()
	_fx_parent().add_child(casing)
	casing.global_position = _eject.global_position
	var right: Vector3 = _camera.global_basis.x
	var up: Vector3 = _camera.global_basis.y
	var back: Vector3 = _camera.global_basis.z
	casing.linear_velocity = right * randf_range(1.8, 2.6) + up * randf_range(1.5, 2.2) + back * 0.3
	casing.angular_velocity = Vector3(randf_range(-20, 20), randf_range(-20, 20), randf_range(-20, 20))


func _reload_progress() -> float:
	return clampf(1.0 - _reload_left / reload_time, 0.0, 1.0) if _reload_left > 0.0 else 0.0


# ------------------------------------------------------------------ animation

func _update_feel(pdt: float) -> void:
	# Camera recoil: applied as an offset on the camera's own pitch, recovering.
	var recovered: float = _camera_recoil * (1.0 - exp(-recoil_recover_speed * pdt))
	_camera_recoil -= recovered
	if _camera != null:
		_camera.rotation.x = _camera_recoil

	_kick = maxf(_kick - kick_recover_speed * pdt * _kick - pdt * 2.0, 0.0)
	_update_motion(pdt)

	var offset: Vector3 = Vector3(0.0, 0.0, kick_back * _kick)
	var rot: Quaternion = Quaternion(Vector3.RIGHT, deg_to_rad(kick_up_deg) * _kick)

	# Sway (look lag) and walk bob.
	offset += Vector3(-_sway.x * 0.35, _sway.y * 0.35, 0.0)
	rot = rot * Quaternion.from_euler(Vector3(_sway.y, _sway.x, _sway.x * 0.6))
	var bob_x: float = sin(_bob_phase) * bob_amount * _bob_weight
	var bob_y: float = -absf(cos(_bob_phase)) * bob_amount * _bob_weight
	offset += Vector3(bob_x, bob_y, 0.0)
	rot = rot * Quaternion(Vector3.FORWARD, bob_x * 2.0)

	# Sprint: lowered and canted inward.
	var sp: float = _smooth(_sprint) * sprint_lower
	offset += Vector3(-0.025, -0.018, 0.03) * sp
	rot = rot * Quaternion.from_euler(Vector3(deg_to_rad(-10.0), deg_to_rad(30.0), deg_to_rad(-16.0)) * sp)

	# Reload, inspect, draw poses.
	var left_off: Transform3D = Transform3D.IDENTITY
	var mag_drop: float = 0.0
	var mag_visible: bool = true
	if _reload_left > 0.0:
		var r: Dictionary = _reload_pose(_reload_progress())
		offset += r.offset
		rot = rot * (r.rot as Quaternion)
		left_off = r.left
		mag_drop = r.mag
		mag_visible = r.mag_visible
	elif _inspect_left > 0.0:
		var ip: Dictionary = _inspect_pose(1.0 - _inspect_left / inspect_time)
		offset += ip.offset
		rot = rot * (ip.rot as Quaternion)
		left_off = ip.left
	if _draw_left > 0.0:
		var e: float = _smooth(_draw_left / draw_time)
		offset += Vector3(0.03, -0.16, 0.06) * e
		rot = rot * Quaternion.from_euler(Vector3(deg_to_rad(-40.0), deg_to_rad(-10.0), deg_to_rad(25.0)) * e)

	# Rotations pivot about the grip (where the hands are), not the slide's rear.
	var t: Transform3D = _model_rest
	var rb: Basis = Basis(rot)
	t.origin += t.basis * (offset + POSE_PIVOT - rb * POSE_PIVOT)
	t.basis = t.basis * rb
	_model.transform = t
	_pose_parts(left_off, mag_drop, mag_visible)
	_flash.visible = Time.get_ticks_usec() < _flash_until_usec


## Look sway, walk bob and sprint weight from the camera and the owner body.
func _update_motion(pdt: float) -> void:
	if pdt <= 0.0:
		return
	if _camera != null:
		var cur: Basis = _camera.global_basis.orthonormalized()
		var d: Vector3 = (_prev_cam_basis.inverse() * cur).get_euler()
		_prev_cam_basis = cur
		var target: Vector2 = Vector2(-d.y, -d.x) / pdt * sway_amount * 0.02
		target = target.limit_length(0.09)
		_sway = _sway.lerp(target, 1.0 - exp(-10.0 * pdt))
	var speed: float = 0.0
	var walk: float = 5.0
	var body: CharacterBody3D = _find_owner_body() as CharacterBody3D
	if body != null:
		var v: Vector3 = body.velocity / maxf(Surge.player_time_scale(), 0.001)
		speed = Vector2(v.x, v.z).length()
		var ws: Variant = body.get("walk_speed")
		if ws is float:
			walk = ws
		if not body.is_on_floor():
			speed *= 0.3
	var sprinting: bool = speed > walk + 0.5
	_sprint = move_toward(_sprint, 1.0 if sprinting and _reload_left <= 0.0 else 0.0, pdt * 5.0)
	_bob_weight = lerpf(_bob_weight, clampf(speed / walk, 0.0, 1.7), 1.0 - exp(-8.0 * pdt))
	_bob_phase = fmod(_bob_phase + pdt * speed * 1.25, TAU * 2.0)


## Reload choreography at progress p (0..1). Returns gun offset/rotation, the
## left rig transform (model space), magazine drop distance and visibility.
func _reload_pose(p: float) -> Dictionary:
	var tilt: float = _smooth(_ramp(p, 0.0, 0.16)) * (1.0 - _smooth(_ramp(p, 0.82, 1.0)))
	var slap: float = _bump(p, 0.68, 0.8)
	var offset: Vector3 = Vector3(-0.07, 0.07, 0.03) * tilt + Vector3(0.0, 0.01, 0.0) * slap
	var rot: Quaternion = Quaternion.from_euler(
			Vector3(deg_to_rad(6.0 + 6.0 * slap), deg_to_rad(22.0), deg_to_rad(-40.0)) * tilt)
	if _reload_empty:
		rot = rot * Quaternion(Vector3.RIGHT, deg_to_rad(5.0) * _bump(p, 0.83, 0.93))

	var mag_axis: Vector3 = Vector3.UP
	if _rest.has("Magazine"):
		mag_axis = (_rest["Magazine"] as Transform3D).basis.y.normalized()
	# Old mag drops out (accelerating), new one rises with the left hand.
	var mag: float = 0.0
	var mag_visible: bool = true
	if p < 0.12:
		mag = 0.0
	elif p < 0.4:
		var u: float = _ramp(p, 0.12, 0.4)
		mag = 0.012 + 0.3 * u * u
		mag_visible = u < 0.95
	elif p < 0.7:
		var v: float = _ramp(p, 0.4, 0.7)
		mag = 0.2 * (1.0 - _ease_out(v))
	# Left hand: away (0.06..0.36), holding the mag (0.4..0.72), back to the grip.
	var away: Transform3D = Transform3D(Basis.from_euler(Vector3(deg_to_rad(-25.0), 0.0, deg_to_rad(15.0))),
			Vector3(-0.05, -0.17, 0.07))
	var hold: Transform3D = Transform3D(Basis.IDENTITY, -mag_axis * mag + Vector3(-0.004, -0.012, 0.004))
	var left: Transform3D = Transform3D.IDENTITY
	if p < 0.36:
		left = _blend_xf(Transform3D.IDENTITY, away, _smooth(_ramp(p, 0.04, 0.22)))
	elif p < 0.72:
		left = _blend_xf(away, hold, _smooth(_ramp(p, 0.36, 0.46)))
	else:
		var back: Transform3D = Transform3D(Basis.IDENTITY, Vector3(-0.004, -0.012, 0.004))
		left = _blend_xf(back, Transform3D.IDENTITY, _smooth(_ramp(p, 0.74, 0.9)))
	return {"offset": offset, "rot": rot, "left": left, "mag": mag, "mag_visible": mag_visible}


## Inspect at progress q (0..1): left hand drops away, the gun turns to show
## its left side, rolls to show the right side, then returns.
func _inspect_pose(q: float) -> Dictionary:
	var a: Vector3 = Vector3(deg_to_rad(10.0), deg_to_rad(62.0), deg_to_rad(-6.0))
	var b: Vector3 = Vector3(deg_to_rad(18.0), deg_to_rad(30.0), deg_to_rad(75.0))
	var pos_a: Vector3 = Vector3(-0.09, 0.05, 0.02)
	var pos_b: Vector3 = Vector3(-0.08, 0.05, 0.03)
	var w_in: float = _smooth(_ramp(q, 0.0, 0.2))
	var w_ab: float = _smooth(_ramp(q, 0.42, 0.6))
	var w_out: float = _smooth(_ramp(q, 0.8, 1.0))
	var pose_rot: Quaternion = Quaternion.from_euler(a).slerp(Quaternion.from_euler(b), w_ab)
	var pose_pos: Vector3 = pos_a.lerp(pos_b, w_ab)
	var w: float = w_in * (1.0 - w_out)
	var rot: Quaternion = Quaternion.IDENTITY.slerp(pose_rot, w)
	var lw: float = _smooth(_ramp(q, 0.0, 0.15)) * (1.0 - _smooth(_ramp(q, 0.84, 1.0)))
	var away: Transform3D = Transform3D(Basis.from_euler(Vector3(deg_to_rad(-30.0), 0.0, deg_to_rad(20.0))),
			Vector3(-0.06, -0.2, 0.06))
	return {"offset": pose_pos * w, "rot": rot, "left": _blend_xf(Transform3D.IDENTITY, away, lw)}


## Applies slide, trigger, index finger, magazine and left-rig transforms.
func _pose_parts(left_off: Transform3D, mag_drop: float, mag_visible: bool) -> void:
	var s: float = 1.0 if _slide_locked else _slide_curve(_since_shot)
	_pose("Slide", Transform3D(Basis.IDENTITY, Vector3(0.0, 0.0, slide_travel * s)))
	var pull: float = 1.0 - _smooth(_ramp(_since_shot, 0.02, trigger_time))
	_pose("Trigger", Transform3D(Basis(Vector3.RIGHT, -deg_to_rad(trigger_pull_deg) * pull), Vector3.ZERO))
	_pose("IndexR", Transform3D(Basis(Vector3.UP, deg_to_rad(4.0) * pull), Vector3(0.0, 0.0, 0.0035 * pull)))
	if _parts.has("Magazine"):
		var mag: Node3D = _parts["Magazine"]
		var rest: Transform3D = _rest["Magazine"]
		mag.transform = Transform3D(rest.basis, rest.origin - rest.basis.y.normalized() * mag_drop)
		mag.visible = mag_visible
	if _left_rig != null:
		var lr: Transform3D = _rest["LeftRig"]
		_left_rig.transform = Transform3D(left_off.basis * lr.basis, lr.origin + left_off.origin)


func _pose(part: String, local: Transform3D) -> void:
	if _parts.has(part):
		(_parts[part] as Node3D).transform = (_rest[part] as Transform3D) * local


## Slide position 0..1 at [param t] seconds after a shot: snap back, ease home.
func _slide_curve(t: float) -> float:
	if t < slide_back_time:
		return t / slide_back_time
	var r: float = (t - slide_back_time) / slide_return_time
	return 0.0 if r >= 1.0 else 1.0 - _smooth(r)


static func _ramp(x: float, a: float, b: float) -> float:
	return clampf((x - a) / (b - a), 0.0, 1.0)


static func _smooth(x: float) -> float:
	return x * x * (3.0 - 2.0 * x)


static func _ease_out(x: float) -> float:
	return 1.0 - (1.0 - x) * (1.0 - x)


## 0 -> 1 -> 0 over [a, b].
static func _bump(x: float, a: float, b: float) -> float:
	return sin(_ramp(x, a, b) * PI)


static func _blend_xf(a: Transform3D, b: Transform3D, w: float) -> Transform3D:
	var q: Quaternion = a.basis.get_rotation_quaternion().slerp(b.basis.get_rotation_quaternion(), w)
	return Transform3D(Basis(q), a.origin.lerp(b.origin, w))


func _on_visibility_changed() -> void:
	if is_visible_in_tree():
		play_draw()


func _ensure_inspect_action() -> void:
	if InputMap.has_action(INSPECT_ACTION):
		return
	InputMap.add_action(INSPECT_ACTION)
	var key: InputEventKey = InputEventKey.new()
	key.physical_keycode = KEY_T
	InputMap.action_add_event(INSPECT_ACTION, key)


## Where spawned effects live: the current scene, or the root as a fallback.
func _fx_parent() -> Node:
	var scene: Node = get_tree().current_scene
	return scene if scene != null else get_tree().root


func _find_owner_body() -> CollisionObject3D:
	var n: Node = get_parent()
	while n != null:
		if n is CharacterBody3D:
			return n
		n = n.get_parent()
	return null


# ------------------------------------------------------------------ building

## Rebuilds the viewmodel in another style (style test / debug).
func rebuild_viewmodel(style: ViewStyle) -> void:
	view_style = style
	for c: Node in _model.get_children():
		if c != _muzzle and c != _eject:
			c.queue_free()
	_build_viewmodel()


func _build_viewmodel() -> void:
	_parts.clear()
	_rest.clear()
	_left_rig = null
	if view_style != ViewStyle.BOXES and ResourceLoader.exists(MODEL_SCENE):
		_build_from_model()
		return
	_build_box_viewmodel()


func _part_color(part: String) -> Color:
	if part.begins_with("Sleeve"):
		return sleeve_color
	if part.begins_with("Hand") or part.begins_with("Index") or part.begins_with("Arm"):
		return hand_color
	if part.begins_with("Glow"):
		return hand_color * glow_boost
	return model_color


func _build_from_model() -> void:
	var src: Node = (load(MODEL_SCENE) as PackedScene).instantiate()
	var pivot: Node3D = src.find_child("PivotL", true, false) as Node3D
	if pivot != null:
		_left_rig = Node3D.new()
		_left_rig.name = "LeftRig"
		_left_rig.transform = pivot.transform
		_model.add_child(_left_rig)
		_rest["LeftRig"] = _left_rig.transform
	for n: Node in src.find_children("*", "MeshInstance3D", true, false):
		var mi: MeshInstance3D = n
		var part: String = String(mi.name)
		var col: Color = _part_color(part)
		var holder: Node3D = Node3D.new()
		holder.name = part
		if _left_rig != null and LEFT_RIG.has(part):
			holder.transform = _left_rig.transform.affine_inverse() * mi.transform
			_left_rig.add_child(holder)
		else:
			holder.transform = mi.transform
			_model.add_child(holder)
		_parts[part] = holder
		_rest[part] = holder.transform
		var mesh: Mesh = mi.mesh
		if part.begins_with("Glow"):
			var glow: MeshInstance3D = MeshInstance3D.new()
			glow.mesh = mesh
			glow.material_override = VM_LINE
			glow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			glow.set_instance_shader_parameter("line_color", col)
			holder.add_child(glow)
			continue
		match view_style:
			ViewStyle.BLUEPRINT:
				holder.add_child(NeonParts.create(mesh, col, 0.0011, VM_FACE, VM_LINE, 30.0))
			ViewStyle.WIREFRAME:
				holder.add_child(NeonParts.create(mesh, col, 0.0008, VM_FACE, VM_LINE, 0.0))
			ViewStyle.HYBRID:
				holder.add_child(NeonParts.create(mesh, col, 0.0011, VM_FACE, VM_LINE, 30.0))
				var faint: Node3D = NeonParts.create(mesh, col * 0.3, 0.0006, VM_FACE, VM_LINE, 0.0)
				faint.get_node("Faces").queue_free()
				holder.add_child(faint)
	for marker: String in ["Muzzle", "Eject"]:
		var e: Node3D = src.find_child(marker, true, false) as Node3D
		if e != null:
			(_muzzle if marker == "Muzzle" else _eject).position = e.position
	src.free()
	_add_flash()


func _build_box_viewmodel() -> void:
	# name, size, position, rotation (deg)
	var parts: Array = [
		["Slide", Vector3(0.034, 0.038, 0.2), Vector3(0, 0.02, -0.1), Vector3.ZERO],
		["Frame", Vector3(0.03, 0.024, 0.17), Vector3(0, -0.011, -0.09), Vector3.ZERO],
		["Grip", Vector3(0.03, 0.11, 0.046), Vector3(0, -0.068, -0.012), Vector3(14, 0, 0)],
		["Guard", Vector3(0.012, 0.03, 0.05), Vector3(0, -0.035, -0.065), Vector3.ZERO],
		["FrontSight", Vector3(0.007, 0.01, 0.01), Vector3(0, 0.044, -0.19), Vector3.ZERO],
		["RearSight", Vector3(0.026, 0.01, 0.012), Vector3(0, 0.044, -0.016), Vector3.ZERO],
		["Hand", Vector3(0.055, 0.075, 0.07), Vector3(0.004, -0.075, 0.0), Vector3(14, 0, 0)],
		["Forearm", Vector3(0.06, 0.06, 0.26), Vector3(0.025, -0.15, 0.12), Vector3(28, 8, 0)],
	]
	for p: Array in parts:
		var box: BoxMesh = BoxMesh.new()
		box.size = p[1]
		var part: Node3D = NeonParts.create(box, model_color, 0.0032, VM_FACE, VM_LINE)
		part.name = p[0]
		part.position = p[2]
		part.rotation_degrees = p[3]
		_model.add_child(part)
		if p[0] == "Slide":
			_parts["Slide"] = part
			_rest["Slide"] = part.transform
	_add_flash()


func _add_flash() -> void:
	for c: Node in _flash.get_children():
		c.queue_free()
	# Muzzle flash: crossed thin bars, billboarded by being a child of the camera-facing model.
	for i: int in 4:
		var bar: BoxMesh = BoxMesh.new()
		bar.size = Vector3(0.006, 0.08 if i % 2 == 0 else 0.045, 0.002)
		var mi: MeshInstance3D = MeshInstance3D.new()
		mi.mesh = bar
		mi.material_override = VM_LINE
		mi.rotation.z = i * PI / 4.0
		mi.set_instance_shader_parameter("line_color", Color(1.0, 0.95, 1.0) * 1.4)
		_flash.add_child(mi)
