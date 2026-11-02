class_name AreaZone
extends Area3D
## Announces an area by name when the player walks in (HUD banner).

@export var area_name: String = "Area"
@export var color: Color = Color.WHITE


func _ready() -> void:
	collision_layer = 0
	collision_mask = 1 << 1  # player
	monitorable = false
	body_entered.connect(func(body: Node3D) -> void:
		if body.is_in_group("player"):
			GameEvents.area_entered.emit(area_name, color))
