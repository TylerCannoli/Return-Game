class_name Spinner
extends Node3D
## Rotates continuously in world time (so Surge slows it). Put props under it.

@export var degrees_per_second: Vector3 = Vector3(20.0, 90.0, 0.0)
@export var bob_height: float = 0.25
@export var bob_speed: float = 1.5

var _time: float = 0.0
var _base_y: float = 0.0


func _ready() -> void:
	_base_y = position.y
	_time = randf() * TAU


func _process(delta: float) -> void:
	_time += delta
	rotation += degrees_per_second * (PI / 180.0) * delta
	position.y = _base_y + sin(_time * bob_speed) * bob_height
