class_name CredDrops
extends Node
## Enemies drop cred where they die (spec 22). One per level that uses Progression.

@export var amount: Vector2i = Vector2i(15, 30)


func _ready() -> void:
	GameEvents.enemy_killed.connect(_on_killed)


func _on_killed(enemy: Node3D) -> void:
	if enemy == null or not is_instance_valid(enemy) or not enemy.is_inside_tree():
		return
	var chip: CredChip = CredChip.new()
	chip.amount = randi_range(amount.x, amount.y)
	var parent: Node = enemy.get_parent()
	parent.add_child.call_deferred(chip)
	var at: Vector3 = enemy.global_position
	chip.position = (parent as Node3D).to_local(at) if parent is Node3D else at
