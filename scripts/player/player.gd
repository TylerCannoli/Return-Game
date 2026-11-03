class_name Player
extends CharacterBody3D
## First-person controller: mouse look, walk, sprint, crouch, jump.
## Origin is at the feet. See docs/specs/02-fps-controller.md.

@export_group("Look")
@export var mouse_sensitivity: float = 0.0022  ## Radians per pixel.
@export var pitch_limit_deg: float = 89.0

@export_group("Move")
@export var walk_speed: float = 5.0
@export var sprint_speed: float = 8.5
@export var crouch_speed: float = 2.5
@export var ground_accel: float = 60.0
@export var ground_decel: float = 50.0
@export var air_accel: float = 12.0

@export_group("Jump")
@export var jump_velocity: float = 5.0
## Extra jumps in the air (1 = double jump). Progression can set this to 0.
@export var air_jumps: int = 1
@export var air_jump_velocity: float = 4.6
@export var coyote_time: float = 0.12
@export var jump_buffer_time: float = 0.12
## Upward velocity is multiplied by this when jump is released early.
@export_range(0.0, 1.0) var jump_cut_factor: float = 0.5

@export_group("Dash")
@export var dash_distance: float = 4.5
@export var dash_time: float = 0.16
@export var dash_cooldown: float = 0.8
@export var dash_fov_bonus: float = 12.0

@export_group("Crouch")
@export var stand_height: float = 1.8
@export var crouch_height: float = 1.0
@export var eye_below_top: float = 0.15
@export var crouch_transition_speed: float = 10.0

@export_group("Health")
@export var max_health: float = 100.0
@export var regen_delay: float = 4.0  ## Seconds without damage before regen starts.
@export var regen_rate: float = 12.0  ## Health per second.

@export_group("Arsenal")
## Weapons this player carries, in slot order (1, 2, 3): "pistol", "rifle", "shotgun".
## See docs/specs/19-arsenal.md.
@export var loadout: Array[String] = ["pistol"]
## Grenades carried (G throws one).
@export var grenades: int = 0

@export_group("Story")
## False = unarmed (weapons hidden and disabled): story scenes.
@export var armed: bool = true:
	set(value):
		armed = value
		_apply_armed()
## 0..1: slow, swaying, drifting movement (concussed).
@export_range(0.0, 1.0) var stagger: float = 0.0
## True = no movement (mouse look still works): cutscene beats.
@export var move_locked: bool = false
## Mouse look ignored (claw executions turn the camera themselves, spec 21).
var look_locked: bool = false
## Damage ignored (during an execution).
var invulnerable: bool = false
## 0..1: lying on the ground (eye at 0.35 m, head tilted on its side).
@export_range(0.0, 1.0) var lie: float = 0.0

@export_group("Camera")
@export var base_fov: float = 80.0
@export var sprint_fov_bonus: float = 8.0
@export var fov_lerp_speed: float = 8.0

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _coyote_timer: float = 0.0
var _air_jumps_left: int = 0
var _jump_buffer_timer: float = 0.0
var _is_crouching: bool = false
var _is_sprinting: bool = false
var _height: float = 1.8
## Velocity in player time (m per player-second). Engine `velocity` is derived from it.
var _velocity_p: Vector3 = Vector3.ZERO
var health: float = 100.0
var _since_damage: float = 999.0
var _dead: bool = false
var _stagger_t: float = 0.0
var _dash_left: float = 0.0
var _dash_cd: float = 0.0
var _dash_dir: Vector3 = Vector3.ZERO
var _air_dash_used: bool = false
var _stride: Footsteps.Stride = Footsteps.Stride.new()
var _was_on_floor: bool = true

@onready var _head: Node3D = %Head
@onready var _camera: Camera3D = %Camera
@onready var _collision: CollisionShape3D = %CollisionShape
@onready var _capsule: CapsuleShape3D = _collision.shape as CapsuleShape3D


func _ready() -> void:
	add_to_group("player")
	_apply_armed()
	health = max_health
	GameEvents.player_health_changed.emit.call_deferred(health, max_health)
	_height = stand_height
	_apply_height()
	_camera.fov = base_fov
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _unhandled_input(event: InputEvent) -> void:
	if _dead:
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and not look_locked:
		var motion: InputEventMouseMotion = event
		rotate_y(-motion.relative.x * mouse_sensitivity)
		_head.rotation.x = clampf(
			_head.rotation.x - motion.relative.y * mouse_sensitivity,
			-deg_to_rad(pitch_limit_deg),
			deg_to_rad(pitch_limit_deg)
		)
	elif event.is_action_pressed("ui_cancel"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event is InputEventMouseButton and event.pressed \
			and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _physics_process(delta: float) -> void:
	# Run on the player's own clock so Surge slows the world but not us.
	# See docs/specs/03-surge.md, "How the player escapes the slow-down".
	if _dead:
		_tick_dead(delta)
		return
	var time_factor: float = Surge.player_time_scale()
	var pdt: float = delta * time_factor
	var on_floor: bool = is_on_floor()
	var input: Vector2 = Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	if move_locked:
		input = Vector2.ZERO
	if stagger > 0.0 and input != Vector2.ZERO:
		_stagger_t += pdt
		input = input.rotated(sin(_stagger_t * 1.3) * 0.5 * stagger) * (1.0 - 0.55 * stagger)

	_update_crouch(pdt)
	_is_sprinting = Input.is_action_pressed("sprint") and not _is_crouching and input.y < -0.1

	# Dash: short burst on the player's clock (works the same in Surge).
	_dash_cd = maxf(_dash_cd - pdt, 0.0)
	if on_floor:
		_air_dash_used = false
		_air_jumps_left = air_jumps
	if Input.is_action_just_pressed("dash") and _can_dash(on_floor):
		var dir: Vector3 = transform.basis * Vector3(input.x, 0.0, input.y)
		if dir.length() < 0.1:
			dir = -transform.basis.z
		_dash_dir = Vector3(dir.x, 0.0, dir.z).normalized()
		_dash_left = dash_time
		_dash_cd = dash_cooldown
		if not on_floor:
			_air_dash_used = true
		Sfx.play("dash", -6.0, 0.08)
	if _dash_left > 0.0:
		# The dash runs on its own clock: full speed even in Surge (spec 03).
		var dash_factor: float = Surge.dash_time_scale()
		_dash_left -= delta * dash_factor
		var v: Vector3 = _dash_dir * (dash_distance / dash_time)
		_velocity_p = Vector3(v.x, 0.0, v.z)
		if _dash_left <= 0.0:
			_velocity_p = _dash_dir * sprint_speed  # carry momentum out of the dash
		velocity = _velocity_p * dash_factor
		move_and_slide()
		_velocity_p = velocity / dash_factor
		_was_on_floor = is_on_floor()
		_update_fov(delta / maxf(Engine.time_scale, 0.001))
		return

	# Gravity.
	if not on_floor:
		_velocity_p.y -= _gravity * pdt

	# Horizontal movement.
	var wish_dir: Vector3 = transform.basis * Vector3(input.x, 0.0, input.y)
	var target: Vector3 = wish_dir * _current_speed()
	var horizontal: Vector3 = Vector3(_velocity_p.x, 0.0, _velocity_p.z)
	if on_floor:
		var rate: float = ground_accel if input != Vector2.ZERO else ground_decel
		horizontal = horizontal.move_toward(target, rate * pdt)
	elif input != Vector2.ZERO:
		horizontal = horizontal.move_toward(target, air_accel * pdt)
	_velocity_p.x = horizontal.x
	_velocity_p.z = horizontal.z

	# Jump: coyote time + input buffer + variable height.
	_coyote_timer = coyote_time if on_floor else maxf(_coyote_timer - pdt, 0.0)
	if Input.is_action_just_pressed("jump") and not move_locked and stagger < 0.5:
		_jump_buffer_timer = jump_buffer_time
	else:
		_jump_buffer_timer = maxf(_jump_buffer_timer - pdt, 0.0)
	if _jump_buffer_timer > 0.0 and _coyote_timer > 0.0 and not _is_crouching:
		_velocity_p.y = jump_velocity
		Sfx.play("jump", -10.0, 0.06)
		_jump_buffer_timer = 0.0
		_coyote_timer = 0.0
	elif Input.is_action_just_pressed("jump") and not on_floor and _coyote_timer <= 0.0 \
			and _air_jumps_left > 0 and not move_locked and stagger < 0.5 and not _is_crouching:
		# Double jump: a fresh upward kick that replaces any fall speed.
		_air_jumps_left -= 1
		_velocity_p.y = air_jump_velocity
		_jump_buffer_timer = 0.0
		Sfx.play("dash", -12.0, 0.1)
		Sfx.play("jump", -8.0, 0.06)
	if Input.is_action_just_released("jump") and _velocity_p.y > 0.0:
		_velocity_p.y *= jump_cut_factor

	# Convert player-time velocity to engine velocity for the scaled step, then back.
	var fall_speed: float = -_velocity_p.y  # player-time m/s, before the floor stops it
	velocity = _velocity_p * time_factor
	move_and_slide()
	_velocity_p = velocity / time_factor
	_update_footsteps(delta, fall_speed)

	var real_delta: float = delta / maxf(Engine.time_scale, 0.001)
	_update_fov(real_delta)
	if lie > 0.0:
		_apply_height()
	if stagger > 0.0 or lie > 0.0:
		var sway: float = sin(_stagger_t * 0.9 + Time.get_ticks_msec() * 0.0011) * deg_to_rad(5.0) * stagger
		_camera.rotation.z = sway + lie * deg_to_rad(70.0)
	_update_health(real_delta)


## Called by enemy bullets. Health regenerates after [member regen_delay].
func take_damage(amount: float, from_position: Vector3) -> void:
	if _dead or (invulnerable and amount < 500.0):
		return
	health = maxf(health - amount, 0.0)
	Sfx.play("hurt", -2.0)
	_since_damage = 0.0
	GameEvents.player_damaged.emit(amount, from_position)
	GameEvents.player_health_changed.emit(health, max_health)
	if health <= 0.0:
		_dead = true
		GameEvents.player_died.emit()


## Restores [param amount] health (executions, spec 21).
func heal(amount: float) -> void:
	if _dead:
		return
	health = minf(health + amount, max_health)
	GameEvents.player_health_changed.emit(health, max_health)


func is_dead() -> bool:
	return _dead


## Death: no input; slide to a stop and drop/tilt the camera.
func _tick_dead(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= _gravity * delta
	velocity.x = move_toward(velocity.x, 0.0, 20.0 * delta)
	velocity.z = move_toward(velocity.z, 0.0, 20.0 * delta)
	move_and_slide()
	_head.position.y = move_toward(_head.position.y, 0.35, 2.5 * delta)
	_head.rotation.z = move_toward(_head.rotation.z, deg_to_rad(25.0), 1.5 * delta)


func _update_health(real_delta: float) -> void:
	if _dead:
		return
	_since_damage += real_delta
	if _since_damage >= regen_delay and health < max_health:
		health = minf(health + regen_rate * real_delta, max_health)
		GameEvents.player_health_changed.emit(health, max_health)


func _can_dash(on_floor: bool) -> bool:
	return _dash_cd <= 0.0 and not move_locked and not _is_crouching and stagger < 0.5 \
			and (on_floor or not _air_dash_used)


func is_dashing() -> bool:
	return _dash_left > 0.0


func _current_speed() -> float:
	if _is_crouching:
		return crouch_speed
	if _is_sprinting:
		return sprint_speed
	return walk_speed


func _update_crouch(delta: float) -> void:
	var wants_crouch: bool = Input.is_action_pressed("crouch")
	var was_crouching: bool = _is_crouching
	if wants_crouch:
		_is_crouching = true
	elif _is_crouching and _can_stand():
		_is_crouching = false
	if _is_crouching != was_crouching:
		Sfx.play("cloth", -14.0 if _is_crouching else -16.0, 0.08)
	var target_height: float = crouch_height if _is_crouching else stand_height
	if not is_equal_approx(_height, target_height):
		_height = move_toward(_height, target_height, crouch_transition_speed * delta)
		_apply_height()


## Landing thud and distance-based footsteps (docs/specs/18-sound-design.md).
## [param delta] is the engine step; velocity × delta is the real distance moved.
func _update_footsteps(delta: float, fall_speed: float) -> void:
	var on_floor_now: bool = is_on_floor()
	if on_floor_now and not _was_on_floor:
		var db: float = Footsteps.land_volume_db(fall_speed)
		if db > -INF:
			Sfx.play("land", db, 0.06)
		_stride.reset(Footsteps.stride_length(_is_sprinting, _is_crouching) * 0.5)
	elif on_floor_now:
		var travelled: float = Vector2(velocity.x, velocity.z).length() * delta
		if _stride.advance(travelled, Footsteps.stride_length(_is_sprinting, _is_crouching)):
			Sfx.play(Footsteps.step_sound(floor_surface()),
					Footsteps.step_volume_db(_is_sprinting, _is_crouching), 0.06)
	_was_on_floor = on_floor_now


## Surface under the feet right now (concrete by default).
func floor_surface() -> String:
	return Footsteps.resolve(Footsteps.floor_collider(self), global_position, Footsteps.rects_for(get_tree()))


func _can_stand() -> bool:
	var rise: float = stand_height - _height
	if rise <= 0.0:
		return true
	# Temporarily test with the standing capsule to see if the space above is free.
	return not test_move(global_transform, Vector3.UP * rise)


func _apply_height() -> void:
	_capsule.height = _height
	_collision.position.y = _height * 0.5
	_head.position.y = lerpf(_height - eye_below_top, 0.35, lie)


func _update_fov(real_delta: float) -> void:
	var moving_fast: bool = _is_sprinting and Vector2(_velocity_p.x, _velocity_p.z).length() > walk_speed
	var target_fov: float = base_fov + (sprint_fov_bonus if moving_fast else 0.0) + (dash_fov_bonus if _dash_left > 0.0 else 0.0)
	_camera.fov = lerpf(_camera.fov, target_fov, 1.0 - exp(-fov_lerp_speed * real_delta))


func _apply_armed() -> void:
	if not is_node_ready():
		return
	var arsenal: Node3D = find_child("Arsenal", true, false) as Node3D
	if arsenal == null:
		arsenal = find_child("Pistol", true, false) as Node3D
	if arsenal != null:
		arsenal.visible = armed
		arsenal.process_mode = Node.PROCESS_MODE_INHERIT if armed else Node.PROCESS_MODE_DISABLED
	GameEvents.combat_hud_visible.emit.call_deferred(armed)  # HUD may not be ready yet
