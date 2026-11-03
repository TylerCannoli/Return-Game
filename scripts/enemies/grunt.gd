class_name Grunt
extends CharacterBody3D
## Grunt enemy: faceted glass mannequin with a pistol. Repositions, aims with a
## visible telegraph, fires dodgeable tracer bullets. Everything runs in world
## time, so Surge slows it. See docs/specs/05-enemies.md.
## Tiers ([member variant]) add hats or shoot-off armour: docs/specs/13-gear-armour.md.
## Melee thugs ([member weapon_kind]), unaware idlers, drops and executions: docs/specs/21-alley.md.

signal died(grunt: Grunt)
## Broke and ran (see [method flee]); it no longer counts as a fighter.
signal fled(grunt: Grunt)
## Noticed the player (or was told to by its Squad).
signal alerted(grunt: Grunt)

const BULLET_SCENE: PackedScene = preload("res://scenes/combat/enemy_bullet.tscn")
const SPARKS_SCENE: PackedScene = preload("res://scenes/combat/impact_sparks.tscn")
const LOS_MASK: int = 1  # world
const EYE_HEIGHT: float = 1.65

## Melee thugs reuse the states: REPOSITION = chase, AIM = wind-up, COOLDOWN = recover.
enum State { REPOSITION, AIM, COOLDOWN, FLEE, IDLE, IMPALED }

## Shouted (subtitled) when a grunt breaks and runs.
const FLEE_LINES: Array[String] = [
	"Forget this! I'm out!", "Not for this pay!", "He's not human-", "I didn't sign up for HIM!",
	"I've got kids, man!", "Fall back! Fall BACK!",
]

## Tier rules: health and speed multipliers, armour set, armour HP scale.
const TIERS: Dictionary = {
	"grunt": {"health": 1.0, "speed": 1.0, "armor": [], "armor_hp": 1.0},
	"armored": {"health": 1.0, "speed": 1.0, "armor": Outfit.SET_ARMORED, "armor_hp": 1.0},
	"heavy": {"health": 2.0, "speed": 0.75, "armor": Outfit.SET_HEAVY, "armor_hp": 1.6},
}

@export var faction_color: Color = Color(1.0, 0.35, 0.1)
@export var max_health: float = 60.0
## Tier: "grunt" (light, maybe a hat), "armored" (helmet + chest plate),
## "heavy" (full shoot-off armour, x2 health, slower).
@export_enum("grunt", "armored", "heavy") var variant: String = "grunt"
## Explicit hats/accessories; empty = a random light look (grunt tier only).
@export var accessories: Array[String] = []

@export_group("Movement")
@export var move_speed: float = 3.2
@export var turn_speed: float = 8.0
@export var preferred_range: Vector2 = Vector2(7.0, 14.0)
@export var reposition_timeout: float = 4.0

@export_group("Combat")
@export var telegraph_time: float = 0.55
@export var cooldown_range: Vector2 = Vector2(0.9, 1.6)
@export var shots_before_move: Vector2i = Vector2i(2, 3)
@export var aim_error_deg: float = 3.5
@export var bullet_damage: float = 10.0
@export var bullet_speed: float = 20.0

@export_group("Melee")
## "gun" shoots; "pipe" and "knife" thugs chase and swing (spec 21).
@export_enum("gun", "pipe", "knife") var weapon_kind: String = "gun"
@export var melee_speed: float = 4.2
@export var melee_range: float = 1.7  ## Starts the wind-up inside this distance.
@export var melee_hit_range: float = 2.1  ## The swing lands if the player is still this close.

@export_group("Awareness")
## Starts idle (phone/smoking pose) until it notices the player (spec 21).
@export var unaware: bool = false
@export var sight_range: float = 14.0
@export var sight_cone_deg: float = 110.0
@export var touch_range: float = 1.6
## Idle pose while unaware: on the phone, warming hands (at a fire), or on guard.
@export_enum("phone", "warm", "guard") var idle_pose: String = "phone"

@export_group("Drops")
## Weapon left behind as a WeaponPickup when it dies ("" = none), e.g. "pistol".
@export var drops: String = ""

@export_group("Fear")
## May break and run when its squad is nearly dead (set by WaveSpawner.flee_chance).
@export var can_flee: bool = false
@export var flee_speed_multiplier: float = 1.35
## Seconds (world time) before a fleeing grunt gives up and despawns anyway.
@export var flee_timeout: float = 20.0

static var _last_shout_usec: int = 0

var health: float = 60.0
var state: State = State.REPOSITION

var _state_time: float = 0.0
var _shots_left: int = 0
var _cooldown: float = 0.0
var _target: Node3D = null
var _flash: float = 0.0
var _flinch: Vector3 = Vector3.ZERO
var _walk_phase: float = 0.0
var _telegraph: float = 0.0
var _dead: bool = false
var _hidden_time: float = 0.0
var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")

var _visual: Node3D
var _pivots: Dictionary = {}  # name -> Node3D
var _gun: Node3D
var _muzzle: Marker3D
var _armor: Array[ArmorPiece] = []
var _door_exit: Vector3 = Vector3.INF  ## Walking out of a SpawnDoor to here first.
var _door_time: float = 0.0

@onready var _agent: NavigationAgent3D = %Agent


func _ready() -> void:
	add_to_group("enemies")
	_apply_tier()
	health = max_health
	collision_layer = 1 << 2  # enemies
	collision_mask = (1 << 0) | (1 << 1) | (1 << 2)  # world, player, enemies
	_build_visual()
	_shots_left = randi_range(shots_before_move.x, shots_before_move.y)
	if is_melee():
		move_speed = melee_speed * float(TIERS.get(variant, TIERS["grunt"])["speed"])
		telegraph_time = 0.3 if weapon_kind == "knife" else 0.45
		cooldown_range = Vector2(0.7, 1.1)
	if unaware:
		_enter(State.IDLE)
		GameEvents.noise_made.connect(_on_noise)
	else:
		_enter(State.REPOSITION)


func _physics_process(delta: float) -> void:
	if _dead:
		return
	if _target == null or not is_instance_valid(_target):
		_target = get_tree().get_first_node_in_group("player") as Node3D
	if not is_on_floor():
		velocity.y -= _gravity * delta
	_state_time += delta

	var desired: Vector3 = Vector3.ZERO
	match state:
		State.IMPALED:
			velocity = Vector3.ZERO
			_animate_impaled(delta)
			return
		State.IDLE:
			_tick_idle(delta)
		State.REPOSITION:
			desired = _tick_chase() if is_melee() else _tick_reposition()
		State.AIM:
			if is_melee():
				_tick_windup(delta)
			else:
				_tick_aim(delta)
		State.COOLDOWN:
			if is_melee():
				_tick_recover(delta)
			else:
				_tick_cooldown(delta)
		State.FLEE:
			desired = _tick_flee(delta)

	if _door_exit != Vector3.INF:
		desired = _tick_door(delta)
	desired = _avoid_traffic(desired)
	var horizontal: Vector3 = Vector3(velocity.x, 0.0, velocity.z).move_toward(desired, 20.0 * delta)
	velocity.x = horizontal.x
	velocity.z = horizontal.z
	move_and_slide()

	_update_facing(delta, horizontal)
	_animate(delta, horizontal.length())


# --- Damage -----------------------------------------------------------------

## Applies damage. Returns true if this hit killed the grunt.
func take_hit(damage: float, point: Vector3, direction: Vector3, _is_head: bool) -> bool:
	if _dead:
		return false
	health -= damage
	_flash = 1.0
	_flinch = direction.normalized() * 0.25
	if health <= 0.0:
		_die(point, direction)
		return true
	if state == State.IMPALED:
		return false
	if state == State.IDLE:
		alert()
	if state == State.FLEE:
		return false
	# A hit staggers a melee wind-up every time.
	if is_melee() and state == State.AIM:
		_enter(State.COOLDOWN)
		return false
	# Getting shot interrupts a telegraph half the time: keeps fights lively.
	if state == State.AIM and randf() < 0.5:
		_enter(State.COOLDOWN)
	return false


## Armour absorbed a shot: flash and flinch, but keep the telegraph going.
func _on_armor_struck(_piece: ArmorPiece, _point: Vector3, direction: Vector3, _broke: bool) -> void:
	_flash = maxf(_flash, 0.6)
	_flinch = direction.normalized() * 0.15


## Intact armour pieces.
func armor_pieces() -> Array[ArmorPiece]:
	var out: Array[ArmorPiece] = []
	for a: Variant in _armor:
		if is_instance_valid(a) and not (a as ArmorPiece).is_broken():
			out.append(a)
	return out


func _die(point: Vector3, direction: Vector3, slow: bool = false) -> void:
	_dead = true
	var parent: Node = get_parent()
	if slow:
		Shatter.spawn_slow(parent, _visual, faction_color, point, direction)
	else:
		Shatter.spawn(parent, _visual, faction_color, point, direction)
		Sfx.play_at("kill", point, 2.0)
	_drop_weapon(parent)
	var sparks: ImpactSparks = SPARKS_SCENE.instantiate()
	parent.add_child(sparks)
	sparks.amount = 6 if slow else 40
	sparks.setup(point, -direction.normalized(), faction_color * 1.5)
	GameEvents.enemy_killed.emit(self)
	Surge.add_kill()
	died.emit(self)
	queue_free()


func is_dead() -> bool:
	return _dead


func is_melee() -> bool:
	return weapon_kind != "gun"


func is_alert() -> bool:
	return state != State.IDLE


# --- Awareness ----------------------------------------------------------------

## Wakes up and joins the fight (once). Emits [signal alerted].
func alert() -> void:
	if _dead or state != State.IDLE:
		return
	if GameEvents.noise_made.is_connected(_on_noise):
		GameEvents.noise_made.disconnect(_on_noise)
	Sfx.play_at("telegraph", global_position + Vector3.UP * 1.6, -10.0)
	_flash = 0.5
	_enter(State.REPOSITION)
	alerted.emit(self)


func _tick_idle(_delta: float) -> void:
	if _target == null or (_target.has_method("is_dead") and _target.is_dead()):
		return
	var to: Vector3 = _target.global_position - global_position
	var dist: float = to.length()
	var crouched: bool = _target.get("_is_crouching") == true
	if dist < touch_range * (0.6 if crouched else 1.0):
		alert()
		return
	if dist > sight_range:
		return
	var fwd: Vector3 = -global_basis.z
	var flat: Vector3 = Vector3(to.x, 0.0, to.z)
	if rad_to_deg(fwd.angle_to(flat)) <= sight_cone_deg * 0.5 and _has_los():
		alert()


func _on_noise(pos: Vector3, radius: float) -> void:
	if global_position.distance_to(pos) <= radius:
		alert()


# --- Doors and traffic (spec 21) ---------------------------------------------------

## Spawned in a SpawnDoor: walk straight out to [param exit] before fighting.
func enter_from_door(exit: Vector3) -> void:
	_door_exit = exit
	_door_time = 0.0
	if state == State.IDLE:
		_enter(State.REPOSITION)


func _tick_door(delta: float) -> Vector3:
	_door_time += delta
	var to: Vector3 = _door_exit - global_position
	to.y = 0.0
	if to.length() < 0.3 or _door_time > 2.5:
		_door_exit = Vector3.INF
		_enter(State.REPOSITION)
		return Vector3.ZERO
	return to.normalized() * move_speed


## Steps out of a lane when a car is coming, unless it is mid-aim at Rhett (then it
## holds its ground and may get hit). While a car is coming it won't walk into its lane.
func _avoid_traffic(desired: Vector3) -> Vector3:
	if state == State.AIM or state == State.IMPALED or state == State.IDLE:
		return desired
	var here: Vector3 = TrafficLane.escape_from(global_position, 1.4)
	if here != Vector3.ZERO:
		return here * maxf(move_speed * 1.6, 5.0)
	if desired.length() > 0.1:
		var next: Vector3 = global_position + desired.normalized() * 1.2
		if TrafficLane.escape_from(next, 1.8) != Vector3.ZERO:
			return Vector3.ZERO  # wait at the kerb for the car to pass
	return desired


# --- Execution (spec 21) --------------------------------------------------------

## Can the claw execute this one right now? (Alive, no intact armour.)
func is_executable() -> bool:
	return not _dead and state != State.IMPALED and armor_pieces().is_empty()


## Run through by the claw: frozen in place, arms thrown out, until finish_execution().
func impale(_from: Vector3) -> void:
	if _dead:
		return
	if GameEvents.noise_made.is_connected(_on_noise):
		GameEvents.noise_made.disconnect(_on_noise)
	_enter(State.IMPALED)
	velocity = Vector3.ZERO
	_flash = 0.5


## Cracks apart around the blade at [param wound] (slow shatter) and dies.
func finish_execution(wound: Vector3, blade_dir: Vector3) -> void:
	if _dead:
		return
	health = 0.0
	_die(wound, blade_dir, true)


func _animate_impaled(delta: float) -> void:
	var k: float = 1.0 - exp(-18.0 * delta)
	for arm: String in ["ShoulderL", "ShoulderR"]:
		var p: Node3D = _pivots[arm]
		p.rotation.x = lerp_angle(p.rotation.x, deg_to_rad(55.0), k)
		p.rotation.z = lerp_angle(p.rotation.z, deg_to_rad(38.0 if arm == "ShoulderL" else -38.0), k)
	_visual.rotation.x = lerp_angle(_visual.rotation.x, deg_to_rad(-9.0), k)
	_visual.position.y = lerpf(_visual.position.y, 0.08, k)
	NeonParts.set_param_recursive(_visual, "flash", 0.04 + 0.04 * sin(_state_time * 40.0))


func _drop_weapon(parent: Node) -> void:
	if drops == "":
		return
	var pickup: WeaponPickup = WeaponPickup.new()
	pickup.weapon = drops
	pickup.name = "%sPickup" % drops.capitalize()
	parent.add_child(pickup)
	pickup.global_position = global_position


# --- Melee AI -------------------------------------------------------------------

func _tick_chase() -> Vector3:
	if _target == null:
		return Vector3.ZERO
	var dist: float = global_position.distance_to(_target.global_position)
	if dist <= melee_range and _has_los():
		_enter(State.AIM)
		return Vector3.ZERO
	if _state_time > 0.35 or _agent.is_navigation_finished():
		_agent.target_position = _target.global_position
		_state_time = 0.0
	var dir: Vector3 = _agent.get_next_path_position() - global_position
	dir.y = 0.0
	if dir.length() < 0.05:
		dir = _target.global_position - global_position
		dir.y = 0.0
	return dir.normalized() * move_speed


func _tick_windup(_delta: float) -> void:
	_telegraph = clampf(_state_time / telegraph_time, 0.0, 1.0)
	if _state_time >= telegraph_time:
		_swing()
		_enter(State.COOLDOWN)


func _tick_recover(_delta: float) -> void:
	if _state_time >= _cooldown:
		_enter(State.REPOSITION)


func _swing() -> void:
	Sfx.play_at("melee_swing", global_position + Vector3.UP * 1.3, -4.0, 0.1)
	if _target == null or not _target.has_method("take_damage"):
		return
	var to: Vector3 = _target.global_position - global_position
	to.y = 0.0
	if to.length() > melee_hit_range or absf(_target.global_position.y - global_position.y) > 1.2:
		return
	var fwd: Vector3 = -global_basis.z
	if rad_to_deg(fwd.angle_to(to)) > 70.0:
		return
	if _target.get("invulnerable") == true:
		return
	_target.call("take_damage", 16.0 if weapon_kind == "knife" else 22.0, global_position + Vector3.UP * 1.4)
	Sfx.play_at("thump", _target.global_position + Vector3.UP * 1.4, -2.0)


func is_fleeing() -> bool:
	return state == State.FLEE


## Breaks and runs from the player (only if [member can_flee]). Emits [signal fled].
func flee() -> void:
	if _dead or not can_flee or state == State.FLEE:
		return
	_enter(State.FLEE)
	var now: int = Time.get_ticks_usec()
	var story: Node = get_tree().root.get_node_or_null("Story")
	if story != null and now - _last_shout_usec > 2_500_000:
		_last_shout_usec = now
		story.call("say", "GUARD", FLEE_LINES[randi() % FLEE_LINES.size()], 2.2)
	fled.emit(self)


func _tick_flee(delta: float) -> Vector3:
	# Out of the player's sight for a moment (or too long a chase): slip away.
	var seen: bool = _target != null and _los_between(global_position + Vector3.UP * EYE_HEIGHT, _target_eye())
	var far: bool = _target == null or global_position.distance_to(_target.global_position) > 8.0
	_hidden_time = _hidden_time + delta if (not seen and far) else 0.0
	if _hidden_time > 1.0 or _state_time > flee_timeout:
		_dead = true
		queue_free()
		return Vector3.ZERO
	if _agent.is_navigation_finished():
		if fmod(_state_time, 3.0) < delta:
			_agent.target_position = _flee_point()  # cornered: look for another way out
		return Vector3.ZERO
	var dir: Vector3 = _agent.get_next_path_position() - global_position
	dir.y = 0.0
	if dir.length() < 0.05:
		return Vector3.ZERO
	return dir.normalized() * move_speed * flee_speed_multiplier


## The reachable navmesh point furthest from the player, out of sight if possible.
func _flee_point() -> Vector3:
	var map: RID = get_world_3d().navigation_map
	if NavigationServer3D.map_get_iteration_id(map) == 0:
		return global_position
	var from: Vector3 = _target.global_position if _target != null else global_position
	var best: Vector3 = global_position
	var best_score: float = -INF
	for i: int in 16:
		var angle: float = randf() * TAU
		var candidate: Vector3 = global_position + Vector3(cos(angle), 0.0, sin(angle)) * randf_range(10.0, 28.0)
		candidate = NavigationServer3D.map_get_closest_point(map, candidate)
		if absf(candidate.y - global_position.y) > 3.0:
			continue  # stay on this floor
		var score: float = candidate.distance_to(from)
		if not _los_between(candidate + Vector3.UP * EYE_HEIGHT, from + Vector3.UP * 1.5):
			score += 15.0
		if score > best_score:
			best_score = score
			best = candidate
	return best


# --- AI ---------------------------------------------------------------------

func _enter(new_state: State) -> void:
	state = new_state
	_state_time = 0.0
	_telegraph = 0.0
	match new_state:
		State.REPOSITION:
			_agent.target_position = _target.global_position if (is_melee() and _target != null) else _pick_position()
		State.AIM:
			Sfx.play_at("telegraph", global_position + Vector3.UP * 1.4, -8.0)
		State.COOLDOWN:
			_cooldown = randf_range(cooldown_range.x, cooldown_range.y)
		State.FLEE:
			_hidden_time = 0.0
			_agent.target_position = _flee_point()


func _tick_reposition() -> Vector3:
	if _agent.is_navigation_finished() or _state_time > reposition_timeout:
		_enter(State.AIM if _has_los() else State.REPOSITION)
		return Vector3.ZERO
	var next: Vector3 = _agent.get_next_path_position()
	var dir: Vector3 = next - global_position
	dir.y = 0.0
	if dir.length() < 0.05:
		return Vector3.ZERO
	return dir.normalized() * move_speed


func _tick_aim(_delta: float) -> void:
	_telegraph = clampf(_state_time / telegraph_time, 0.0, 1.0)
	if _state_time >= telegraph_time:
		if _has_los():
			_fire()
			_shots_left -= 1
			_enter(State.COOLDOWN)
		else:
			_enter(State.REPOSITION)


func _tick_cooldown(_delta: float) -> void:
	if _state_time < _cooldown:
		return
	if _shots_left > 0 and _has_los():
		_enter(State.AIM)
	else:
		_shots_left = randi_range(shots_before_move.x, shots_before_move.y)
		_enter(State.REPOSITION)


func _pick_position() -> Vector3:
	if _target == null:
		return global_position
	var map: RID = get_world_3d().navigation_map
	if NavigationServer3D.map_get_iteration_id(map) == 0:
		return global_position  # navmesh not baked yet (alerted on the first frames)
	var best: Vector3 = global_position
	for i: int in 12:
		var angle: float = randf() * TAU
		var dist: float = randf_range(preferred_range.x, preferred_range.y)
		var candidate: Vector3 = _target.global_position + Vector3(cos(angle), 0.0, sin(angle)) * dist
		candidate = NavigationServer3D.map_get_closest_point(map, candidate)
		if TrafficLane.on_road(candidate):
			continue  # never choose to stand in traffic
		if _los_between(candidate + Vector3.UP * EYE_HEIGHT, _target_eye()):
			return candidate
		best = candidate
	return best


func _fire() -> void:
	var from: Vector3 = _muzzle.global_position
	var to: Vector3 = _target_eye() + Vector3.DOWN * 0.25
	var dir: Vector3 = (to - from).normalized()
	var err: float = deg_to_rad(aim_error_deg)
	dir = dir.rotated(Vector3.UP, randf_range(-err, err))
	dir = dir.rotated(dir.cross(Vector3.UP).normalized(), randf_range(-err, err) * 0.5)
	var bullet: EnemyBullet = BULLET_SCENE.instantiate()
	get_parent().add_child(bullet)
	bullet.launch(from, dir, bullet_speed, bullet_damage, faction_color)
	Sfx.play_at("enemy_shot", from, -2.0)


func _has_los() -> bool:
	if _target == null or (_target.has_method("is_dead") and _target.is_dead()):
		return false
	return _los_between(global_position + Vector3.UP * EYE_HEIGHT, _target_eye())


func _los_between(a: Vector3, b: Vector3) -> bool:
	var q: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(a, b, LOS_MASK)
	return get_world_3d().direct_space_state.intersect_ray(q).is_empty()


func _target_eye() -> Vector3:
	return _target.global_position + Vector3.UP * 1.5 if _target != null else global_position


# --- Presentation -------------------------------------------------------------

func _update_facing(delta: float, horizontal: Vector3) -> void:
	var look_dir: Vector3 = Vector3.ZERO
	if state == State.IDLE or state == State.IMPALED:
		return
	if is_melee() and state == State.REPOSITION and _target != null:
		look_dir = _target.global_position - global_position
	elif state == State.FLEE:
		look_dir = horizontal
	elif state != State.REPOSITION and _target != null:
		look_dir = _target.global_position - global_position
	elif horizontal.length() > 0.3:
		look_dir = horizontal
	look_dir.y = 0.0
	if look_dir.length() < 0.01:
		return
	var yaw: float = atan2(-look_dir.x, -look_dir.z)
	rotation.y = lerp_angle(rotation.y, yaw, 1.0 - exp(-turn_speed * delta))


func _animate(delta: float, speed: float) -> void:
	var stride: float = clampf(speed / move_speed, 0.0, 1.0)
	var prev_phase: float = _walk_phase
	_walk_phase += speed * delta * 2.4
	if speed > 0.6 and is_on_floor() and Footsteps.phase_steps(prev_phase, _walk_phase) > 0:
		var surface: String = Footsteps.resolve(Footsteps.floor_collider(self), global_position,
				Footsteps.rects_for(get_tree()))
		Sfx.play_at(Footsteps.step_sound(surface), global_position, -14.0 + 4.0 * stride, 0.08, 4.0)
	var swing: float = sin(_walk_phase) * deg_to_rad(32.0) * stride
	_pivots["HipL"].rotation.x = swing
	_pivots["HipR"].rotation.x = -swing
	# Knees bend backward (negative X).
	_pivots["KneeL"].rotation.x = -maxf(0.0, -sin(_walk_phase)) * deg_to_rad(40.0) * stride
	_pivots["KneeR"].rotation.x = -maxf(0.0, sin(_walk_phase)) * deg_to_rad(40.0) * stride

	# Arms: raised to aim while aiming/cooling down, lowered while moving.
	var aim_pitch: float = 0.0
	if _target != null:
		var to_t: Vector3 = _target_eye() - (global_position + Vector3.UP * 1.45)
		aim_pitch = atan2(to_t.y, Vector2(to_t.x, to_t.z).length())
	var raised: float = 1.0 if state != State.REPOSITION else 0.35
	# Arms hang along -Y; +X rotation swings them forward (-Z). 90 deg = level.
	var arm_x: float = lerpf(deg_to_rad(20.0), deg_to_rad(90.0) + aim_pitch, raised)
	if state == State.FLEE:
		arm_x = deg_to_rad(155.0)  # panic: hands over the head
	var right_x: float = arm_x
	var left_x: float = arm_x
	var k: float = 1.0 - exp(-12.0 * delta)
	if state == State.IDLE:
		match idle_pose:
			"warm":  # both hands held out low toward the fire, rubbing now and then
				var rub: float = 4.0 * sin(_state_time * 5.0) * maxf(sin(_state_time * 0.6), 0.0)
				left_x = deg_to_rad(52.0 + rub)
				right_x = deg_to_rad(52.0 - rub)
				_pivots["ShoulderL"].rotation.z = lerp_angle(_pivots["ShoulderL"].rotation.z, deg_to_rad(-12.0), k)
				_pivots["ShoulderR"].rotation.z = lerp_angle(_pivots["ShoulderR"].rotation.z, deg_to_rad(12.0), k)
			"guard":  # weapon low across the body, weight shifting
				left_x = deg_to_rad(30.0)
				right_x = deg_to_rad(38.0 + 3.0 * sin(_state_time * 0.5))
			_:  # on the phone: left hand up at the ear, weapon hand hanging, a slow sway
				left_x = deg_to_rad(150.0)
				right_x = deg_to_rad(8.0 + 4.0 * sin(_state_time * 0.7))
				_pivots["ShoulderL"].rotation.z = lerp_angle(_pivots["ShoulderL"].rotation.z, deg_to_rad(25.0), k)
	elif is_melee():
		left_x = deg_to_rad(35.0) if state == State.REPOSITION else deg_to_rad(55.0)
		match state:
			State.AIM:  # wind-up: weapon raised high behind the head
				right_x = lerpf(deg_to_rad(60.0), deg_to_rad(200.0), _telegraph)
				k = 1.0 - exp(-25.0 * delta)
			State.COOLDOWN:  # follow-through: snapped down and across
				right_x = deg_to_rad(20.0) if _state_time < 0.25 else deg_to_rad(45.0)
				k = 1.0 - exp(-40.0 * delta) if _state_time < 0.12 else k
			_:
				right_x = deg_to_rad(45.0)
		_pivots["ShoulderR"].rotation.z = lerp_angle(_pivots["ShoulderR"].rotation.z, 0.0, k)
	else:
		_pivots["ShoulderR"].rotation.z = lerp_angle(_pivots["ShoulderR"].rotation.z, 0.0, k)
	_pivots["ShoulderR"].rotation.x = lerp_angle(_pivots["ShoulderR"].rotation.x, right_x, k)
	_pivots["ShoulderL"].rotation.x = lerp_angle(_pivots["ShoulderL"].rotation.x, left_x, 1.0 - exp(-12.0 * delta))
	if state != State.IDLE:
		_pivots["ShoulderL"].rotation.z = lerp_angle(_pivots["ShoulderL"].rotation.z, 0.0, k)
		if not is_melee():
			_pivots["ShoulderR"].rotation.z = lerp_angle(_pivots["ShoulderR"].rotation.z, 0.0, k)
		var ember: Node3D = _pivots["ShoulderL"].get_node_or_null("Ember") as Node3D
		if ember != null:
			ember.queue_free()  # phone away

	# Hit flash, flinch, telegraph glow.
	_flash = maxf(_flash - delta / 0.12, 0.0)
	_flinch = _flinch.move_toward(Vector3.ZERO, delta * 2.0)
	_visual.position = global_basis.inverse() * _flinch * 0.4
	NeonParts.set_param_recursive(_visual, "flash", _flash)
	NeonParts.set_param_recursive(_gun, "line_color", faction_color.lerp(Color.WHITE, _telegraph) * (1.0 + _telegraph * 3.0))


func _build_visual() -> void:
	_pivots = NeonMannequin.build(self, faction_color)
	_visual = _pivots["Visual"]
	_dress()
	# Weapon held at the end of the right arm (arm hangs along -Y).
	var gun_box: BoxMesh = BoxMesh.new()
	match weapon_kind:
		"pipe":  # a length of pipe sticking out past the fist
			gun_box.size = Vector3(0.05, 0.85, 0.05)
			_gun = NeonParts.create(gun_box, faction_color, 0.01)
			_gun.position = Vector3(-0.1, -0.85, -0.03)
		"knife":
			gun_box.size = Vector3(0.02, 0.3, 0.05)
			_gun = NeonParts.create(gun_box, faction_color.lerp(Color.WHITE, 0.4), 0.01)
			_gun.position = Vector3(-0.1, -0.72, -0.03)
		_:
			gun_box.size = Vector3(0.05, 0.22, 0.09)
			_gun = NeonParts.create(gun_box, faction_color, 0.01)
			_gun.position = Vector3(-0.1, -0.62, -0.03)
	_pivots["ShoulderR"].add_child(_gun)
	if unaware and idle_pose == "phone":
		# The phone screen glowing at the raised left hand.
		var phone: BoxMesh = BoxMesh.new()
		phone.size = Vector3(0.015, 0.13, 0.07)
		var e: Node3D = NeonParts.create(phone, Color(0.75, 0.9, 1.0) * 2.5, 0.004)
		e.name = "Ember"
		e.position = Vector3(0.06, -0.6, -0.02)
		_pivots["ShoulderL"].add_child(e)
	_muzzle = Marker3D.new()
	_muzzle.position = Vector3(0, -0.13, 0)
	_gun.add_child(_muzzle)


func _apply_tier() -> void:
	var tier: Dictionary = TIERS.get(variant, TIERS["grunt"])
	max_health *= float(tier["health"])
	move_speed *= float(tier["speed"])


## Hats/accessories and shoot-off armour for the tier.
func _dress() -> void:
	var tier: Dictionary = TIERS.get(variant, TIERS["grunt"])
	var armor_tint: Color = Outfit.tint_of(faction_color)
	for piece: String in tier["armor"]:
		var a: ArmorPiece = Outfit.attach_armor(_pivots, piece, armor_tint, float(tier["armor_hp"]))
		if a != null:
			a.struck.connect(_on_armor_struck)
			_armor.append(a)
	var extras: Array[String] = accessories.duplicate()
	if extras.is_empty() and variant == "grunt":
		extras = _random_light_look()
	var taken: Array[String] = []
	taken.assign(tier["armor"])
	taken.append_array(extras)
	for piece: String in Outfit.compatible(taken):
		if not Outfit.is_armor(piece):
			Outfit.attach(_pivots, piece, Outfit.accent_of(faction_color), 0.8)


func _random_light_look() -> Array[String]:
	var look: Array[String] = []
	var r: float = randf()
	if r < 0.35:
		look.append("Cap")
	elif r < 0.6:
		look.append("Beanie")
	elif r < 0.7:
		look.append("Hood")
	r = randf()
	if r < 0.2:
		look.append("Shades")
	elif r < 0.3:
		look.append("Visor")
	return look
