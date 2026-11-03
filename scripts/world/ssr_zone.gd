class_name SsrZone
extends Node
## Turns screen-space reflections on only while the active camera is inside [member region]
## (an X/Z rectangle in world metres). SSR costs about 1 ms at 1080p: the chase can afford it in
## the downtown canyon but not in the dense shanty town (docs/rendering.md). Outside the region
## the floors still reflect the sky / ambient, so the switch reads as the street getting wetter.

@export var region: Rect2 = Rect2()

var _env: Environment


func _process(_delta: float) -> void:
	if _env == null:
		# Work on a private copy: the .tres is cached and shared with later scenes.
		var found: Array[Node] = get_tree().root.find_children("*", "WorldEnvironment", true, false)
		if found.is_empty() or (found[0] as WorldEnvironment).environment == null:
			return
		var we: WorldEnvironment = found[0] as WorldEnvironment
		_env = we.environment.duplicate() as Environment
		we.environment = _env
	var cam: Camera3D = get_viewport().get_camera_3d()
	if cam == null:
		return
	var p: Vector3 = cam.global_position
	var inside: bool = region.has_point(Vector2(p.x, p.z))
	if inside != _env.ssr_enabled:
		_env.ssr_enabled = inside
