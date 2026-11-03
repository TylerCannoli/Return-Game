class_name CrowdPerson
extends Node3D
## One civilian in a [Crowd] (spec 22): a rigged mannequin with no physics and no
## per-node process. The Crowd ticks it (movement + animation) at a rate that drops
## with distance, so dozens of people stay cheap. Bullets pass through (no hitboxes),
## and nothing collides with it, so it never blocks combat.
## Roles: idle, talk, shop (idle facing a stall), phone, warm (at a fire), guard,
## sit (on a seat of [member seat_height]), dance (a CrowdClips dance), walk (wanders
## the Crowd's lane graph). [method flee] runs it along a path and hides it at the end.

signal gone(person: CrowdPerson)

enum Mode { STAND, WALK, FLEE, GONE }

@export_enum("idle", "talk", "shop", "phone", "warm", "guard", "sit", "dance", "walk") var role: String = "idle"
@export var color: Color = Color(0.8, 0.75, 1.0)
@export var child: bool = false
## Empty = a random civilian look.
@export var outfit: Array[String] = []
@export var accessory_color: Color = Color(0, 0, 0, 0)
@export var seat_height: float = 0.55
@export var dance_clip: String = "dance_a"
## Walkers: speed (m/s), metres right of the lane, first graph edge (a -> b) and how far along.
@export var walk_speed: float = 1.3
@export var lane_offset: float = 0.0
@export var start_edge: Vector2i = Vector2i(-1, -1)
@export var start_t: float = 0.0
## Never flees (e.g. a drunk asleep on a bench); 0 = flees.
@export var stays: bool = false

var mode: Mode = Mode.STAND
var rig: NeonRig
var crowd: Crowd

var _pivots: Dictionary
var _base: StringName = &"idle"
var _a: int = -1
var _b: int = -1
var _prev: int = -1
var _t: float = 0.0
var _vel: Vector3 = Vector3.ZERO
var _wait: float = 0.0
var _path: PackedVector3Array = PackedVector3Array()
var _path_i: int = 0
var _delay: float = 0.0
var _flee_speed: float = 4.3
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()


func _ready() -> void:
	_rng.seed = hash(name) ^ int(position.x * 97.0) ^ int(position.z * 31.0)
	CrowdClips.ensure()
	_pivots = NeonMannequin.build(self, color)
	rig = NeonMannequin.rig_of(_pivots)
	_dress()
	if child:
		(_pivots["Visual"] as Node3D).scale = Vector3.ONE * 0.62
	var body: GeometryInstance3D = _pivots.get("Body") as GeometryInstance3D
	if body != null:
		body.visibility_range_end = 30.0
		body.visibility_range_end_margin = 4.0
	if rig == null:
		return
	rig.set_process(false)  # the Crowd ticks it
	rig.body_scale = 0.62 if child else 1.0
	match role:
		"talk":
			_base = &"talk"
		"phone":
			_base = &"idle_phone"
		"warm":
			_base = &"idle_warm"
		"guard":
			_base = &"idle_guard"
		"dance":
			_base = StringName(dance_clip)
		_:
			_base = &"idle"
	rig.set_base(_base, 0.0)
	if role == "sit":
		NeonMannequin.pose_sit(_pivots, seat_height)
	if role == "walk":
		mode = Mode.WALK
	if role != "dance":
		rig.player.speed_scale = _rng.randf_range(0.85, 1.15)
		rig.step(_rng.randf() * 4.0)  # out of step with the people around
	else:
		rig.step(0.0)


## Called by the Crowd once its graph is ready.
func setup(owner_crowd: Crowd) -> void:
	crowd = owner_crowd
	if mode != Mode.WALK:
		return
	if start_edge.x < 0 or crowd.points.is_empty():
		mode = Mode.STAND
		return
	_a = start_edge.x
	_b = start_edge.y
	_t = start_t
	_place_on_edge()


func is_gone() -> bool:
	return mode == Mode.GONE


func is_fleeing() -> bool:
	return mode == Mode.FLEE


## Runs along [param path] (world points) after [param delay] world seconds, then hides.
func flee(path: PackedVector3Array, delay: float) -> void:
	if mode == Mode.FLEE or mode == Mode.GONE or stays:
		return
	mode = Mode.FLEE
	_path = path
	_path_i = 0
	_delay = delay
	_flee_speed = RigClips.SPEED["flee"] * _rng.randf_range(0.85, 1.1)
	if rig != null:
		rig.run_clip = &"flee"
		rig.walk_clip = &"flee"


## Advances movement and animation by [param dt] (world seconds).
func tick(dt: float) -> void:
	match mode:
		Mode.WALK:
			_tick_walk(dt)
		Mode.FLEE:
			_tick_flee(dt)
		Mode.GONE:
			return
	if rig != null:
		rig.step(dt)


func _tick_walk(dt: float) -> void:
	var pa: Vector3 = crowd.points[_a]
	var pb: Vector3 = crowd.points[_b]
	var seg: float = maxf(pa.distance_to(pb), 0.1)
	var dir: Vector3 = (pb - pa) / seg
	# Give way to Rhett: stop when he is right in front.
	var speed: float = walk_speed
	if _wait > 0.0:
		_wait -= dt
		speed = 0.0
	elif crowd.player_pos != Vector3.INF:
		var to_p: Vector3 = crowd.player_pos - global_position
		to_p.y = 0.0
		if to_p.length() < 1.3 and to_p.normalized().dot(dir) > 0.5:
			_wait = 0.8
			speed = 0.0
	_t += speed * dt / seg
	if _t >= 1.0:
		_prev = _a
		_a = _b
		_b = crowd.next_wander(_a, _prev, _rng)
		_t = 0.0
	var before: Vector3 = global_position
	_place_on_edge()
	_vel = (global_position - before) / maxf(dt, 0.0001)
	_face(_vel, dt)
	_locomote()


func _place_on_edge() -> void:
	var pa: Vector3 = crowd.points[_a]
	var pb: Vector3 = crowd.points[_b]
	var dir: Vector3 = (pb - pa)
	dir.y = 0.0
	var right: Vector3 = dir.normalized().cross(Vector3.UP) if dir.length() > 0.01 else Vector3.ZERO
	global_position = pa.lerp(pb, _t) + right * lane_offset
	if dir.length() > 0.01 and _vel == Vector3.ZERO:
		rotation.y = atan2(-dir.x, -dir.z)


func _tick_flee(dt: float) -> void:
	if _delay > 0.0:
		_delay -= dt
		if _delay <= 0.0 and role == "sit":
			NeonMannequin.pose_stand(_pivots)
		_vel = Vector3.ZERO
		_locomote()
		return
	if _path_i >= _path.size():
		_vanish()
		return
	var target: Vector3 = _path[_path_i]
	var to: Vector3 = target - global_position
	to.y = 0.0
	var step: float = _flee_speed * dt
	if to.length() <= step:
		global_position = Vector3(target.x, global_position.y, target.z)
		_path_i += 1
		if _path_i >= _path.size():
			_vanish()
			return
	else:
		global_position += to.normalized() * step
	_vel = to.normalized() * _flee_speed
	_face(_vel, dt * 2.0)
	_locomote()


func _vanish() -> void:
	mode = Mode.GONE
	visible = false
	if rig != null:
		rig.freeze()
	gone.emit(self)


func _face(v: Vector3, dt: float) -> void:
	if Vector2(v.x, v.z).length() < 0.2:
		return
	rotation.y = lerp_angle(rotation.y, atan2(-v.x, -v.z), 1.0 - exp(-8.0 * dt))


func _locomote() -> void:
	if rig != null:
		rig.locomote(global_basis.inverse() * _vel, &"idle" if mode == Mode.FLEE else _base)


func _dress() -> void:
	var pieces: Array[String] = outfit.duplicate()
	if pieces.is_empty():
		pieces = Outfit.random_civilian(_rng, child)
	var tint: Color = accessory_color
	if tint.a <= 0.0:
		tint = Color.from_hsv(fposmod(color.h + 0.33 + _rng.randf_range(-0.08, 0.08), 1.0), 0.45, 1.0)
	for piece: String in Outfit.compatible(pieces):
		var parts: Array[Node3D] = Outfit.attach(_pivots, piece, tint, 0.8)
		for p: Node3D in parts:
			for gi: Node in p.find_children("*", "GeometryInstance3D", true, false):
				(gi as GeometryInstance3D).visibility_range_end = 25.0
			if p is GeometryInstance3D:
				(p as GeometryInstance3D).visibility_range_end = 25.0
