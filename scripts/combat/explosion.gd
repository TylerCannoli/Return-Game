class_name Explosion
extends Node3D
## Neon grenade explosion: flash core, expanding wire-globe shockwaves, ground
## rings racing out, a starburst of spikes, shards and embers, a light pulse and a
## glowing floor. Everything runs in world time (so Surge turns it into a slow
## bloom). Colour cycles red -> magenta -> green -> blue -> orange per explosion.
## apply_blast() does the radial damage. See docs/specs/19-arsenal.md.

const LINE: Material = preload("res://assets/materials/neon_line.tres")
const GLOW_SHADER: Shader = preload("res://shaders/explosion_glow.gdshader")
const PALETTE: Array[Color] = [
	Color(1.0, 0.14, 0.2),  # red
	Color(1.0, 0.2, 0.85),  # magenta
	Color(0.25, 1.0, 0.4),  # green
	Color(0.25, 0.5, 1.0),  # blue
	Color(1.0, 0.55, 0.12),  # orange
]
const HITBOX_MASK: int = 1 << 3
const WORLD_MASK: int = 1
const LIFETIME: float = 2.6

## Index of the next palette colour (advances once per explosion).
static var color_index: int = 0
static var _globe: ArrayMesh = null
static var _ring: ArrayMesh = null
static var _spikes: ArrayMesh = null
static var _core: SphereMesh = null

@export var radius: float = 6.5
var color: Color = Color.WHITE

var _age: float = 0.0
var _floor_y: float = 0.0
var _core_mi: MeshInstance3D
var _shells: Array[MeshInstance3D] = []
var _rings: Array[MeshInstance3D] = []
var _scorch: MeshInstance3D
var _spike_mi: MeshInstance3D
var _light: OmniLight3D
var _glow: MeshInstance3D
var _glow_mat: ShaderMaterial


## The next colour of the cycle (advances the counter).
static func next_color() -> Color:
	var c: Color = PALETTE[color_index % PALETTE.size()]
	color_index = (color_index + 1) % PALETTE.size()
	return c


## Damage factor 0..1 at [param dist] from the centre: 1 inside [param inner], then
## linear to 0 at [param r].
static func damage_falloff(dist: float, r: float, inner: float) -> float:
	if dist <= inner:
		return 1.0
	return clampf(1.0 - (dist - inner) / maxf(r - inner, 0.001), 0.0, 1.0)


## Spawns the visual (and sound) under [param parent] at [param pos]. A colour with
## alpha 0 (the default) takes the next colour of the cycle.
static func spawn(parent: Node, pos: Vector3, blast_radius: float = 6.5,
		col: Color = Color(0, 0, 0, 0)) -> Explosion:
	var e: Explosion = Explosion.new()
	e.radius = blast_radius
	e.color = next_color() if col.a <= 0.0 else col
	parent.add_child(e)
	e.global_position = pos
	return e


## Radial damage at [param center]. Each Hitbox receiver within [param r] takes one
## take_hit(dmg, point, dir, false) with linear falloff (world geometry blocks it),
## every intact ArmorPiece in range breaks, CharacterBody enemies get shoved, rigid
## bodies get an impulse, and the player takes [param player_factor] of the damage.
## Returns {"hit": receivers hit, "killed": kills, "damage": {receiver: dmg}}.
static func apply_blast(from_node: Node3D, center: Vector3, r: float, max_damage: float,
		inner: float = 1.5, player_factor: float = 0.35, push: float = 9.0) -> Dictionary:
	var out: Dictionary = {"hit": 0, "killed": 0, "damage": {}}
	var space: PhysicsDirectSpaceState3D = from_node.get_world_3d().direct_space_state
	var shape: SphereShape3D = SphereShape3D.new()
	shape.radius = r
	var q: PhysicsShapeQueryParameters3D = PhysicsShapeQueryParameters3D.new()
	q.shape = shape
	q.transform = Transform3D(Basis.IDENTITY, center)
	q.collide_with_areas = true
	q.collide_with_bodies = false
	q.collision_mask = HITBOX_MASK
	var groups: Dictionary = {}  # receiver -> Array[Hitbox]
	for res: Dictionary in space.intersect_shape(q, 128):
		var hb: Hitbox = res.collider as Hitbox
		if hb == null or hb._receiver == null:
			continue
		if not groups.has(hb._receiver):
			groups[hb._receiver] = []
		(groups[hb._receiver] as Array).append(hb)
	for receiver: Variant in groups:
		if not is_instance_valid(receiver):
			continue
		var rnode: Node3D = receiver as Node3D
		if rnode != null and rnode.has_method("is_dead") and rnode.call("is_dead"):
			continue
		# Nearest hitbox decides the distance; LOS from the centre to it.
		var best: float = INF
		var best_point: Vector3 = center
		for hb: Hitbox in groups[receiver]:
			var p: Vector3 = hitbox_center(hb)
			var d: float = p.distance_to(center)
			if d < best:
				best = d
				best_point = p
		if best > r or not _clear(space, center, best_point):
			continue
		var dir: Vector3 = (best_point - center).normalized()
		if dir.length() < 0.5:
			dir = Vector3.UP
		for hb: Hitbox in groups[receiver]:
			if hb is ArmorPiece and not (hb as ArmorPiece).is_broken() and hitbox_center(hb).distance_to(center) <= r:
				hb.hit(9999.0, hitbox_center(hb), dir)
		var dmg: float = max_damage * damage_falloff(best, r, inner)
		(out.damage as Dictionary)[receiver] = dmg
		out.hit = int(out.hit) + 1
		var killed: bool = false
		if dmg > 0.0 and is_instance_valid(receiver) and (receiver as Node).has_method("take_hit"):
			killed = bool((receiver as Node).call("take_hit", dmg, best_point, dir, false))
		if killed:
			out.killed = int(out.killed) + 1
		elif is_instance_valid(receiver) and receiver is CharacterBody3D and not (receiver as Node).is_in_group("player"):
			var flat: Vector3 = Vector3(dir.x, 0.0, dir.z).normalized()
			(receiver as CharacterBody3D).velocity += flat * push * damage_falloff(best, r, inner)
	if int(out.hit) > 0:
		GameEvents.hit_confirmed.emit(int(out.killed) > 0, false)
	# The player (reduced).
	for p: Node in from_node.get_tree().get_nodes_in_group("player"):
		var pl: Node3D = p as Node3D
		if pl == null or not pl.has_method("take_damage"):
			continue
		var chest: Vector3 = pl.global_position + Vector3.UP * 1.0
		var d: float = chest.distance_to(center)
		if d <= r and _clear(space, center, chest):
			var amount: float = max_damage * player_factor * damage_falloff(d, r, inner)
			if amount > 0.5:
				pl.call("take_damage", amount, center)
	# Loose rigid bodies (casings, other grenades, debris).
	var bq: PhysicsShapeQueryParameters3D = PhysicsShapeQueryParameters3D.new()
	bq.shape = shape
	bq.transform = q.transform
	bq.collision_mask = 1 << 4
	for res: Dictionary in space.intersect_shape(bq, 64):
		var rb: RigidBody3D = res.collider as RigidBody3D
		if rb != null:
			var away: Vector3 = rb.global_position - center
			var f: float = damage_falloff(away.length(), r, inner)
			rb.apply_central_impulse((away.normalized() + Vector3.UP * 0.6).normalized() * rb.mass * 9.0 * f)
	return out


## World-space centre of a hitbox's first collision shape.
static func hitbox_center(hb: Area3D) -> Vector3:
	for c: Node in hb.get_children():
		if c is CollisionShape3D:
			return (c as CollisionShape3D).global_position
	return hb.global_position


static func _clear(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3) -> bool:
	var q: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(a, b, WORLD_MASK)
	return space.intersect_ray(q).is_empty()


# ------------------------------------------------------------------ visual

func _ready() -> void:
	_build_meshes()
	var hot: Color = color.lerp(Color.WHITE, 0.35)
	# Floor below the blast (within 3 m).
	_floor_y = global_position.y - 0.05
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	var down: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(
			global_position + Vector3.UP * 0.2, global_position + Vector3.DOWN * 3.0, WORLD_MASK))
	if not down.is_empty():
		_floor_y = (down.position as Vector3).y
	var floor_off: float = _floor_y - global_position.y + 0.03

	_core_mi = _mesh(_core, hot * 2.2)
	for i: int in 2:
		var s: MeshInstance3D = _mesh(_globe, color * 2.2)
		s.rotation = Vector3(randf() * TAU, randf() * TAU, 0.0)
		_shells.append(s)
	for i: int in 2:
		var ring: MeshInstance3D = _mesh(_ring, color * 2.5)
		ring.position.y = floor_off
		_rings.append(ring)
	_scorch = _mesh(_ring, color * 1.2)
	_scorch.position.y = floor_off - 0.01
	_scorch.scale = Vector3.ONE * radius * 0.42
	_spike_mi = _mesh(_spikes, hot * 2.6)
	_spike_mi.rotation = Vector3(randf() * TAU, randf() * TAU, randf() * TAU)

	_light = OmniLight3D.new()
	_light.light_color = color.lerp(Color.WHITE, 0.15)
	_light.omni_range = radius * 2.4
	_light.light_energy = 9.0
	_light.shadow_enabled = false
	add_child(_light)

	var quad: QuadMesh = QuadMesh.new()
	quad.size = Vector2.ONE * radius * 2.6
	quad.orientation = PlaneMesh.FACE_Y
	_glow = MeshInstance3D.new()
	_glow.mesh = quad
	_glow_mat = ShaderMaterial.new()
	_glow_mat.shader = GLOW_SHADER
	_glow.material_override = _glow_mat
	_glow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_glow.position.y = floor_off
	add_child(_glow)

	_particles(70, 1.3, Vector2(6.0, 17.0), 180.0, Vector3(0, -9.8, 0), Vector3(0.02, 0.02, 0.09), hot * 2.0)
	_particles(40, 2.0, Vector2(1.5, 5.0), 180.0, Vector3(0, 0.6, 0), Vector3(0.012, 0.012, 0.012), color * 3.0)
	Sfx.play_at("grenade_explode", global_position, 4.0, 0.05, 14.0)
	_update(0.0)


func _process(delta: float) -> void:
	_age += delta
	if _age >= LIFETIME:
		queue_free()
		return
	for i: int in _shells.size():
		_shells[i].rotate_y((0.9 if i == 0 else -1.3) * delta)
	_update(_age)


func _update(t: float) -> void:
	var hot: Color = color.lerp(Color.WHITE, 0.35)
	# Flash core: pop, then shrink away.
	var pop: float = _ease_out(clampf(t / 0.05, 0.0, 1.0))
	var core_fade: float = 1.0 - clampf((t - 0.05) / 0.2, 0.0, 1.0)
	_core_mi.visible = core_fade > 0.0
	_core_mi.scale = Vector3.ONE * maxf(1.0 * pop * (0.4 + 0.6 * core_fade), 0.001)
	_core_mi.set_instance_shader_parameter("line_color", hot.lerp(color, clampf(t / 0.12, 0.0, 1.0)) * 2.2 * core_fade)
	# Shockwave globes.
	var sizes: Array[float] = [0.8, 0.55]
	for i: int in _shells.size():
		var u: float = clampf(t / (0.5 + 0.12 * i), 0.0, 1.0)
		var f: float = 1.0 - clampf((t - 0.1) / (0.55 + 0.1 * i), 0.0, 1.0)
		_shells[i].visible = f > 0.0
		_shells[i].scale = Vector3.ONE * maxf(radius * sizes[i] * _ease_out_cubic(u), 0.001)
		_shells[i].set_instance_shader_parameter("line_color", color * 2.4 * f * f)
	# Ground rings.
	var reach: Array[float] = [1.15, 0.8]
	for i: int in _rings.size():
		var u: float = clampf(t / (0.5 + 0.25 * i), 0.0, 1.0)
		var f: float = 1.0 - u
		_rings[i].visible = f > 0.0
		_rings[i].scale = Vector3.ONE * maxf(radius * reach[i] * _ease_out_cubic(u), 0.001)
		_rings[i].set_instance_shader_parameter("line_color", color * 3.0 * f)
	var sf: float = clampf(1.0 - (t - 0.3) / 2.2, 0.0, 1.0) * clampf(t / 0.3, 0.0, 1.0)
	_scorch.visible = sf > 0.0
	_scorch.set_instance_shader_parameter("line_color", color * 1.4 * sf)
	# Starburst.
	var su: float = clampf(t / 0.32, 0.0, 1.0)
	var spf: float = 1.0 - su
	_spike_mi.visible = spf > 0.0
	_spike_mi.scale = Vector3.ONE * maxf(radius * 0.85 * _ease_out(su), 0.001)
	_spike_mi.set_instance_shader_parameter("line_color", hot * 3.0 * spf)
	# Light pulse and floor glow.
	_light.light_energy = 9.0 * exp(-t / 0.2) + 1.5 * maxf(1.0 - t / 1.2, 0.0)
	var g: float = clampf(t / 0.04, 0.0, 1.0) * exp(-t / 0.55)
	_glow_mat.set_shader_parameter("glow_color", color)
	_glow_mat.set_shader_parameter("intensity", 3.0 * g)


func _mesh(mesh: Mesh, col: Color) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = LINE
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.set_instance_shader_parameter("line_color", col)
	add_child(mi)
	return mi


func _particles(count: int, life: float, speed: Vector2, spread: float, gravity: Vector3,
		size: Vector3, col: Color) -> void:
	var p: CPUParticles3D = CPUParticles3D.new()
	var box: BoxMesh = BoxMesh.new()
	box.size = size
	p.mesh = box
	p.material_override = LINE
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	p.amount = count
	p.lifetime = life
	p.one_shot = true
	p.explosiveness = 1.0
	p.local_coords = false
	p.direction = Vector3.UP
	p.spread = spread
	p.gravity = gravity
	p.initial_velocity_min = speed.x
	p.initial_velocity_max = speed.y
	p.damping_min = 1.0
	p.damping_max = 3.0
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.6
	p.particle_flag_align_y = true
	var curve: Curve = Curve.new()
	curve.add_point(Vector2(0.0, 1.0))
	curve.add_point(Vector2(1.0, 0.0))
	p.scale_amount_curve = curve
	p.set_instance_shader_parameter("line_color", col)
	add_child(p)
	p.emitting = true


static func _build_meshes() -> void:
	if _globe != null:
		return
	# Wire globe: latitude rings + meridians (no triangle diagonals).
	var globe_edges: PackedVector3Array = PackedVector3Array()
	var seg: int = 28
	for lat: int in range(1, 6):
		var phi: float = PI * lat / 6.0
		for i: int in seg:
			var a: float = TAU * i / seg
			var b: float = TAU * (i + 1) / seg
			globe_edges.append(Vector3(cos(a) * sin(phi), cos(phi), sin(a) * sin(phi)))
			globe_edges.append(Vector3(cos(b) * sin(phi), cos(phi), sin(b) * sin(phi)))
	for m: int in 10:
		var th: float = PI * m / 10.0
		for j: int in seg:
			var a: float = TAU * j / seg
			var b: float = TAU * (j + 1) / seg
			globe_edges.append(Vector3(cos(th) * sin(a), cos(a), sin(th) * sin(a)))
			globe_edges.append(Vector3(cos(th) * sin(b), cos(b), sin(th) * sin(b)))
	_globe = EdgeLineBuilder.build_line_mesh(globe_edges, 0.008)
	var ring_edges: PackedVector3Array = PackedVector3Array()
	var n: int = 64
	for i: int in n:
		var a: float = TAU * i / n
		var b: float = TAU * (i + 1) / n
		ring_edges.append(Vector3(cos(a), 0.0, sin(a)))
		ring_edges.append(Vector3(cos(b), 0.0, sin(b)))
	_ring = EdgeLineBuilder.build_line_mesh(ring_edges, 0.012)
	var spike_edges: PackedVector3Array = PackedVector3Array()
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 7
	for i: int in 18:
		var d: Vector3 = Vector3(rng.randf_range(-1, 1), rng.randf_range(-0.4, 1), rng.randf_range(-1, 1)).normalized()
		spike_edges.append(d * rng.randf_range(0.15, 0.35))
		spike_edges.append(d * rng.randf_range(0.75, 1.0))
	_spikes = EdgeLineBuilder.build_line_mesh(spike_edges, 0.01)
	_core = SphereMesh.new()
	_core.radius = 1.0
	_core.height = 2.0
	_core.radial_segments = 10
	_core.rings = 5


static func _ease_out(x: float) -> float:
	return 1.0 - (1.0 - x) * (1.0 - x)


static func _ease_out_cubic(x: float) -> float:
	return 1.0 - pow(1.0 - x, 3.0)
