class_name EnemyBullet
extends Area3D
## Enemy tracer bullet: visible, dodgeable, slowed by Surge (world time).
## Damages anything with take_damage(amount, from_position). See docs/specs/05-enemies.md.

@export var max_distance: float = 60.0
@export var glow_boost: float = 1.4

var _velocity: Vector3 = Vector3.ZERO
var _damage: float = 10.0
var _travelled: float = 0.0
var _origin: Vector3 = Vector3.ZERO


func _ready() -> void:
	collision_layer = 0
	collision_mask = (1 << 0) | (1 << 1)  # world + player
	monitorable = false
	body_entered.connect(_on_body_entered)


func launch(from: Vector3, direction: Vector3, speed: float, damage: float, color: Color) -> void:
	_origin = from
	_damage = damage
	_velocity = direction.normalized() * speed
	global_position = from
	look_at(from + direction, Vector3.UP if absf(direction.normalized().y) < 0.99 else Vector3.RIGHT)
	%Mesh.set_instance_shader_parameter("line_color", color.lerp(Color.WHITE, 0.25) * glow_boost)


func _physics_process(delta: float) -> void:
	var step: Vector3 = _velocity * delta
	global_position += step
	_travelled += step.length()
	if _travelled >= max_distance:
		queue_free()


func _on_body_entered(body: Node3D) -> void:
	if body.has_method("take_damage"):
		body.take_damage(_damage, _origin)
	queue_free()
