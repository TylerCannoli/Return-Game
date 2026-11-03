class_name CredChip
extends Node3D
## A dropped cred chip (spec 22): a spinning gold diamond that drifts to Rhett when he
## is close and adds [member amount] to Progression. World time (Surge slows it).

@export var amount: int = 20
@export var magnet_range: float = 4.5
@export var pickup_range: float = 1.1
## Seconds before it can be picked up (lets the drop pop out first).
@export var arm_time: float = 0.5

var _age: float = 0.0
var _gem: Node3D
var _taken: bool = false


func _ready() -> void:
	add_to_group("dynamic")
	var m: PrismMesh = PrismMesh.new()
	m.size = Vector3(0.22, 0.3, 0.06)
	_gem = NeonParts.create(m, Color(1.0, 0.8, 0.3) * 2.2, 0.008)
	add_child(_gem)
	var low: Node3D = NeonParts.create(m, Color(1.0, 0.8, 0.3) * 2.2, 0.008)
	low.rotation_degrees = Vector3(180, 0, 0)
	low.position = Vector3(0, -0.3, 0)
	_gem.add_child(low)


func _process(delta: float) -> void:
	if _taken:
		return
	_age += delta
	_gem.position = Vector3(0, 0.75 + sin(_age * 3.0) * 0.06, 0)
	_gem.rotation.y = _age * 2.5
	var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	if player == null or _age < arm_time:
		return
	var to: Vector3 = player.global_position - global_position
	var d: float = to.length()
	if d < pickup_range:
		collect()
	elif d < magnet_range:
		global_position += to.normalized() * minf(d, (6.0 + (magnet_range - d) * 3.0) * delta)


func collect() -> void:
	if _taken:
		return
	_taken = true
	Progression.add_cred(amount)
	Sfx.play("pickup", -10.0, 0.1)
	queue_free()
