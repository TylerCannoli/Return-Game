class_name CitySkyDome
extends MeshInstance3D
## A big inverted sphere that follows the camera and shows the procedural night sky
## (city_dome.gdshader). Used by ReadabilityGrade instead of a Sky resource, whose
## radiance pass re-rendered every frame because the clouds move.

@export var radius: float = 450.0
@export var haze_color: Color = Color(0.32, 0.12, 0.42)


func _ready() -> void:
	add_to_group(&"dynamic")
	var sphere: SphereMesh = SphereMesh.new()
	sphere.radius = radius
	sphere.height = radius * 2.0
	sphere.radial_segments = 32
	sphere.rings = 16
	mesh = sphere
	var mat: ShaderMaterial = ShaderMaterial.new()
	mat.shader = load("res://shaders/city_dome.gdshader")
	mat.set_shader_parameter(&"haze_color", haze_color)
	material_override = mat
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	extra_cull_margin = radius
	ignore_occlusion_culling = true


func _process(_delta: float) -> void:
	var cam: Camera3D = get_viewport().get_camera_3d()
	if cam != null:
		global_position = cam.global_position
