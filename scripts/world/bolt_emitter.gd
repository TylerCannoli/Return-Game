class_name BoltEmitter
extends Node3D
## Fires harmless bolts along its -Z axis with random spread, in world time.
## Surge showcase until real enemies exist (W2). See docs/specs/03-surge.md.

const BOLT_SCENE: PackedScene = preload("res://scenes/world/bolt.tscn")

@export var interval: float = 0.35
@export var spread_deg: float = 7.0
@export var height_range: Vector2 = Vector2(0.9, 2.2)
@export var width: float = 6.0
@export var colors: Array[Color] = [Color(1.0, 0.45, 0.9), Color(0.5, 0.85, 1.0), Color(0.8, 0.6, 1.0)]

var _timer: float = 0.0


func _physics_process(delta: float) -> void:
	_timer -= delta
	if _timer <= 0.0:
		_timer += interval
		_fire()


func _fire() -> void:
	var bolt: Bolt = BOLT_SCENE.instantiate()
	bolt.color = colors[randi() % colors.size()]
	var local_offset: Vector3 = Vector3(
		randf_range(-width * 0.5, width * 0.5),
		randf_range(height_range.x, height_range.y),
		0.0)
	var yaw: float = deg_to_rad(randf_range(-spread_deg, spread_deg))
	var pitch: float = deg_to_rad(randf_range(-spread_deg, spread_deg) * 0.3)
	var aim: Basis = global_basis * Basis.from_euler(Vector3(pitch, yaw, 0.0))
	get_parent().add_child(bolt)
	bolt.global_transform = Transform3D(aim, global_transform * local_offset)
