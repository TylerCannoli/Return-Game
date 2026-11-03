class_name AreaZone
extends Area3D
## Announces an area by name when the player walks in (HUD banner) and, if
## [member ambience] is set, switches the ambience bed while the player is inside.
## See docs/specs/18-sound-design.md.

@export var area_name: String = "Area"
@export var color: Color = Color.WHITE
## False = a silent zone (ambience only, no banner).
@export var show_banner: bool = true
## Ambience bed while inside ("" = leave the bed alone, "none" = silence).
@export var ambience: String = ""

var _inside: bool = false


func _ready() -> void:
	collision_layer = 0
	collision_mask = 1 << 1  # player
	monitorable = false
	body_entered.connect(func(body: Node3D) -> void:
		if body.is_in_group("player"):
			_inside = true
			if show_banner:
				GameEvents.area_entered.emit(area_name, color)
			if ambience != "":
				Ambience.push_zone(get_instance_id(), ambience, priority()))
	body_exited.connect(func(body: Node3D) -> void:
		if body.is_in_group("player"):
			_leave())


func _exit_tree() -> void:
	_leave()


## Smaller zones win over the ones they sit inside (negative volume).
func priority() -> float:
	var v: float = 0.0
	for c: Node in get_children():
		if c is CollisionShape3D and (c as CollisionShape3D).shape is BoxShape3D:
			var s: Vector3 = ((c as CollisionShape3D).shape as BoxShape3D).size
			v += s.x * s.y * s.z
	return -v


func _leave() -> void:
	if _inside and ambience != "" and is_instance_valid(Ambience):
		Ambience.pop_zone(get_instance_id())
	_inside = false
