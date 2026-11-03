class_name MaterialOverride
extends Node3D
## Applies [member material] to every MeshInstance3D below this node (e.g. an
## imported GLB with no materials, like the park terrain). Runs once on ready.

@export var material: Material


func _ready() -> void:
	if material == null:
		return
	for n: Node in find_children("*", "MeshInstance3D", true, false):
		var mi: MeshInstance3D = n
		mi.material_override = material
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
