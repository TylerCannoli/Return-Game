class_name Grenade
extends RigidBody3D
## Thrown frag grenade: a small neon hex canister that bounces (RigidBody, world
## time, so it crawls during Surge), blinks faster as its fuse runs down, then
## explodes (Explosion.spawn + Explosion.apply_blast). See docs/specs/19-arsenal.md.

const LINE: Material = preload("res://assets/materials/neon_line.tres")
const FACE: Material = preload("res://assets/materials/neon_face.tres")

@export var fuse: float = 1.6
@export var blast_radius: float = 6.5
@export var max_damage: float = 160.0
@export var inner_radius: float = 1.5
@export var player_factor: float = 0.35
@export var body_color: Color = Color(0.85, 0.9, 1.0)

var _age: float = 0.0
var _exploded: bool = false
var _band: MeshInstance3D
var _last_bounce: float = -1.0

static var _body_mesh: CylinderMesh = null
static var _body_lines: ArrayMesh = null
static var _band_mesh: CylinderMesh = null


## Spawns a grenade under [param parent] at [param pos] flying at [param vel] (world m/s).
static func throw(parent: Node, pos: Vector3, vel: Vector3) -> Grenade:
	var g: Grenade = Grenade.new()
	parent.add_child(g)
	g.global_position = pos
	g.linear_velocity = vel
	g.angular_velocity = Vector3(randf_range(-12, 12), randf_range(-6, 6), randf_range(-12, 12))
	return g


func _ready() -> void:
	add_to_group("dynamic")
	collision_layer = 1 << 4  # debris
	collision_mask = (1 << 0) | (1 << 2)  # world + enemies
	mass = 0.4
	continuous_cd = true
	contact_monitor = true
	max_contacts_reported = 2
	var pm: PhysicsMaterial = PhysicsMaterial.new()
	pm.bounce = 0.38
	pm.friction = 0.7
	physics_material_override = pm
	angular_damp = 1.5
	var shape: CollisionShape3D = CollisionShape3D.new()
	var sphere: SphereShape3D = SphereShape3D.new()
	sphere.radius = 0.055
	shape.shape = sphere
	add_child(shape)
	if _body_mesh == null:
		_body_mesh = CylinderMesh.new()
		_body_mesh.top_radius = 0.045
		_body_mesh.bottom_radius = 0.045
		_body_mesh.height = 0.1
		_body_mesh.radial_segments = 6
		_body_mesh.rings = 1
		_body_lines = EdgeLineBuilder.build_for_mesh(_body_mesh, 0.005, 30.0)
		_band_mesh = CylinderMesh.new()
		_band_mesh.top_radius = 0.048
		_band_mesh.bottom_radius = 0.048
		_band_mesh.height = 0.014
		_band_mesh.radial_segments = 6
		_band_mesh.rings = 1
	var vis: Node3D = NeonParts.create_from(_body_mesh, _body_lines, body_color, FACE, LINE)
	add_child(vis)
	_band = MeshInstance3D.new()
	_band.mesh = _band_mesh
	_band.material_override = LINE
	_band.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_band)
	body_entered.connect(_on_body_entered)


func _physics_process(delta: float) -> void:
	_age += delta
	if _age >= fuse:
		explode()


func _process(_delta: float) -> void:
	# Blink faster as the fuse runs down (world time).
	var left: float = maxf(fuse - _age, 0.0)
	var rate: float = lerpf(14.0, 3.0, clampf(left / fuse, 0.0, 1.0))
	var on: bool = fmod(_age * rate, 1.0) < 0.5
	_band.set_instance_shader_parameter("line_color", Color(1.0, 0.35, 0.3) * (3.0 if on else 0.6))


func explode() -> void:
	if _exploded:
		return
	_exploded = true
	var pos: Vector3 = global_position
	var parent: Node = get_parent()
	Explosion.spawn(parent, pos, blast_radius)
	Explosion.apply_blast(self, pos, blast_radius, max_damage, inner_radius, player_factor)
	get_tree().call_group("arsenal", "add_shake_at", pos, 1.0)
	queue_free()


func has_exploded() -> bool:
	return _exploded


func _on_body_entered(_body: Node) -> void:
	if _age - _last_bounce < 0.12 or linear_velocity.length() < 1.2:
		return
	_last_bounce = _age
	Sfx.play_at("grenade_bounce", global_position, -6.0, 0.1, 4.0)
