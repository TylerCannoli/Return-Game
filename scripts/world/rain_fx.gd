class_name RainFx
extends Node3D
## Light rain around the camera (readability grade test, docs/rendering.md section 4).
## GPU streaks aligned to their velocity, stopped by roofs and awnings through a
## heightfield that follows the camera, with tiny splashes where they land. Particles
## run on the scaled clock, so Surge slows the rain to hanging threads.
## Also sets the `rain_ripples` global so wet floors (neon_paving) show ripple rings.

@export var amount: int = 2200
@export var area: Vector2 = Vector2(36, 36)
@export var height: float = 14.0
@export var fall_speed: float = 16.0
@export var wind: Vector3 = Vector3(0.8, 0, 0.3)
@export var streak_length: float = 0.55
@export var color: Color = Color(0.75, 0.82, 1.0, 0.22)
@export_range(0.0, 1.0) var ripples: float = 1.0

var _rain: GPUParticles3D
var _splash: GPUParticles3D
var _field: GPUParticlesCollisionHeightField3D


func _ready() -> void:
	add_to_group(&"dynamic")
	_splash = _make_splash()
	add_child(_splash)
	_rain = _make_rain()
	add_child(_rain)
	_rain.sub_emitter = _rain.get_path_to(_splash)
	_field = GPUParticlesCollisionHeightField3D.new()
	_field.size = Vector3(area.x + 8.0, height + 30.0, area.y + 8.0)
	_field.resolution = GPUParticlesCollisionHeightField3D.RESOLUTION_256
	_field.follow_camera_enabled = true
	_field.update_mode = GPUParticlesCollisionHeightField3D.UPDATE_MODE_WHEN_MOVED
	add_child(_field)
	RenderingServer.global_shader_parameter_set(&"rain_ripples", ripples)


func _exit_tree() -> void:
	RenderingServer.global_shader_parameter_set(&"rain_ripples", 0.0)


func _process(_delta: float) -> void:
	var cam: Camera3D = get_viewport().get_camera_3d()
	if cam == null:
		return
	var p: Vector3 = cam.global_position
	# Emitter box sits above the camera; drops are simulated in world space.
	_rain.global_position = Vector3(p.x, p.y + height * 0.5, p.z)


func _make_rain() -> GPUParticles3D:
	var gp: GPUParticles3D = GPUParticles3D.new()
	gp.amount = amount
	gp.lifetime = (height + 6.0) / fall_speed
	gp.preprocess = gp.lifetime
	gp.local_coords = false
	gp.visibility_aabb = AABB(Vector3(-area.x, -height - 10.0, -area.y), Vector3(area.x * 2.0, height * 2.0 + 10.0, area.y * 2.0))
	gp.transform_align = GPUParticles3D.TRANSFORM_ALIGN_Z_BILLBOARD_Y_TO_VELOCITY
	gp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	gp.collision_base_size = 0.02
	var pm: ParticleProcessMaterial = ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(area.x * 0.5, height * 0.5, area.y * 0.5)
	pm.direction = Vector3(wind.x, -fall_speed, wind.z).normalized()
	pm.spread = 2.0
	pm.initial_velocity_min = fall_speed * 0.9
	pm.initial_velocity_max = fall_speed * 1.1
	pm.gravity = Vector3.ZERO
	pm.collision_mode = ParticleProcessMaterial.COLLISION_HIDE_ON_CONTACT
	pm.sub_emitter_mode = ParticleProcessMaterial.SUB_EMITTER_AT_COLLISION
	pm.sub_emitter_amount_at_collision = 1
	gp.process_material = pm
	var quad: QuadMesh = QuadMesh.new()
	quad.size = Vector2(0.008, streak_length)
	var mat: StandardMaterial3D = StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.albedo_color = color
	mat.disable_receive_shadows = true
	# Drops right in front of the lens read as fat bars: fade them in from 1.5 to 5 m.
	mat.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_ALPHA
	mat.distance_fade_min_distance = 1.5
	mat.distance_fade_max_distance = 5.0
	quad.material = mat
	gp.draw_pass_1 = quad
	return gp


func _make_splash() -> GPUParticles3D:
	var gp: GPUParticles3D = GPUParticles3D.new()
	gp.amount = amount / 4
	gp.lifetime = 0.25
	gp.local_coords = false
	gp.emitting = false
	gp.visibility_aabb = AABB(Vector3(-area.x, -height - 30.0, -area.y), Vector3(area.x * 2.0, height * 3.0 + 30.0, area.y * 2.0))
	gp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var pm: ParticleProcessMaterial = ParticleProcessMaterial.new()
	pm.direction = Vector3.UP
	pm.spread = 55.0
	pm.initial_velocity_min = 0.6
	pm.initial_velocity_max = 1.4
	pm.gravity = Vector3(0, -9.8, 0)
	pm.scale_min = 0.6
	pm.scale_max = 1.0
	gp.process_material = pm
	var quad: QuadMesh = QuadMesh.new()
	quad.size = Vector2(0.025, 0.025)
	var mat: StandardMaterial3D = StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.albedo_color = Color(color.r, color.g, color.b, color.a * 1.4)
	quad.material = mat
	gp.draw_pass_1 = quad
	return gp
