class_name SeatedCamera
extends Camera3D
## First-person camera locked to a seat marker (driver's eye) with limited
## mouse look and a shake offset. Follows the marker's full transform, so it
## tumbles with the car in the rollover.

@export var mouse_sensitivity: float = 0.0022
@export var yaw_limit_deg: float = 110.0
@export var pitch_limit_deg: float = 55.0

var anchor: Node3D
var shake: float = 0.0
var _yaw: float = 0.0
var _pitch: float = 0.0


func _ready() -> void:
	current = true
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var m: InputEventMouseMotion = event
		_yaw = clampf(_yaw - m.relative.x * mouse_sensitivity, -deg_to_rad(yaw_limit_deg), deg_to_rad(yaw_limit_deg))
		_pitch = clampf(_pitch - m.relative.y * mouse_sensitivity, -deg_to_rad(pitch_limit_deg), deg_to_rad(pitch_limit_deg))
	elif event.is_action_pressed("ui_cancel"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event is InputEventMouseButton and event.pressed:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


## Turns the head to look at a world point (used to aim beats); mouse can override after.
func look_toward(world_point: Vector3, weight: float) -> void:
	if anchor == null:
		return
	var local: Vector3 = anchor.global_transform.affine_inverse() * world_point
	var yaw: float = atan2(-local.x, -local.z)
	var pitch: float = atan2(local.y, Vector2(local.x, local.z).length())
	_yaw = lerp_angle(_yaw, yaw, weight)
	_pitch = lerpf(_pitch, pitch, weight)


func _process(delta: float) -> void:
	if anchor == null:
		return
	var basis: Basis = anchor.global_basis * Basis.from_euler(Vector3(_pitch, _yaw, 0.0))
	var offset: Vector3 = Vector3(randf_range(-1, 1), randf_range(-1, 1), 0.0) * shake * 0.05
	global_transform = Transform3D(basis, anchor.global_position + basis * offset)
	shake = maxf(shake - delta / maxf(Engine.time_scale, 0.05) * 1.5, 0.0)
