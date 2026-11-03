class_name Swing
extends StaticBody3D
## Swing set with one pendulum seat. push() adds energy; world time.
## Visuals are the `swing_frame` + `swing_seat` props (docs/specs/16-props.md);
## `seat_marker` is where a rider sits, `push_point` where Rhett stands to push.

## The model's top bar is at 2.6 m; the seat hangs 2.05 m below it.
const BAR_HEIGHT: float = 2.6
const CHAIN_LENGTH: float = 2.05

@export var color: Color = Color(1.0, 0.78, 0.38)
@export var seat_color: Color = Color(1.0, 0.62, 0.42)
@export var damping: float = 0.25
@export var push_strength: float = 1.1

var seat_marker: Marker3D
var push_point: Vector3
var _pivot: Node3D
var _angle: float = 0.0
var _vel: float = 0.0


func _ready() -> void:
	var frame: NeonProp = NeonProp.new()
	frame.name = "Frame"
	frame.prop = "swing_frame"
	frame.line_color = color
	add_child(frame)
	_pivot = Node3D.new()
	_pivot.name = "Pivot"
	_pivot.position.y = BAR_HEIGHT
	add_child(_pivot)
	var seat: NeonProp = NeonProp.new()
	seat.name = "Seat"
	seat.prop = "swing_seat"
	seat.line_color = seat_color
	seat.collide = false
	seat.add_to_group(&"dynamic")  # it swings: StaticBatcher must not bake it
	_pivot.add_child(seat)
	seat_marker = Marker3D.new()
	seat_marker.position = Vector3(0, -CHAIN_LENGTH + 0.03, 0)
	_pivot.add_child(seat_marker)
	push_point = global_position + global_basis * Vector3(0, 0, 1.6)


func push() -> void:
	_vel += push_strength
	Sfx.play_at("swing_creak", seat_marker.global_position, -8.0, 0.12)


func _physics_process(delta: float) -> void:
	var g: float = 9.8 / CHAIN_LENGTH
	var prev_vel: float = _vel
	_vel += -g * sin(_angle) * delta
	_vel *= 1.0 - damping * delta
	# The chains creak at the top of each arc (velocity changes sign).
	if signf(prev_vel) != signf(_vel) and absf(_angle) > 0.3 and Sfx.resolve_name("swing_creak") == "swing_creak":
		Sfx.play_at("swing_creak", _pivot.global_position, -16.0, 0.15)
	_angle = clampf(_angle + _vel * delta, -1.2, 1.2)
	_pivot.rotation.x = _angle
