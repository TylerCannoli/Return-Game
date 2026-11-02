class_name NeonCar
extends StaticBody3D
## The family car (spec 15): a friendly estate built from
## assets/models/vehicles/family_car.glb, with a full interior seen from the
## driver's seat. Faces -Z. Markers: driver_eye, back_seat, door_point.
## [member wrecked] swaps in the post-rollover model (wake scene).

const MODEL: String = "family_car"
const WRECKED_MODEL: String = "family_car_wrecked"
const BODY_LINES: float = 0.006
const INTERIOR_LINES: float = 0.0032

@export var body_color: Color = Color(0.5, 0.89, 0.77)
@export var trim_color: Color = Color(0.55, 0.6, 0.78)
@export var collide: bool = true
@export var lights_on: bool = true
@export var wrecked: bool = false

var driver_eye: Marker3D
var back_seat: Marker3D
var door_point: Marker3D
var body: Node3D  ## Everything visual (the rollover rotates this).

var _wheels: Array[Node3D] = []
var _wheel_r: float = 0.33
var _last_pos: Vector3


func _ready() -> void:
	collision_layer = 1 if collide else 0
	collision_mask = 0
	body = Node3D.new()
	body.name = "Body"
	add_child(body)
	var model: Node3D = VehicleModel.build(WRECKED_MODEL if wrecked else MODEL,
			{"body": body_color, "trim": trim_color}, BODY_LINES, INTERIOR_LINES, lights_on and not wrecked)
	if model != null:
		body.add_child(model)
		_wheels = VehicleModel.find_all(model, "Wheel_")
		if not _wheels.is_empty():
			_wheel_r = VehicleModel.wheel_radius(_wheels[0])
	driver_eye = _marker(model, "DriverEye", Vector3(-0.42, 1.28, 0.0))
	back_seat = _marker(model, "BackSeat", Vector3(0.42, 0.75, 0.85))
	door_point = _marker(model, "DoorPoint", Vector3(-1.5, 0.0, -0.1))
	if collide:
		var shape: CollisionShape3D = CollisionShape3D.new()
		var bs: BoxShape3D = BoxShape3D.new()
		bs.size = Vector3(1.9, 1.5, 4.4)
		shape.shape = bs
		shape.position.y = 0.75
		add_child(shape)
	_last_pos = global_position
	set_process(not wrecked and not _wheels.is_empty())


## Wheels roll with the distance travelled along the car's forward axis
## (world time: Surge slows them with everything else).
func _process(_delta: float) -> void:
	var moved: Vector3 = global_position - _last_pos
	_last_pos = global_position
	var forward: float = moved.dot(-global_basis.z)
	if absf(forward) < 1e-5 or absf(forward) > 20.0:
		return
	for w: Node3D in _wheels:
		w.rotation.x = wrapf(w.rotation.x - forward / _wheel_r, -PI, PI)


func _marker(model: Node3D, n: String, fallback: Vector3) -> Marker3D:
	var m: Marker3D = Marker3D.new()
	m.name = n
	m.position = fallback
	var src: Node3D = model.find_child(n, true, false) as Node3D if model != null else null
	if src != null and not wrecked:
		m.position = src.position
	body.add_child(m)
	return m
