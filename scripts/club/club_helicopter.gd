class_name ClubHelicopter
extends Node3D
## Garett's helicopter on PRISM's roof (spec 23c): the chase's "helicopter" VehicleProp in
## the Silva colours (ivory lines, the red strip), with its left cabin door slid open:
## the hull's faces are cut away there (a cutaway material on this one helicopter) so the
## cabin shows, lit, with Garett on the bench facing the door and a small yellow figure
## beside him (Rena, a placeholder: what happens to her is the user's call).
## The node sits on the helipad (top of the deck). States: PARKED (rotors idling) ->
## lift_off() -> LIFTING (up off the pad, then out past the roof edge, door toward the
## roof) -> HOVER (bobbing beyond the launch ramp, waiting for the jump) -> fly_away()
## -> AWAY. World time, so Surge slows it. door_point() is where Rhett lands.

enum State { PARKED, LIFTING, HOVER, AWAY }

const IVORY: Color = Color(1.0, 0.86, 0.78)
## The cabin origin sits this far above the pad (the skids are 1.55 m below it).
const PARK_HEIGHT: float = 1.6
## The open door in the helicopter's own space (left side, -X): box min / max.
const DOOR_MIN: Vector3 = Vector3(-1.3, -0.98, -1.45)
const DOOR_MAX: Vector3 = Vector3(-0.55, 0.88, 0.65)
## Where Rhett lands: on the cabin floor just inside the door.
const LAND_LOCAL: Vector3 = Vector3(-0.35, -0.98, -0.4)

## Hover point relative to this node (the pad), for the cabin origin minus PARK_HEIGHT.
@export var hover_offset: Vector3 = Vector3(28.6, -2.3, 0.0)
@export var lift_time: float = 7.0
@export var idle_rotor: float = 22.0
@export var flight_rotor: float = 34.0

const CUT_FACE: String = """
shader_type spatial;
render_mode cull_disabled;
uniform mat4 heli_inv;
uniform vec3 door_min;
uniform vec3 door_max;
varying vec3 wp;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec3 lp = (heli_inv * vec4(wp, 1.0)).xyz;
	if (all(greaterThan(lp, door_min)) && all(lessThan(lp, door_max))) { discard; }
	ALBEDO = vec3(0.012, 0.01, 0.018);
	ROUGHNESS = 0.35;
}
"""
const CUT_LINE: String = """
shader_type spatial;
render_mode unshaded, cull_disabled;
uniform mat4 heli_inv;
uniform vec3 door_min;
uniform vec3 door_max;
instance uniform vec4 line_color : source_color = vec4(1.0);
varying vec3 wp;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec3 lp = (heli_inv * vec4(wp, 1.0)).xyz;
	if (all(greaterThan(lp, door_min)) && all(lessThan(lp, door_max))) { discard; }
	ALBEDO = line_color.rgb * 2.2;
}
"""

var state: State = State.PARKED
var heli: VehicleProp
var garett: Dictionary = {}
var rena: Dictionary = {}
var _t: float = 0.0
var _from: Vector3
var _cut_mats: Array[ShaderMaterial] = []
var _spot: SpotLight3D
var _sound: AudioStreamPlayer3D
var _away_from: Vector3


func _ready() -> void:
	add_to_group("dynamic")
	heli = VehicleProp.create("helicopter", IVORY, 0.02)
	heli.add_to_group("dynamic")
	add_child(heli)
	heli.position = Vector3(0, PARK_HEIGHT, 0)
	_cut_door()
	_build_cabin()
	_build_door_panel()
	_build_spot()
	_sound = Sfx.play_loop_3d("rotor_loop", heli, -2.0, 16.0)
	_update_cut()


## Ground-to-hover: up off the pad, then out past the roof edge.
func lift_off() -> void:
	if state != State.PARKED:
		return
	state = State.LIFTING
	_t = 0.0
	_from = heli.global_position


## Straight to the hover point (a checkpoint reload on the roof).
func hover_now() -> void:
	state = State.HOVER
	_t = 0.0
	heli.global_position = hover_point()


func fly_away() -> void:
	state = State.AWAY
	_t = 0.0
	_away_from = heli.global_position


func is_hovering() -> bool:
	return state == State.HOVER


## The cabin origin's hover position (world).
func hover_point() -> Vector3:
	return global_position + hover_offset + Vector3(0, PARK_HEIGHT, 0)


## Where Rhett's feet land inside the cabin (world).
func door_point() -> Vector3:
	return heli.global_transform * LAND_LOCAL


## The middle of the open doorway (world): what the leap aims at.
func door_centre() -> Vector3:
	return heli.global_transform * ((DOOR_MIN + DOOR_MAX) * 0.5 + Vector3(0.3, 0, 0))


## Garett's face (world), for the landing's look.
func garett_face() -> Vector3:
	var head: Node3D = garett.get("Head") as Node3D
	if head != null and is_instance_valid(head):
		return head.global_position + Vector3(0.0, 0.1, 0.0)
	return heli.global_transform * Vector3(0.6, 0.3, -0.75)


## The cabin origin along the lift-off at progress [param k] (0 pad .. 1 hover): straight
## up for the first 40 %, then an eased slide out to the hover point.
static func lift_path(from: Vector3, to: Vector3, k: float) -> Vector3:
	var top: Vector3 = Vector3(from.x, maxf(from.y, to.y) + 4.0, from.z)
	if k < 0.4:
		var a: float = smoothstep(0.0, 1.0, k / 0.4)
		return from.lerp(top, a)
	var b: float = smoothstep(0.0, 1.0, (k - 0.4) / 0.6)
	var p: Vector3 = top.lerp(to, b)
	p.y = lerpf(top.y, to.y, b * b)
	return p


func _process(delta: float) -> void:
	_t += delta
	var rotor: float = idle_rotor
	match state:
		State.PARKED:
			heli.position = Vector3(0, PARK_HEIGHT, 0)
		State.LIFTING:
			rotor = flight_rotor
			var k: float = clampf(_t / lift_time, 0.0, 1.0)
			heli.global_position = lift_path(_from, hover_point(), k)
			heli.rotation = Vector3(0.0, 0.0, -0.12 * sin(k * PI))
			if k >= 1.0:
				state = State.HOVER
				_t = 0.0
		State.HOVER:
			rotor = flight_rotor
			heli.global_position = hover_point() + Vector3(sin(_t * 0.7) * 0.25, sin(_t * 1.3) * 0.3,
				sin(_t * 0.5) * 0.35)
			heli.rotation = Vector3(sin(_t * 0.9) * 0.02, sin(_t * 0.4) * 0.03, sin(_t * 1.1) * 0.03)
		State.AWAY:
			rotor = flight_rotor
			var a: float = clampf(_t / 9.0, 0.0, 1.0)
			heli.global_position = _away_from + Vector3(a * a * 120.0, a * 30.0, a * a * 60.0)
			heli.rotation = Vector3(-0.15 * a, -0.6 * a, 0.25 * sin(minf(a * 3.0, 1.0) * PI * 0.5))
	heli.spin_rotors(delta * rotor)
	if _spot != null:
		_spot.rotation = Vector3(deg_to_rad(-55.0 + 12.0 * sin(_t * 0.6)), deg_to_rad(80.0 + 25.0 * sin(_t * 0.37)), 0)
	if _sound != null:
		_sound.pitch_scale = clampf(Engine.time_scale, 0.3, 1.0) * (1.0 if state != State.PARKED else 0.85)
	_update_cut()


func _update_cut() -> void:
	var inv: Transform3D = heli.global_transform.affine_inverse()
	for m: ShaderMaterial in _cut_mats:
		m.set_shader_parameter(&"heli_inv", Projection(inv))


## Swaps this helicopter's hull faces and lines for cutaway copies that skip the doorway.
func _cut_door() -> void:
	var fs: Shader = Shader.new()
	fs.code = CUT_FACE
	var ls: Shader = Shader.new()
	ls.code = CUT_LINE
	var face_mat: ShaderMaterial = ShaderMaterial.new()
	face_mat.shader = fs
	var line_mat: ShaderMaterial = ShaderMaterial.new()
	line_mat.shader = ls
	for m: ShaderMaterial in [face_mat, line_mat]:
		m.set_shader_parameter(&"door_min", DOOR_MIN)
		m.set_shader_parameter(&"door_max", DOOR_MAX)
		_cut_mats.append(m)
	var body: MeshInstance3D = heli.part("Body") as MeshInstance3D
	if body == null:
		return
	body.material_override = face_mat
	var lines: MeshInstance3D = body.get_node_or_null("Lines") as MeshInstance3D
	if lines != null:
		lines.material_override = line_mat
	for n: String in ["Glow_Strip"]:
		var g: GeometryInstance3D = heli.part(n) as GeometryInstance3D
		if g != null:
			g.material_override = line_mat
			g.set_instance_shader_parameter(&"line_color", Color(1.0, 0.1, 0.15))


## The cabin behind the door: floor, bench, a warm light, Garett and the small figure.
func _build_cabin() -> void:
	var cabin: Node3D = Node3D.new()
	cabin.name = "Cabin"
	heli.add_child(cabin)
	_box(cabin, Vector3(0.0, -1.0, -0.4), Vector3(1.9, 0.04, 2.6), Color(0.35, 0.3, 0.4))
	_box(cabin, Vector3(0.62, -0.75, -0.4), Vector3(0.55, 0.45, 2.2), Color(0.6, 0.15, 0.2))
	_box(cabin, Vector3(0.88, -0.2, -0.4), Vector3(0.12, 0.7, 2.2), Color(0.6, 0.15, 0.2))
	_box(cabin, Vector3(0.0, 0.92, -0.4), Vector3(1.6, 0.03, 2.2), Color(0.2, 0.2, 0.25))
	_glow(cabin, Vector3(0.0, 0.9, -0.4), Vector3(0.9, 0.03, 0.12), Color(1.0, 0.75, 0.5))
	_glow(cabin, Vector3(-0.92, -0.97, -0.4), Vector3(0.04, 0.03, 2.0), Color(1.0, 0.2, 0.25))
	var light: OmniLight3D = OmniLight3D.new()
	light.light_color = Color(1.0, 0.78, 0.55)
	light.light_energy = 1.4
	light.omni_range = 3.4
	light.shadow_enabled = false
	light.position = Vector3(0.0, 0.6, -0.4)
	cabin.add_child(light)
	garett = _seat(cabin, Vector3(0.6, -0.53, -0.75), VehicleCrew.GARETT, ["Collar", "Tie", "Shades"], 1.0)
	rena = _seat(cabin, Vector3(0.6, -0.53, 0.1), Color(1.0, 0.9, 0.5), ["Bow"], 0.62)


## The sliding door panel, parked open along the hull behind the doorway.
func _build_door_panel() -> void:
	var p: Node3D = Node3D.new()
	p.name = "DoorPanel"
	heli.add_child(p)
	_box(p, Vector3(-1.08, -0.05, 1.45), Vector3(0.04, 1.7, 1.9), IVORY * 0.6)
	_glow(p, Vector3(-1.1, -0.05, 0.52), Vector3(0.03, 1.7, 0.03), Color(1.0, 0.1, 0.15))
	for y: float in [DOOR_MIN.y + 0.02, DOOR_MAX.y - 0.02]:
		_glow(p, Vector3(-1.04, y, (DOOR_MIN.z + DOOR_MAX.z) * 0.5), Vector3(0.04, 0.03, DOOR_MAX.z - DOOR_MIN.z),
			IVORY)
	for z: float in [DOOR_MIN.z, DOOR_MAX.z]:
		_glow(p, Vector3(-1.02, (DOOR_MIN.y + DOOR_MAX.y) * 0.5, z), Vector3(0.04, DOOR_MAX.y - DOOR_MIN.y, 0.03),
			IVORY)


func _build_spot() -> void:
	var at: Node3D = heli.part("Spot")
	if at == null:
		return
	_spot = SpotLight3D.new()
	_spot.light_color = Color(1.0, 0.96, 0.88)
	_spot.light_energy = 3.0
	_spot.spot_range = 40.0
	_spot.spot_angle = 10.0
	_spot.shadow_enabled = false
	at.add_child(_spot)


func _seat(parent: Node3D, pos: Vector3, color: Color, outfit: Array, scale_k: float) -> Dictionary:
	var root: Node3D = Node3D.new()
	root.position = pos
	root.rotation.y = PI * 0.5  # facing -X: out of the door
	parent.add_child(root)
	var p: Dictionary = NeonMannequin.build(root, color)
	for piece: String in outfit:
		if Outfit.has_piece(piece):
			Outfit.attach(p, piece, Outfit.accent_of(color), 0.6)
	var rig: NeonRig = NeonMannequin.rig_of(p)
	if rig != null:
		rig.body_scale = scale_k
		rig.set_base(&"sit", 0.0)
	if scale_k < 1.0:
		(p["Visual"] as Node3D).scale = Vector3.ONE * scale_k
	NeonMannequin.pose_sit(p, VehicleCrew.SEAT_PELVIS, &"sit_brace" if scale_k >= 1.0 else &"sit")
	p["Root"] = root
	return p


func _box(parent: Node3D, pos: Vector3, size: Vector3, color: Color) -> void:
	var bm: BoxMesh = BoxMesh.new()
	bm.size = size
	var n: Node3D = NeonParts.create(bm, color, 0.008)
	n.position = pos
	parent.add_child(n)


func _glow(parent: Node3D, pos: Vector3, size: Vector3, color: Color) -> void:
	var bm: BoxMesh = BoxMesh.new()
	bm.size = size
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.mesh = bm
	mi.material_override = NeonParts.LINE_MATERIAL
	mi.set_instance_shader_parameter(&"line_color", color)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = pos
	parent.add_child(mi)
