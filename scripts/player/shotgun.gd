class_name Shotgun
extends Weapon
## Pump shotgun: 9 pellets in a cone, devastating up close, weak at range
## (falloff), big shove. Racks the pump after every shot (the shell ejects at the
## back of the stroke). Reloads shell by shell through the loading port; firing
## interrupts the reload if there is a round in the tube. See docs/specs/19-arsenal.md.

@export_group("Pump")
@export var pump_delay: float = 0.12
@export var pump_time: float = 0.42
@export var pump_travel: float = 0.075
@export_group("Shell reload")
@export var load_start_time: float = 0.25
@export var shell_time: float = 0.45
@export var load_end_time: float = 0.25

enum Load { NONE, START, SHELLS, END }

var _pump_t: float = -1.0  ## time since the pump started; < 0 = not pumping
var _pump_queued: float = -1.0  ## countdown to the next pump stroke
var _pump_ejected: bool = true
var _load: Load = Load.NONE
var _load_t: float = 0.0
var _shell_cue: bool = false
var _shell_hold: Vector3 = Vector3(0.0, 0.06, 0.2)
var _tilt: float = 0.0  ## 0..1 smoothed reload tilt
var _interrupted: bool = false  ## reload cut short by a shot: the hand returns from below


func _init() -> void:
	weapon_name = "SHOTGUN"
	model_scene = "res://assets/models/weapons/shotgun.glb"
	fire_sound = "shotgun"
	fire_volume_db = -1.0
	damage = 16.0
	pellets = 9
	spread_deg = 4.8
	fire_interval = 0.78
	mag_size = 8
	reload_time = 1.0  # unused: shells load one by one
	max_range = 60.0
	falloff_start = 6.0
	falloff_end = 22.0
	falloff_min = 0.22
	knockback = 7.0
	tracer_color = Color(1.0, 0.7, 0.45)
	spark_color = Color(1.0, 0.75, 0.5)
	casing_color = Color(1.0, 0.35, 0.3)
	recoil_pitch_deg = 4.5
	recoil_yaw_deg = 0.6
	recoil_recover_speed = 7.0
	kick_back = 0.085
	kick_up_deg = 13.0
	kick_recover_speed = 9.0
	flash_scale = 1.9
	flash_duration_real = 0.06
	rest_angles_deg = Vector3(3.0, 12.0, 4.0)
	slide_part = ""
	lock_on_empty = false
	eject_on_fire = false
	draw_time = 0.5
	pose_pivot = Vector3(0.0, -0.05, 0.0)
	left_rig_parts = ["HandL", "ArmL", "SleeveL", "GlowL", "Shell"]


func _on_model_built() -> void:
	if _markers.has("ShellHold") and _markers.has("PivotL"):
		_shell_hold = (_markers["ShellHold"] as Vector3) - (_markers["PivotL"] as Vector3)


func is_pumping() -> bool:
	return _pump_t >= 0.0 or _pump_queued >= 0.0


func is_reloading() -> bool:
	return _load != Load.NONE


func _can_fire() -> bool:
	if is_pumping() or _cooldown > 0.0:
		return false
	if _load != Load.NONE:
		if _in_mag <= 0:
			return false
		_load = Load.NONE  # fire interrupts the reload
		_interrupted = true
		_reload_left = 0.0
	return true


func _on_fired() -> void:
	_pump_queued = pump_delay


func cancel_reload() -> void:
	_load = Load.NONE
	_reload_left = 0.0


func _start_reload() -> void:
	if _load != Load.NONE or _in_mag >= mag_size or is_pumping():
		return
	_load = Load.START
	_load_t = 0.0
	_interrupted = false
	_reload_left = 1.0  # marks "busy" for the base class
	_reload_empty = _in_mag <= 0
	_inspect_left = 0.0


func _tick_reload(pdt: float) -> void:
	# Pump stroke.
	if _pump_queued >= 0.0:
		_pump_queued -= pdt
		if _pump_queued < 0.0:
			_pump_queued = -1.0
			_pump_t = 0.0
			_pump_ejected = false
			Sfx.play("shotgun_pump", -4.0, 0.04)
	elif _pump_t >= 0.0:
		_pump_t += pdt
		if not _pump_ejected and _pump_t >= pump_time * 0.45:
			_pump_ejected = true
			_spawn_casing()
		if _pump_t >= pump_time:
			_pump_t = -1.0
	# Shell-by-shell loading.
	if _load == Load.NONE:
		_tilt = maxf(_tilt - pdt / 0.2, 0.0)
		return
	_tilt = minf(_tilt + pdt / 0.2, 1.0)
	_load_t += pdt
	match _load:
		Load.START:
			if _load_t >= load_start_time:
				_load = Load.SHELLS
				_load_t = 0.0
				_shell_cue = false
		Load.SHELLS:
			if not _shell_cue and _load_t >= shell_time * 0.6:
				_shell_cue = true
				_in_mag += 1
				Sfx.play("shotgun_shell", -5.0, 0.05)
				GameEvents.ammo_changed.emit(_in_mag, mag_size)
			if _load_t >= shell_time:
				_load_t = 0.0
				_shell_cue = false
				if _in_mag >= mag_size:
					_load = Load.END
		Load.END:
			if _load_t >= load_end_time:
				_load = Load.NONE
				_reload_left = 0.0
				if _reload_empty:
					_reload_empty = false
					_pump_queued = 0.0


func _reload_active() -> bool:
	return _tilt > 0.0


## Shell-loading pose: the gun rolls to show its loading port, the left hand leaves
## the pump and pushes shells in one at a time.
func _reload_pose(_p: float) -> Dictionary:
	var tilt: float = _smooth(_tilt)
	var offset: Vector3 = Vector3(-0.03, 0.06, 0.0) * tilt
	var rot: Quaternion = Quaternion.from_euler(Vector3(deg_to_rad(14.0), deg_to_rad(8.0), deg_to_rad(-38.0)) * tilt)
	var below: Transform3D = Transform3D(Basis.from_euler(Vector3(deg_to_rad(-10.0), 0.0, 0.0)),
			_shell_hold + Vector3(0.0, -0.07, 0.06))
	var at_port: Transform3D = Transform3D(Basis.IDENTITY, _shell_hold)
	var left: Transform3D = Transform3D.IDENTITY
	var shell_visible: bool = false
	match _load:
		Load.START:
			left = _blend_xf(Transform3D.IDENTITY, below, _smooth(_ramp(_load_t, 0.0, load_start_time)))
			shell_visible = _load_t > load_start_time * 0.5
		Load.SHELLS:
			var u: float = _load_t / shell_time
			var push: float = _smooth(_ramp(u, 0.25, 0.6)) * (1.0 - _smooth(_ramp(u, 0.68, 1.0)))
			left = _blend_xf(below, at_port, push)
			shell_visible = u < 0.6 or u > 0.85
			offset += Vector3(0.0, 0.006, 0.0) * _bump(u, 0.5, 0.7)
		Load.END:
			left = _blend_xf(below, Transform3D.IDENTITY, _smooth(_ramp(_load_t, 0.0, load_end_time)))
		Load.NONE:
			if _interrupted:
				left = _blend_xf(Transform3D.IDENTITY, below, tilt)
	return {"offset": offset, "rot": rot, "left": left, "mag": 0.0, "mag_visible": true, "shell": shell_visible}


func _pump_stroke() -> float:
	if _pump_t < 0.0:
		return 0.0
	var u: float = _pump_t / pump_time
	return _smooth(_ramp(u, 0.0, 0.42)) * (1.0 - _smooth(_ramp(u, 0.55, 1.0)))


func _extra_pose() -> Dictionary:
	var s: float = _pump_stroke()
	if s <= 0.0:
		return {}
	return {
		"offset": Vector3(0.0, -0.004, 0.012) * s,
		"rot": Quaternion.from_euler(Vector3(deg_to_rad(-3.0), 0.0, deg_to_rad(-5.0)) * s),
		"left": Transform3D(Basis.IDENTITY, Vector3(0.0, 0.0, pump_travel * s)),
	}


func _pose_parts(pose: Dictionary) -> void:
	super._pose_parts(pose)
	_pose("Pump", Transform3D(Basis.IDENTITY, Vector3(0.0, 0.0, pump_travel * _pump_stroke())))
	if _parts.has("Shell"):
		(_parts["Shell"] as Node3D).visible = bool(pose.get("shell", false))
