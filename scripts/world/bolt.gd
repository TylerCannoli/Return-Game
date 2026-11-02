class_name Bolt
extends Area3D
## Harmless glowing projectile for the Surge showcase. Moves in world time,
## so Surge slows it. Vanishes on hitting anything. See docs/specs/03-surge.md.

@export var speed: float = 16.0
@export var max_distance: float = 45.0
@export var color: Color = Color(1.0, 0.55, 0.9)
## Brightness boost over the shared line energy, so bolts outshine the scenery.
@export var glow_boost: float = 2.5

var _travelled: float = 0.0

@onready var _mesh: MeshInstance3D = %Mesh


func _ready() -> void:
	_mesh.set_instance_shader_parameter("line_color", color * glow_boost)
	body_entered.connect(_on_body_entered)


func _physics_process(delta: float) -> void:
	var step: float = speed * delta
	global_position += -global_basis.z * step
	_travelled += step
	if _travelled >= max_distance:
		queue_free()


func _on_body_entered(_body: Node3D) -> void:
	queue_free()
