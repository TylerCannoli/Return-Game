class_name Casing
extends RigidBody3D
## Ejected shell casing: glows white, tumbles, despawns. World time.

@export var lifetime: float = 4.0

var _age: float = 0.0


func _ready() -> void:
	collision_layer = 1 << 4  # layer 5: debris
	collision_mask = 1  # world only
	%Mesh.set_instance_shader_parameter("line_color", Color(1.0, 0.95, 0.85) * 1.5)


func _process(delta: float) -> void:
	_age += delta
	if _age >= lifetime:
		queue_free()
