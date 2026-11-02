@tool
class_name NeonBox
extends StaticBody3D
## Blockout building block: dark box, glowing feature edges, matching collision.
## Origin is at the base centre, so place it on the floor at y = 0.
## See docs/specs/01-neon-look.md.

const LINE_MATERIAL: Material = preload("res://assets/materials/neon_line.tres")
const FACE_MATERIAL: Material = preload("res://assets/materials/neon_face.tres")
const INTERNAL_PREFIX: String = "_NeonBox"

@export var size: Vector3 = Vector3.ONE:
	set(value):
		size = value.max(Vector3.ONE * 0.01)
		_rebuild()
@export var line_color: Color = Color(1.0, 0.2, 0.9):
	set(value):
		line_color = value
		_apply_color()
@export_range(0.005, 0.2, 0.005, "suffix:m") var line_thickness: float = 0.03:
	set(value):
		line_thickness = value
		_rebuild()
## Whole box glows in [member line_color] (lanterns, signs).
@export var solid_glow: bool = false:
	set(value):
		solid_glow = value
		_rebuild()
## Faint panel lines on the faces (0 = off). Use on buildings and walls.
@export_range(0.0, 1.0, 0.05) var panel_lines: float = 0.0:
	set(value):
		panel_lines = value
		_apply_color()
@export var collide: bool = true:
	set(value):
		collide = value
		_rebuild()

var _faces: MeshInstance3D
var _lines: MeshInstance3D
var _shape: CollisionShape3D


func _ready() -> void:
	_rebuild()


func _rebuild() -> void:
	if not is_node_ready():
		return
	_clear_internal()

	var box: BoxMesh = BoxMesh.new()
	box.size = size
	var offset: Vector3 = Vector3(0.0, size.y * 0.5, 0.0)

	_faces = MeshInstance3D.new()
	_faces.name = INTERNAL_PREFIX + "Faces"
	_faces.mesh = box
	_faces.position = offset
	_faces.material_override = LINE_MATERIAL if solid_glow else FACE_MATERIAL
	add_child(_faces, false, Node.INTERNAL_MODE_FRONT)

	_lines = MeshInstance3D.new()
	_lines.name = INTERNAL_PREFIX + "Lines"
	_lines.mesh = EdgeLineBuilder.build_for_mesh(box, line_thickness)
	_lines.position = offset
	_lines.material_override = LINE_MATERIAL
	_lines.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_lines, false, Node.INTERNAL_MODE_FRONT)

	if collide:
		var shape: BoxShape3D = BoxShape3D.new()
		shape.size = size
		_shape = CollisionShape3D.new()
		_shape.name = INTERNAL_PREFIX + "Shape"
		_shape.shape = shape
		_shape.position = offset
		add_child(_shape, false, Node.INTERNAL_MODE_FRONT)

	_apply_color()


## Visual mesh instances (null before ready). Used by StaticBatcher.
func get_faces_instance() -> MeshInstance3D:
	return _faces


func get_lines_instance() -> MeshInstance3D:
	return _lines


## Hides/shows this box's own visuals (collision is unaffected).
func set_visuals_visible(value: bool) -> void:
	if _faces != null:
		_faces.visible = value
	if _lines != null:
		_lines.visible = value


func _apply_color() -> void:
	if _lines != null:
		_lines.set_instance_shader_parameter("line_color", line_color)
	if _faces != null:
		_faces.set_instance_shader_parameter("line_color", line_color)
		if not solid_glow:
			_faces.set_instance_shader_parameter("panel_strength", panel_lines)


func _clear_internal() -> void:
	for child: Node in get_children(true):
		if child.name.begins_with(INTERNAL_PREFIX):
			remove_child(child)
			child.queue_free()
	_faces = null
	_lines = null
	_shape = null
