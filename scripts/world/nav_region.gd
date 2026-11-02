class_name NavRegion
extends NavigationRegion3D
## Bakes the navigation mesh at startup from static colliders in the
## "navigation_source" group (deferred so NeonBoxes have built their shapes).

signal baked


func _ready() -> void:
	bake_finished.connect(func() -> void: baked.emit())
	_bake.call_deferred()


func _bake() -> void:
	bake_navigation_mesh(false)
