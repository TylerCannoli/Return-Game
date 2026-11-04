class_name DripFx
extends GPUParticles3D
## A slow trickle of drops (AC units, ledges, gutters): the Alley lived-in pass.
## Runs on the scaled clock, so Surge slows it.

@export var rate: float = 3.0
@export var spread: float = 0.15


func _ready() -> void:
	add_to_group(&"dynamic")
	amount = maxi(2, int(rate * 1.2))
	lifetime = 1.2
	local_coords = false
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	visibility_aabb = AABB(Vector3(-1, -6, -1), Vector3(2, 7, 2))
	var pm: ParticleProcessMaterial = ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(spread, 0.0, spread * 0.3)
	pm.direction = Vector3.DOWN
	pm.spread = 0.0
	pm.initial_velocity_min = 0.0
	pm.initial_velocity_max = 0.2
	pm.gravity = Vector3(0, -9.8, 0)
	process_material = pm
	var quad: QuadMesh = QuadMesh.new()
	quad.size = Vector2(0.01, 0.07)
	var mat: StandardMaterial3D = StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y
	mat.albedo_color = Color(0.8, 0.88, 1.0, 0.35)
	quad.material = mat
	draw_pass_1 = quad
