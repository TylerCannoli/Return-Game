class_name Daughter
extends CharacterBody3D
## Rhett's daughter: a child-scale glass figure in soft yellow (her motif).
## Follows, runs to points, sits on seats, holds an ice cream.
## See docs/specs/10-inciting-incident.md.

signal arrived

enum Mode { IDLE, FOLLOW, GOTO, SEATED }

@export var color: Color = Color(1.0, 0.9, 0.5)
@export var size_scale: float = 0.62
@export var walk_speed: float = 2.0
@export var run_speed: float = 3.8
@export var follow_distance: float = 1.8
## Something small and cute in her colour (docs/specs/13-gear-armour.md).
@export var accessory: String = "Bow"

var mode: Mode = Mode.IDLE
var _goal: Vector3
var _seat: Node3D
var _home: Node  ## Where she lives when not seated (sit_on reparents her to the seat).
var _pivots: Dictionary
var _phase: float = 0.0
var _t: float = 0.0
var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")


func _ready() -> void:
	collision_layer = 0
	collision_mask = 1
	_pivots = NeonMannequin.build(self, color)
	(_pivots["Visual"] as Node3D).scale = Vector3.ONE * size_scale
	if accessory != "":
		Outfit.attach(_pivots, accessory, color.lerp(Color(1.0, 0.8, 0.3), 0.3), 1.0)
	var shape: CollisionShape3D = CollisionShape3D.new()
	var cap: CapsuleShape3D = CapsuleShape3D.new()
	cap.radius = 0.22
	cap.height = 1.1
	shape.shape = cap
	shape.position.y = 0.55
	add_child(shape)


func follow() -> void:
	_unsit()
	mode = Mode.FOLLOW


func run_to(point: Vector3) -> void:
	_unsit()
	_goal = point
	mode = Mode.GOTO


## Seats her on a marker. She is reparented under it, so she rides with the seat's
## transform on the same frame (a car moved in _process, a swing): copying the seat's
## transform from _physics_process lagged and stuttered, worst in Surge, where physics
## ticks only ~6 times per real second.
func sit_on(seat: Node3D, holding_chains: bool = false) -> void:
	_seat = seat
	mode = Mode.SEATED
	if _home == null:
		_home = get_parent()
	if get_parent() == seat:
		transform = Transform3D.IDENTITY
	elif get_parent() != null and not get_parent().is_node_ready():
		_move_to_seat.call_deferred(seat)  # the parent is still setting up its children
		global_transform = seat.global_transform
	else:
		_move_to_seat(seat)
	NeonMannequin.pose_sit(_pivots, 0.12)
	for arm: String in ["ShoulderL", "ShoulderR"]:
		# Holding the swing's chains, or hands in her lap.
		(_pivots[arm] as Node3D).rotation.x = deg_to_rad(150.0 if holding_chains else 35.0)


func _move_to_seat(seat: Node3D) -> void:
	if _seat != seat or not is_instance_valid(seat):
		return
	reparent(seat, false)
	transform = Transform3D.IDENTITY


## Reaching forward for her dad (crash beat).
func reach() -> void:
	for arm: String in ["ShoulderL", "ShoulderR"]:
		(_pivots[arm] as Node3D).rotation.x = deg_to_rad(100.0)
	(_pivots["ShoulderL"] as Node3D).rotation.z = deg_to_rad(-30.0)


func give_ice_cream() -> void:
	var cone: CylinderMesh = CylinderMesh.new()
	cone.top_radius = 0.05
	cone.bottom_radius = 0.0
	cone.height = 0.14
	cone.radial_segments = 5
	cone.rings = 1
	var c: Node3D = NeonParts.create(NeonParts.flatten(cone), Color(1.0, 0.75, 0.4), 0.006)
	var scoop: SphereMesh = SphereMesh.new()
	scoop.radius = 0.055
	scoop.height = 0.11
	scoop.radial_segments = 6
	scoop.rings = 3
	var s: Node3D = NeonParts.create(NeonParts.flatten(scoop), Color(1.0, 0.55, 0.7), 0.006)
	s.position.y = 0.09
	c.add_child(s)
	c.position = Vector3(0, -0.62, -0.02)
	c.rotation.x = PI
	(_pivots["ShoulderR"] as Node3D).add_child(c)


func _unsit() -> void:
	if mode == Mode.SEATED:
		NeonMannequin.pose_stand(_pivots)
		if _home != null and get_parent() != _home:
			reparent(_home, true)
		global_rotation = Vector3(0, global_rotation.y, 0)
	_seat = null


## Seated: kicking legs, on the render frame (world time) like whatever she sits on.
func _process(delta: float) -> void:
	if mode != Mode.SEATED:
		return
	_t += delta
	(_pivots["HipL"] as Node3D).rotation.x = deg_to_rad(90.0) + sin(_t * 3.0) * 0.15
	(_pivots["HipR"] as Node3D).rotation.x = deg_to_rad(90.0) - sin(_t * 3.0) * 0.15


func _physics_process(delta: float) -> void:
	if mode == Mode.SEATED:
		return
	_t += delta
	if not is_on_floor():
		velocity.y -= _gravity * delta
	var desired: Vector3 = Vector3.ZERO
	var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	match mode:
		Mode.FOLLOW:
			if player != null:
				var to: Vector3 = player.global_position - global_position
				to.y = 0.0
				var d: float = to.length()
				if d > follow_distance:
					desired = to.normalized() * (run_speed if d > 5.0 else walk_speed)
		Mode.GOTO:
			var to_goal: Vector3 = _goal - global_position
			to_goal.y = 0.0
			if to_goal.length() < 0.35:
				mode = Mode.IDLE
				arrived.emit()
			else:
				desired = to_goal.normalized() * run_speed
	var h: Vector3 = Vector3(velocity.x, 0, velocity.z).move_toward(desired, 14.0 * delta)
	velocity.x = h.x
	velocity.z = h.z
	move_and_slide()
	# Facing: where she's going, otherwise towards her dad.
	var look: Vector3 = h if h.length() > 0.2 else ((player.global_position - global_position) if player != null else Vector3.ZERO)
	look.y = 0.0
	if look.length() > 0.01:
		rotation.y = lerp_angle(rotation.y, atan2(-look.x, -look.z), 1.0 - exp(-10.0 * delta))
	_animate(delta, h.length())


func _animate(delta: float, speed: float) -> void:
	var stride: float = clampf(speed / run_speed, 0.0, 1.0)
	_phase += speed * delta * 4.0
	var swing: float = sin(_phase) * deg_to_rad(40.0) * stride
	(_pivots["HipL"] as Node3D).rotation.x = swing
	(_pivots["HipR"] as Node3D).rotation.x = -swing
	(_pivots["KneeL"] as Node3D).rotation.x = -maxf(0.0, -sin(_phase)) * deg_to_rad(50.0) * stride
	(_pivots["KneeR"] as Node3D).rotation.x = -maxf(0.0, sin(_phase)) * deg_to_rad(50.0) * stride
	(_pivots["ShoulderL"] as Node3D).rotation.x = -swing * 0.8
	(_pivots["ShoulderR"] as Node3D).rotation.x = swing * 0.8 if not (_pivots["ShoulderR"] as Node3D).get_child_count() > 1 else deg_to_rad(60.0)
	var bounce: float = absf(sin(_phase)) * 0.04 * stride + sin(_t * 2.0) * 0.008 * (1.0 - stride)
	(_pivots["Visual"] as Node3D).position.y = bounce
