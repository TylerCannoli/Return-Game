class_name ClubBeat
extends Node3D
## PRISM's light show (spec 23c): publishes the `beat` shader global (the dance floor,
## the LED wall), flashes the strobe, sweeps the laser fans and the moving heads,
## pulses the colour pools and the speaker cones, turns the mirror ball. Runs in world
## time (Surge freezes the club) but stays phase-locked to the music ClubSound plays,
## so the lights land on the audible beat. [method panic] brings the house lights up
## and calms the strobe, so enemies stay readable once the shooting starts.
## Children made by tools/gen_club.py: Strobe, StrobeTubes, Lasers (Fan markers with
## metadata/color), Heads (Head markers), Pools, House, LedWall, MirrorBall, Pulse.

const BPM: float = 124.0
const LASER_LEN: float = 13.0
const BEAMS_PER_FAN: int = 7

## Strobe: one flash every N beats (N doubles after the kick-off), energy, length in beats.
@export var strobe_every_beats: int = 2
@export var strobe_energy: float = 4.0
@export var strobe_flash_beats: float = 0.07
@export var laser_sweep_deg: float = 26.0
@export var house_energy: float = 0.55
## How hard the beat is pulled toward the song's position (1/s).
@export var lock_gain: float = 2.5

const LED_SHADER: String = """
shader_type spatial;
render_mode unshaded, cull_back, shadows_disabled;
global uniform float beat;
uniform vec3 col_a = vec3(0.69, 0.15, 1.0);
uniform vec3 col_b = vec3(1.0, 0.18, 0.6);
uniform vec3 col_c = vec3(0.3, 1.0, 0.42);
uniform float energy = 1.6;
uniform vec2 dots = vec2(176.0, 96.0);
float hash(float n) { return fract(sin(n * 91.345) * 43758.545); }
void fragment() {
	vec2 uv = UV;
	vec2 cell = floor(uv * dots);
	vec2 f = fract(uv * dots) - 0.5;
	float led = 1.0 - smoothstep(0.32, 0.45, length(f));
	float bar = floor(uv.x * 22.0);
	float pulse = pow(1.0 - fract(beat), 3.0);
	float h = 0.15 + 0.55 * hash(bar + floor(beat) * 7.0) * (0.5 + 0.5 * pulse);
	float bars = step(1.0 - uv.y, h);
	float sec = mod(floor(beat / 8.0), 3.0);
	vec2 c = uv - 0.5;
	c.x *= 1.8;
	float diamond = abs(fract((abs(c.x) + abs(c.y)) * 4.0 - beat * 0.5) - 0.5);
	float chev = step(diamond, 0.12);
	float pat = sec < 0.5 ? bars : (sec < 1.5 ? chev : max(bars * 0.6, chev));
	float t = fract(uv.x * 1.5 + beat * 0.125);
	vec3 col = t < 0.33 ? col_a : (t < 0.66 ? col_b : col_c);
	float frame = step(0.985, max(abs(c.x / 1.8) * 2.0, abs(c.y) * 2.0));
	ALBEDO = col * energy * led * (0.06 + pat * (0.55 + 0.45 * pulse)) + col_b * frame * energy;
}
"""

const BEAM_SHADER: String = """
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled;
instance uniform vec4 beam_color : source_color = vec4(1.0);
void fragment() {
	float along = 1.0 - UV.y;
	float rim = pow(abs(dot(NORMAL, VIEW)), 1.6);
	ALBEDO = beam_color.rgb * 0.12 * along * rim;
}
"""

var beat: float = 0.0
var panicked: bool = false
var _t: float = 0.0
var _sound: Node
var _fans: Array[Node3D] = []
var _heads: Array[Node3D] = []
var _pools: Array[OmniLight3D] = []
var _pool_energy: Array[float] = []
var _house: Array[OmniLight3D] = []
var _house_k: float = 0.0
var _ball: Node3D
var _strobe: OmniLight3D
var _tubes: Node3D


func _ready() -> void:
	add_to_group("dynamic")
	_sound = get_parent().get_node_or_null("ClubSound")
	_strobe = get_node_or_null("Strobe") as OmniLight3D
	_tubes = get_node_or_null("StrobeTubes") as Node3D
	var line_mat: Material = load("res://assets/materials/neon_line.tres")
	var beam_shader: Shader = Shader.new()
	beam_shader.code = BEAM_SHADER
	var lasers: Node = get_node_or_null("Lasers")
	if lasers != null:
		for m: Node in lasers.get_children():
			_fans.append(_build_fan(m as Node3D, line_mat))
	var heads: Node = get_node_or_null("Heads")
	if heads != null:
		for m: Node in heads.get_children():
			_heads.append(_build_head(m as Node3D, beam_shader))
	var pools: Node = get_node_or_null("Pools")
	if pools != null:
		for l: Node in pools.get_children():
			_pools.append(l as OmniLight3D)
			_pool_energy.append((l as OmniLight3D).light_energy)
	var house: Node = get_node_or_null("House")
	if house != null:
		for l: Node in house.get_children():
			_house.append(l as OmniLight3D)
			(l as OmniLight3D).visible = false
	_build_led_wall()
	_build_ball(line_mat)


## Moves [param b] toward the song's beat [param target] by the phase difference only
## (whole beats don't matter to the lights), at [param gain] per second. Static so the
## tests can check it.
static func lock_beat(b: float, target: float, dt: float, gain: float) -> float:
	var d: float = wrapf(target - b, -0.5, 0.5)
	return b + d * clampf(gain * dt, 0.0, 1.0)


## Strobe on/off at beat [param b] (a flash at the start of every [param every] beats).
static func strobe_on(b: float, every: int, flash: float) -> bool:
	return fposmod(b, float(maxi(every, 1))) < flash


## It kicked off: house lights up, the strobe slows down and dims.
func panic() -> void:
	panicked = true


func _process(delta: float) -> void:
	_t += delta
	beat += delta * BPM / 60.0
	if _sound != null and _sound.has_method("song_beat") and Engine.time_scale > 0.95:
		var target: float = _sound.call("song_beat")
		if target >= 0.0:
			beat = lock_beat(beat, target, delta, lock_gain)
	RenderingServer.global_shader_parameter_set(&"beat", beat)

	var every: int = strobe_every_beats * (2 if panicked else 1)
	var on: bool = strobe_on(beat, every, strobe_flash_beats)
	if _strobe != null:
		_strobe.visible = on  # a hidden light costs nothing (energy 0 would still be shaded)
		_strobe.light_energy = strobe_energy * (0.6 if panicked else 1.0)
	if _tubes != null:
		_tubes.visible = on

	var pulse: float = pow(1.0 - fposmod(beat, 1.0), 3.0)
	for i: int in _pools.size():
		var phase: float = fposmod(beat + i * 0.5, 4.0) / 4.0
		_pools[i].light_energy = _pool_energy[i] * (0.45 + 0.55 * pulse) * (0.7 + 0.3 * sin(phase * TAU))
	var pulse_root: Node = get_node_or_null("Pulse")
	if pulse_root != null:
		for c: Node in pulse_root.get_children():
			(c as Node3D).scale = Vector3.ONE * (1.0 + 0.2 * pulse)

	for i: int in _fans.size():
		var f: Node3D = _fans[i]
		var dir: float = 1.0 if i % 2 == 0 else -1.0
		f.rotation.y = deg_to_rad(laser_sweep_deg) * sin(_t * 0.8 + i * 1.7) * dir
		f.rotation.x = -deg_to_rad(38.0 + 10.0 * sin(_t * 0.5 + i))
		# Fans blink in phrases: on for 3 bars, off for 1, offset per fan.
		f.visible = fposmod(beat + i * 4.0, 16.0) < 12.0
	for i: int in _heads.size():
		var h: Node3D = _heads[i]
		h.rotation.x = -PI * 0.5 + deg_to_rad(22.0) * sin(_t * 0.7 + i * 1.3)
		h.rotation.z = deg_to_rad(28.0) * sin(_t * 0.45 + i * 2.1)

	_house_k = move_toward(_house_k, 1.0 if panicked else 0.0, delta * 0.6)
	for l: OmniLight3D in _house:
		l.visible = _house_k > 0.01
		l.light_energy = house_energy * _house_k
	if _ball != null:
		_ball.rotation.y += delta * 0.6


func _build_fan(at: Node3D, line_mat: Material) -> Node3D:
	var col: Color = at.get_meta("color", Color(0.3, 1, 0.4))
	var fan: Node3D = Node3D.new()
	fan.name = "Fan"
	at.add_child(fan)
	var mesh: BoxMesh = BoxMesh.new()
	mesh.size = Vector3(0.016, 0.016, LASER_LEN)
	for k: int in BEAMS_PER_FAN:
		var a: float = deg_to_rad(-36.0 + 72.0 * k / float(BEAMS_PER_FAN - 1))
		var b: MeshInstance3D = MeshInstance3D.new()
		b.mesh = mesh
		b.material_override = line_mat
		b.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		b.set_instance_shader_parameter(&"line_color", Color(col.r * 1.3, col.g * 1.3, col.b * 1.3))
		b.rotation.y = a
		b.position = Vector3(-sin(a), 0, -cos(a)) * LASER_LEN * 0.5
		fan.add_child(b)
	return fan


func _build_head(at: Node3D, shader: Shader) -> Node3D:
	var col: Color = at.get_meta("color", Color.WHITE)
	var pivot: Node3D = Node3D.new()
	pivot.name = "Pivot"
	at.add_child(pivot)
	var s: SpotLight3D = SpotLight3D.new()
	s.light_color = col
	s.light_energy = 3.0
	s.spot_range = 14.0
	s.spot_angle = 11.0
	s.spot_attenuation = 0.6
	s.shadow_enabled = false
	pivot.add_child(s)
	var cone: CylinderMesh = CylinderMesh.new()
	cone.top_radius = 0.08
	cone.bottom_radius = 1.8
	cone.height = 10.0
	cone.radial_segments = 12
	cone.rings = 1
	cone.cap_top = false
	cone.cap_bottom = false
	var beam: MeshInstance3D = MeshInstance3D.new()
	beam.mesh = cone
	beam.rotation.x = PI * 0.5
	beam.position.z = -5.0
	beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat: ShaderMaterial = ShaderMaterial.new()
	mat.shader = shader
	beam.material_override = mat
	beam.set_instance_shader_parameter(&"beam_color", col)
	pivot.add_child(beam)
	pivot.rotation.x = -PI * 0.5
	return pivot


func _build_led_wall() -> void:
	var at: Node3D = get_node_or_null("LedWall") as Node3D
	if at == null:
		return
	var q: QuadMesh = QuadMesh.new()
	q.size = Vector2(22.0, 12.0)
	var sh: Shader = Shader.new()
	sh.code = LED_SHADER
	var mat: ShaderMaterial = ShaderMaterial.new()
	mat.shader = sh
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = "Screen"
	mi.mesh = q
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.rotation.y = PI  # the quad faces +Z; the marker's front (-Z) faces the hall
	at.add_child(mi)
	var glow: OmniLight3D = OmniLight3D.new()
	glow.light_color = Color(0.8, 0.3, 1.0)
	glow.light_energy = 1.0
	glow.omni_range = 8.0
	glow.shadow_enabled = false
	glow.position = Vector3(0, -2.0, -3.0)
	at.add_child(glow)


func _build_ball(line_mat: Material) -> void:
	var at: Node3D = get_node_or_null("MirrorBall") as Node3D
	if at == null:
		return
	var sm: SphereMesh = SphereMesh.new()
	sm.radius = 0.6
	sm.height = 1.2
	sm.radial_segments = 10
	sm.rings = 6
	_ball = MeshInstance3D.new()
	(_ball as MeshInstance3D).mesh = sm
	(_ball as MeshInstance3D).material_override = line_mat
	(_ball as MeshInstance3D).set_instance_shader_parameter(&"line_color", Color(0.95, 0.9, 1.0))
	at.add_child(_ball)
