class_name Casing
extends RigidBody3D
## Ejected shell casing: glows white, tumbles, despawns. World time.

@export var lifetime: float = 4.0

var _age: float = 0.0
var _tinked: bool = false


func _ready() -> void:
	collision_layer = 1 << 4  # layer 5: debris
	collision_mask = 1  # world only
	%Mesh.set_instance_shader_parameter("line_color", Color(1.0, 0.95, 0.85) * 1.5)
	contact_monitor = true
	max_contacts_reported = 1
	body_entered.connect(_on_body_entered)


## Shell tink on the first floor contact (World bus: slow and low in Surge).
func _on_body_entered(_body: Node) -> void:
	if _tinked:
		return
	_tinked = true
	Sfx.play_at("casing", global_position, -12.0, 0.15, 3.0)


func _process(delta: float) -> void:
	_age += delta
	if _age >= lifetime:
		queue_free()
