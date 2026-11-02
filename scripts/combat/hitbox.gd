class_name Hitbox
extends Area3D
## Damage receiver region (layer 4 "hitboxes"). Forwards hits to the nearest
## ancestor that implements `take_hit(damage, point, direction, is_head) -> bool`.
## See docs/specs/04-weapons.md.

@export var damage_multiplier: float = 1.0
@export var is_head: bool = false

var _receiver: Node = null


func _ready() -> void:
	collision_layer = 1 << 3  # layer 4: hitboxes
	collision_mask = 0
	monitoring = false
	var n: Node = get_parent()
	while n != null and not n.has_method("take_hit"):
		n = n.get_parent()
	_receiver = n


## Applies a hit. Returns true if it killed the receiver.
func hit(damage: float, point: Vector3, direction: Vector3) -> bool:
	if _receiver == null:
		return false
	return _receiver.take_hit(damage * damage_multiplier, point, direction, is_head)
