class_name Elevator
extends Node3D
## A lift between floors: a child "Cab" (AnimatableBody3D) that carries the
## player and enemies, with sliding cab doors and landing doors. Moves in world
## time (the physics delta), so Surge slows the ride. Locked (red) until
## [method open]; then the player standing in the cab's "RideZone" for
## [member ride_delay] sends it to the next floor.
## See docs/specs/09-prologue-complex.md ("Elevator").
##
## Expected children (the generator builds them):
##   Cab (AnimatableBody3D): CollisionShape3D walls/floor/roof, "DoorL*"/"DoorR*"
##     leaves (NeonBox visuals and CollisionShape3D shapes), "RideZone" (Area3D),
##     "Pip*" NeonBoxes (floor indicator, bottom to top).
##   Landing<N> (Node3D at floor N's height): "LeafL*"/"LeafR*" NeonBoxes.

signal departed(from_floor: int)
signal arrived(floor_index: int)

## Cab floor height (local Y) of each floor, bottom to top.
@export var floors: PackedFloat32Array = PackedFloat32Array([0.0, 60.0])
@export var start_floor: int = 0
## Top speed (m/s, world time) and acceleration (m/s²).
@export var speed: float = 9.0
@export var accel: float = 4.0
@export var door_time: float = 0.8
## Seconds the player must stand in the cab before it leaves.
@export var ride_delay: float = 0.9
@export var locked: bool = true
## Once it has reached the top floor it stays there.
@export var one_way: bool = true
## Door leaves slide this far apart (each moves half) along [member door_axis] (cab-local).
@export var door_width: float = 4.0
@export var door_axis: Vector3 = Vector3.RIGHT
@export var locked_color: Color = Color(1.0, 0.15, 0.2)
@export var open_color: Color = Color(0.45, 0.85, 1.0)
@export var arrive_color: Color = Color(1.0, 0.85, 0.45)
@export var pip_off_color: Color = Color(0.12, 0.2, 0.45)
@export_group("Chatter")
## Subtitled when the cab departs (Chatter format: "SPEAKER|text" or "text").
@export var ride_lines: Array[String] = []
@export var ride_speaker: String = "RADIO"
@export_group("Sound")
@export var ding_sound: String = "elevator_ding"
@export var ding_fallback: String = "door"
@export var hum_sound: String = "elevator_hum"
@export var hum_fallback: String = "train_rumble"

enum Phase { IDLE, CLOSING, MOVING, OPENING }

var floor_index: int = 0
var phase: Phase = Phase.IDLE

var _cab: AnimatableBody3D
var _y: float = 0.0
var _vel: float = 0.0
var _target_floor: int = 0
var _door_k: float = 0.0  # 0 closed, 1 open
var _reached_top: bool = false
var _rider_time: float = 0.0
var _riders: Array[Node3D] = []
var _leaves: Array[Dictionary] = []  # {node, closed: Vector3, sign: float, landing: int (-1 = cab)}
var _pips: Array[NeonBox] = []
var _hum: AudioStreamPlayer3D
var _rode_once: bool = false
var _flash: float = 0.0


func _ready() -> void:
	_cab = get_node("Cab") as AnimatableBody3D
	_cab.sync_to_physics = true
	if not _cab.is_in_group(&"dynamic"):
		_cab.add_to_group(&"dynamic")
	floor_index = clampi(start_floor, 0, floors.size() - 1)
	_target_floor = floor_index
	_y = floors[floor_index]
	_cab.position.y = _y
	_collect_leaves(_cab, -1)
	for i: int in floors.size():
		var landing: Node = get_node_or_null("Landing%d" % i)
		if landing != null:
			_collect_leaves(landing, i)
	for c: Node in _cab.get_children():
		if c is NeonBox and String(c.name).begins_with("Pip"):
			_pips.append(c)
	var zone: Area3D = _cab.get_node_or_null("RideZone") as Area3D
	if zone != null:
		zone.collision_layer = 0
		zone.collision_mask = 1 << 1  # player
		zone.monitorable = false
		zone.body_entered.connect(func(b: Node3D) -> void:
			if b.is_in_group("player") and not _riders.has(b):
				_riders.append(b))
		zone.body_exited.connect(func(b: Node3D) -> void: _riders.erase(b))
	_door_k = 0.0 if locked else 1.0
	_reached_top = floor_index == floors.size() - 1
	_apply_doors()
	_apply_colors()
	_apply_pips()
	var hum: String = hum_sound if Sfx.has_sound(hum_sound) else hum_fallback
	_hum = Sfx.play_loop_3d(hum, _cab, -60.0, 6.0)


## Unlocks the elevator: doors turn cyan and slide open (MissionStep.opens).
func open() -> void:
	if not locked:
		return
	locked = false
	phase = Phase.OPENING
	_apply_colors()
	Sfx.play_at("door", _cab.global_position + Vector3.UP * 1.5, 0.0, 0.0)


## Unlocks with the doors already open (checkpoint resume).
func open_instantly() -> void:
	locked = false
	phase = Phase.IDLE
	_door_k = 1.0
	_apply_doors()
	_apply_colors()


## True once the cab has reached the top floor (the ride step's condition).
func is_done() -> bool:
	return _reached_top


## Parks the cab at the top floor with the doors open (checkpoint resume).
func mark_done() -> void:
	locked = false
	floor_index = floors.size() - 1
	_target_floor = floor_index
	_y = floors[floor_index]
	_vel = 0.0
	_cab.position.y = _y
	_door_k = 1.0
	phase = Phase.IDLE
	_reached_top = true
	_rode_once = true
	_apply_doors()
	_apply_colors()
	_apply_pips()


## Sends the cab to [param index] (closes the doors first).
func go_to(index: int) -> void:
	index = clampi(index, 0, floors.size() - 1)
	if locked or index == floor_index or phase == Phase.MOVING or phase == Phase.CLOSING:
		return
	_target_floor = index
	phase = Phase.CLOSING
	Sfx.play_at("door", _cab.global_position + Vector3.UP * 1.5, -4.0, 0.0)


func is_moving() -> bool:
	return phase == Phase.MOVING


## Cab floor height (local), for tests and presentation.
func cab_height() -> float:
	return _y


func progress() -> float:
	var lo: float = floors[0]
	var hi: float = floors[floors.size() - 1]
	return clampf((_y - lo) / maxf(hi - lo, 0.01), 0.0, 1.0)


func _physics_process(delta: float) -> void:
	_flash = maxf(_flash - delta * 1.5, 0.0)
	match phase:
		Phase.IDLE:
			_tick_idle(delta)
		Phase.CLOSING:
			_door_k = move_toward(_door_k, 0.0, delta / door_time)
			if _door_k <= 0.0:
				phase = Phase.MOVING
				_vel = 0.0
				departed.emit(floor_index)
				if not _rode_once:
					_rode_once = true
					Chatter.play(self, ride_lines, ride_speaker, 0.6)
		Phase.MOVING:
			_tick_move(delta)
		Phase.OPENING:
			_door_k = move_toward(_door_k, 1.0, delta / door_time)
			if _door_k >= 1.0:
				phase = Phase.IDLE
	_cab.position.y = _y
	_apply_doors()
	if _flash > 0.0 or phase == Phase.MOVING:
		_apply_colors()
	if _hum != null:
		var level: float = clampf(absf(_vel) / maxf(speed, 0.01), 0.0, 1.0)
		_hum.volume_db = -8.0 + linear_to_db(maxf(level, 0.001))
		_hum.pitch_scale = lerpf(1.0, 0.55, Surge.blend) * lerpf(0.8, 1.1, level)


func _tick_idle(delta: float) -> void:
	if locked or _riders.is_empty():
		_rider_time = 0.0
		return
	if one_way and _reached_top:
		return
	_rider_time += delta
	if _rider_time >= ride_delay:
		_rider_time = 0.0
		go_to((floor_index + 1) % floors.size())


func _tick_move(delta: float) -> void:
	var goal: float = floors[_target_floor]
	var d: float = goal - _y
	var dir: float = signf(d)
	# Accelerate toward the goal, brake so we stop on it.
	var brake_v: float = sqrt(2.0 * accel * absf(d))
	var want: float = dir * minf(speed, brake_v)
	_vel = move_toward(_vel, want, accel * delta)
	if absf(_vel) < 0.3:
		_vel = dir * 0.3  # creep the last centimetres
	var step: float = _vel * delta
	if absf(step) >= absf(d):
		_y = goal
		_vel = 0.0
		_arrive()
	else:
		_y += step
	_apply_pips()


func _arrive() -> void:
	floor_index = _target_floor
	phase = Phase.OPENING
	_flash = 1.0
	if floor_index == floors.size() - 1:
		_reached_top = true
	var ding: String = ding_sound if Sfx.has_sound(ding_sound) else ding_fallback
	Sfx.play_at(ding, _cab.global_position + Vector3.UP * 2.4, 0.0, 0.0)
	_apply_pips()
	arrived.emit(floor_index)


func _collect_leaves(parent: Node, landing: int) -> void:
	for c: Node in parent.get_children():
		var n: String = String(c.name)
		var left: bool = n.begins_with("DoorL") or n.begins_with("LeafL")
		var right: bool = n.begins_with("DoorR") or n.begins_with("LeafR")
		if (left or right) and c is Node3D:
			if c is NeonBox and not c.is_in_group(&"dynamic"):
				c.add_to_group(&"dynamic")
			_leaves.append({"node": c, "closed": (c as Node3D).position, "sign": -1.0 if left else 1.0,
					"landing": landing})


func _apply_doors() -> void:
	var k: float = smoothstep(0.0, 1.0, _door_k)
	var axis: Vector3 = door_axis.normalized()
	for leaf: Dictionary in _leaves:
		var lk: float = k
		var landing: int = leaf["landing"]
		if landing >= 0 and (landing != floor_index or phase == Phase.MOVING):
			lk = 0.0
		var node: Node3D = leaf["node"]
		node.position = (leaf["closed"] as Vector3) + axis * float(leaf["sign"]) * door_width * 0.5 * lk


func _apply_colors() -> void:
	var c: Color = locked_color if locked else open_color
	if _flash > 0.0:
		c = c.lerp(arrive_color, _flash)
	for leaf: Dictionary in _leaves:
		var node: Node = leaf["node"]
		if node is NeonBox:
			(node as NeonBox).line_color = c


func _apply_pips() -> void:
	if _pips.is_empty():
		return
	var lit: int = int(round(progress() * float(_pips.size())))
	for i: int in _pips.size():
		var on: bool = i < lit
		var top: bool = _reached_top and phase != Phase.MOVING
		_pips[i].line_color = (arrive_color if top else open_color) if on else pip_off_color
