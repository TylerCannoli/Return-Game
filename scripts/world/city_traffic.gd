class_name CityTraffic
extends Node3D
## Far-below city traffic for backdrops (the prologue's view from the 60 m executive
## level, spec 09): every car is a short glowing streak in one MultiMesh, moved along its
## lane entirely in the vertex shader from the `world_time` global (so it costs no CPU,
## and Surge slows it). Head-light lanes are warm white, tail-light lanes red, a few cars
## neon. Street lamps along both kerbs are a second, static MultiMesh. No collision.

## Road centrelines, one per entry: (x0, z0, x1, z1) in this node's space.
@export var roads: PackedVector4Array = PackedVector4Array()
## Lane offsets from the centreline (metres, + = right of the road direction). Lanes with
## a positive offset run x0 -> x1 (white heads toward the far end... red tails seen from
## behind), negative ones the other way.
@export var lane_offsets: PackedFloat32Array = PackedFloat32Array([-5.2, -1.8, 1.8, 5.2])
@export var cars_per_100m: float = 1.4
@export var speed: Vector2 = Vector2(12.0, 21.0)
@export var height: float = 0.35
@export var energy: float = 9.0
## Street lamps: spacing along each kerb (0 = none), offset from the centreline, height.
@export var lamp_spacing: float = 24.0
@export var lamp_offset: float = 9.6
@export var lamp_height: float = 6.0
@export var lamp_color: Color = Color(1.0, 0.62, 0.25)
@export var seed_value: int = 77

const SHADER_CODE: String = """
shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
global uniform float world_time;
uniform float energy = 4.0;
uniform vec3 head_color = vec3(1.0, 0.86, 0.62);
uniform vec3 tail_color = vec3(1.0, 0.08, 0.06);
uniform vec3 neon_a = vec3(0.1, 0.8, 1.0);
uniform vec3 neon_b = vec3(1.0, 0.15, 0.85);
varying float v_fade;
varying flat float v_kind;
void vertex() {
	float spd = INSTANCE_CUSTOM.x;
	float len = INSTANCE_CUSTOM.y;
	float d = fract(INSTANCE_CUSTOM.z + world_time * spd / len) * len;
	VERTEX.z -= d;
	v_fade = smoothstep(0.0, 30.0, d) * smoothstep(0.0, 30.0, len - d);
	v_kind = INSTANCE_CUSTOM.w;
}
void fragment() {
	vec3 c = v_kind < 0.5 ? head_color : (v_kind < 1.5 ? tail_color : (v_kind < 2.5 ? neon_a : neon_b));
	ALBEDO = c * energy * v_fade;
}
"""

var car_count: int = 0
var lamp_count: int = 0


func _ready() -> void:
	add_to_group("dynamic")
	if DisplayServer.get_name() == "headless":
		return
	_build_cars()
	_build_lamps()


func _bounds() -> AABB:
	var lo: Vector2 = Vector2(INF, INF)
	var hi: Vector2 = Vector2(-INF, -INF)
	for r: Vector4 in roads:
		lo = lo.min(Vector2(minf(r.x, r.z), minf(r.y, r.w)))
		hi = hi.max(Vector2(maxf(r.x, r.z), maxf(r.y, r.w)))
	var pad: float = 20.0
	return AABB(Vector3(lo.x - pad, -5.0, lo.y - pad), Vector3(hi.x - lo.x + 2 * pad, 30.0, hi.y - lo.y + 2 * pad))


func _build_cars() -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = seed_value
	var xforms: Array[Transform3D] = []
	var customs: Array[Color] = []
	for r: Vector4 in roads:
		var a: Vector3 = Vector3(r.x, height, r.y)
		var b: Vector3 = Vector3(r.z, height, r.w)
		var dir: Vector3 = (b - a).normalized()
		var right: Vector3 = dir.cross(Vector3.UP).normalized()
		var length: float = a.distance_to(b)
		for off: float in lane_offsets:
			var forward: bool = off > 0.0
			var start: Vector3 = (a if forward else b) + right * off
			var d: Vector3 = dir if forward else -dir
			# Local -Z runs along the lane (the shader moves vertices along -Z).
			var basis: Basis = Basis.looking_at(d, Vector3.UP)
			var n: int = maxi(1, int(length / 100.0 * cars_per_100m * rng.randf_range(0.7, 1.3)))
			var lane_speed: float = rng.randf_range(speed.x, speed.y)
			for i: int in n:
				var kind: float = 0.0 if forward else 1.0
				if rng.randf() < 0.07:
					kind = 2.0 if rng.randf() < 0.5 else 3.0
				xforms.append(Transform3D(basis, start))
				customs.append(Color(lane_speed * rng.randf_range(0.9, 1.1), length, rng.randf(), kind))
	car_count = xforms.size()
	if car_count == 0:
		return
	var mesh: BoxMesh = BoxMesh.new()
	mesh.size = Vector3(1.9, 0.5, 4.6)
	var mat: ShaderMaterial = ShaderMaterial.new()
	var sh: Shader = Shader.new()
	sh.code = SHADER_CODE
	mat.shader = sh
	mat.set_shader_parameter("energy", energy)
	mesh.material = mat
	var mm: MultiMesh = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.mesh = mesh
	mm.instance_count = car_count
	for i: int in car_count:
		mm.set_instance_transform(i, xforms[i])
		mm.set_instance_custom_data(i, customs[i])
	var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
	mmi.name = "Cars"
	mmi.multimesh = mm
	mmi.custom_aabb = _bounds()
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mmi)


func _build_lamps() -> void:
	if lamp_spacing <= 0.0:
		return
	var xforms: Array[Transform3D] = []
	for r: Vector4 in roads:
		var a: Vector3 = Vector3(r.x, lamp_height, r.y)
		var b: Vector3 = Vector3(r.z, lamp_height, r.w)
		var dir: Vector3 = (b - a).normalized()
		var right: Vector3 = dir.cross(Vector3.UP).normalized()
		var length: float = a.distance_to(b)
		var s: float = lamp_spacing * 0.5
		while s < length:
			for side: float in [-1.0, 1.0]:
				xforms.append(Transform3D(Basis.IDENTITY, a + dir * s + right * side * lamp_offset))
			s += lamp_spacing
	lamp_count = xforms.size()
	if lamp_count == 0:
		return
	var mesh: BoxMesh = BoxMesh.new()
	mesh.size = Vector3(1.0, 0.35, 1.0)
	var mat: StandardMaterial3D = StandardMaterial3D.new()
	mat.albedo_color = Color.BLACK
	mat.emission_enabled = true
	mat.emission = lamp_color
	mat.emission_energy_multiplier = 9.0
	mesh.material = mat
	var mm: MultiMesh = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = lamp_count
	for i: int in lamp_count:
		mm.set_instance_transform(i, xforms[i])
	var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
	mmi.name = "Lamps"
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mmi)
