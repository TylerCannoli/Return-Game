class_name FireFx
extends Node3D
## Particle fire (a burning barrel) or a steam plume, built in code: soft glowing
## flame tongues, rising embers and a flickering OmniLight; or slow grey steam.
## Particles and the flicker run in world time, so they hang during Surge. Spec 21.

const SHADER: Shader = preload("res://shaders/fx_puff.gdshader")

@export_enum("fire", "steam") var kind: String = "fire"
@export var radius: float = 0.22
@export var light_energy: float = 2.2
@export var light_range: float = 9.0
@export var color: Color = Color(1.0, 0.45, 0.12)

var _light: OmniLight3D
var _t: float = 0.0


func _ready() -> void:
	add_to_group("dynamic")
	if kind == "fire":
		_build_fire()
	else:
		_build_steam()


func _process(delta: float) -> void:
	if _light == null:
		return
	_t += delta
	var n: float = 0.55 * sin(_t * 13.0) + 0.3 * sin(_t * 23.7 + 1.3) + 0.15 * sin(_t * 41.0 + 0.4)
	_light.light_energy = light_energy * (0.85 + 0.15 * n)
	_light.position = Vector3(0.04 * sin(_t * 9.0), 0.55 + 0.04 * n, 0.04 * cos(_t * 7.0))


func _particles(amount: int, life: float, mat: ParticleProcessMaterial, size: float,
		fx_energy: float, opacity: float = 1.0) -> GPUParticles3D:
	var p: GPUParticles3D = GPUParticles3D.new()
	p.amount = amount
	p.lifetime = life
	p.preprocess = life
	p.process_material = mat
	p.local_coords = false
	p.visibility_aabb = AABB(Vector3(-2, -0.5, -2), Vector3(4, 6, 4))
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var quad: QuadMesh = QuadMesh.new()
	quad.size = Vector2.ONE * size
	var sm: ShaderMaterial = ShaderMaterial.new()
	sm.shader = SHADER
	sm.set_shader_parameter("energy", fx_energy)
	sm.set_shader_parameter("opacity", opacity)
	sm.render_priority = 1
	quad.material = sm
	p.draw_pass_1 = quad
	add_child(p)
	return p


func _ramp(stops: Array) -> GradientTexture1D:
	var g: Gradient = Gradient.new()
	var offs: PackedFloat32Array = PackedFloat32Array()
	var cols: PackedColorArray = PackedColorArray()
	for s: Array in stops:
		offs.append(float(s[0]))
		cols.append(s[1])
	g.offsets = offs
	g.colors = cols
	var t: GradientTexture1D = GradientTexture1D.new()
	t.gradient = g
	t.use_hdr = true
	return t


func _build_fire() -> void:
	var flames: ParticleProcessMaterial = ParticleProcessMaterial.new()
	flames.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	flames.emission_sphere_radius = radius
	flames.direction = Vector3.UP
	flames.spread = 12.0
	flames.initial_velocity_min = 0.7
	flames.initial_velocity_max = 1.6
	flames.gravity = Vector3(0, 0.8, 0)
	flames.scale_min = 0.6
	flames.scale_max = 1.1
	var sc: CurveTexture = CurveTexture.new()
	var c: Curve = Curve.new()
	c.add_point(Vector2(0.0, 0.7))
	c.add_point(Vector2(0.25, 1.0))
	c.add_point(Vector2(1.0, 0.1))
	sc.curve = c
	flames.scale_curve = sc
	flames.color_ramp = _ramp([
		[0.0, Color(1.6, 1.2, 0.5, 0.0)], [0.12, Color(1.5, 0.9, 0.3, 0.85)],
		[0.5, Color(1.2, 0.35, 0.08, 0.6)], [1.0, Color(0.4, 0.05, 0.02, 0.0)]])
	var f: GPUParticles3D = _particles(64, 0.8, flames, 0.6, 2.7, 1.0)
	f.position.y = 0.05
	var embers: ParticleProcessMaterial = ParticleProcessMaterial.new()
	embers.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	embers.emission_sphere_radius = radius * 0.8
	embers.direction = Vector3.UP
	embers.spread = 25.0
	embers.initial_velocity_min = 1.2
	embers.initial_velocity_max = 2.6
	embers.gravity = Vector3(0, 0.3, 0)
	embers.turbulence_enabled = true
	embers.turbulence_noise_strength = 0.6
	embers.turbulence_noise_scale = 1.5
	embers.color_ramp = _ramp([[0.0, Color(2.0, 1.1, 0.4, 1.0)], [0.7, Color(1.4, 0.4, 0.1, 0.8)], [1.0, Color(0.6, 0.1, 0.0, 0.0)]])
	_particles(18, 2.2, embers, 0.035, 3.0)
	_light = OmniLight3D.new()
	_light.light_color = color
	_light.light_energy = light_energy
	_light.omni_range = light_range
	_light.omni_attenuation = 1.4
	_light.shadow_enabled = false
	add_child(_light)


func _build_steam() -> void:
	var m: ParticleProcessMaterial = ParticleProcessMaterial.new()
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	m.emission_box_extents = Vector3(radius, 0.02, radius)
	m.direction = Vector3.UP
	m.spread = 10.0
	m.initial_velocity_min = 0.5
	m.initial_velocity_max = 0.9
	m.gravity = Vector3(0.15, 0.25, 0)
	m.damping_min = 0.1
	m.damping_max = 0.3
	m.scale_min = 0.8
	m.scale_max = 1.4
	var sc: CurveTexture = CurveTexture.new()
	var c: Curve = Curve.new()
	c.add_point(Vector2(0.0, 0.3))
	c.add_point(Vector2(1.0, 1.0))
	sc.curve = c
	m.scale_curve = sc
	m.color_ramp = _ramp([[0.0, Color(0.6, 0.65, 0.8, 0.0)], [0.2, Color(0.55, 0.6, 0.75, 0.22)],
		[1.0, Color(0.4, 0.42, 0.55, 0.0)]])
	_particles(28, 3.2, m, 1.1, 0.55, 0.7)
