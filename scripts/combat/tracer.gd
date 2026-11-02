class_name Tracer
extends MeshInstance3D
## Glowing shot streak that fades in world time (lingers during Surge).
## See docs/specs/04-weapons.md.

@export var lifetime: float = 0.1
@export var thickness: float = 0.007

var _color: Color = Color.WHITE
var _age: float = 0.0


func setup(from: Vector3, to: Vector3, color: Color) -> void:
	_color = color
	var length: float = from.distance_to(to)
	if length < 0.01:
		queue_free()
		return
	global_position = (from + to) * 0.5
	look_at(to, Vector3.UP if absf((to - from).normalized().y) < 0.99 else Vector3.RIGHT)
	scale = Vector3(thickness, thickness, length)
	set_instance_shader_parameter("line_color", _color * 1.3)


func _process(delta: float) -> void:
	_age += delta
	var fade: float = 1.0 - _age / lifetime
	if fade <= 0.0:
		queue_free()
		return
	set_instance_shader_parameter("line_color", _color * 1.3 * fade)
