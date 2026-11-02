class_name ArmorDebris
extends Node3D
## A shot-off armour plate tumbling away: flies off along the shot, spins,
## falls, bounces once or twice and shrinks away. World time (hangs in Surge).
## See docs/specs/13-gear-armour.md.

const GRAVITY: float = 9.8
const RESTITUTION: float = 0.3
const LIFE: float = 1.7
const SHRINK_TIME: float = 0.35

var velocity: Vector3 = Vector3.ZERO
var _axis: Vector3 = Vector3.UP
var _spin: float = 0.0
var _age: float = 0.0
var _base_scale: Vector3 = Vector3.ONE


## Moves [param mesh] (keeping its world transform) into a new debris node under [param parent].
static func launch(parent: Node, mesh: MeshInstance3D, hit_point: Vector3, hit_dir: Vector3) -> ArmorDebris:
	var d: ArmorDebris = ArmorDebris.new()
	parent.add_child(d)
	var xf: Transform3D = mesh.global_transform
	var centre: Vector3 = xf * mesh.get_aabb().get_center()
	d.global_position = centre
	mesh.get_parent().remove_child(mesh)
	d.add_child(mesh)
	mesh.global_transform = xf
	var away: Vector3 = centre - hit_point
	away.y = 0.0
	away = away.normalized() if away.length() > 0.001 else Vector3.ZERO
	d.velocity = hit_dir.normalized() * randf_range(2.5, 4.0) + away * randf_range(0.8, 1.6) \
			+ Vector3.UP * randf_range(1.8, 3.0)
	d._axis = Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)).normalized()
	d._spin = randf_range(7.0, 13.0)
	return d


func _process(delta: float) -> void:
	_age += delta
	if _age >= LIFE:
		queue_free()
		return
	velocity.y -= GRAVITY * delta
	global_position += velocity * delta
	if global_position.y < 0.05 and velocity.y < 0.0:
		global_position.y = 0.05
		velocity = Vector3(velocity.x * 0.6, -velocity.y * RESTITUTION, velocity.z * 0.6)
		_spin *= 0.5
	rotate(_axis, _spin * delta)
	var k: float = clampf((LIFE - _age) / SHRINK_TIME, 0.0, 1.0)
	scale = _base_scale * maxf(k, 0.001)
