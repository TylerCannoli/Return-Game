class_name WeaponPickup
extends Area3D
## A dropped weapon: a slowly turning, glowing gun hovering above the ground with a
## light ring under it. Within [member radius] the prompt "[E]  TAKE PISTOL" shows;
## E hands it to the player's Arsenal (Arsenal.give). A MissionStep can wait on it
## through is_done(). See docs/specs/21-alley.md.

signal picked_up(weapon: String)

const MODELS: Dictionary = {
	"pistol": "res://assets/models/pistol/pistol.glb",
	"rifle": "res://assets/models/weapons/rifle.glb",
	"shotgun": "res://assets/models/weapons/shotgun.glb",
}

@export var weapon: String = "pistol"
@export var color: Color = Color(0.45, 0.85, 1.0)
@export var radius: float = 1.8
## Picked up by walking into it instead of pressing E.
@export var auto: bool = false

var _taken: bool = false
var _model: Node3D
var _ring: Node3D
var _age: float = 0.0
var _prompting: bool = false


func _ready() -> void:
	add_to_group("pickups")
	collision_layer = 0
	collision_mask = 0
	monitoring = false
	_model = Node3D.new()
	_model.name = "Model"
	add_child(_model)
	var path: String = MODELS.get(weapon, "")
	if path != "" and ResourceLoader.exists(path):
		var src: Node = (load(path) as PackedScene).instantiate()
		for n: Node in src.find_children("*", "MeshInstance3D", true, false):
			var mi: MeshInstance3D = n
			var holder: Node3D = Node3D.new()
			holder.transform = _relative_xf(mi, src)
			_model.add_child(holder)
			holder.add_child(NeonParts.create(mi.mesh, color * 1.6, 0.006))
		src.free()
	else:
		var b: BoxMesh = BoxMesh.new()
		b.size = Vector3(0.05, 0.14, 0.24)
		_model.add_child(NeonParts.create(b, color * 1.6, 0.006))
	_model.scale = Vector3.ONE * 1.6
	# A ring of light on the ground marks it in the dark.
	var ring_edges: PackedVector3Array = PackedVector3Array()
	var segs: int = 28
	for i: int in segs:
		var a: float = TAU * i / segs
		var b2: float = TAU * (i + 1) / segs
		ring_edges.append(Vector3(cos(a), 0.0, sin(a)) * 0.45)
		ring_edges.append(Vector3(cos(b2), 0.0, sin(b2)) * 0.45)
	var ring: MeshInstance3D = MeshInstance3D.new()
	ring.mesh = EdgeLineBuilder.build_line_mesh(ring_edges, 0.012)
	ring.material_override = NeonParts.LINE_MATERIAL
	ring.set_instance_shader_parameter("line_color", color * 1.2)
	ring.position.y = 0.03
	add_child(ring)
	_ring = ring


func _relative_xf(mi: Node3D, root: Node) -> Transform3D:
	var xf: Transform3D = mi.transform
	var n: Node = mi.get_parent()
	while n != null and n != root:
		if n is Node3D:
			xf = (n as Node3D).transform * xf
		n = n.get_parent()
	return xf


func _process(delta: float) -> void:
	if _taken:
		return
	_age += delta
	_model.position = Vector3(0.0, 0.75 + sin(_age * 2.2) * 0.06, 0.0)
	_model.rotation = Vector3(0.0, _age * 1.4, deg_to_rad(12.0))
	_ring.scale = Vector3.ONE * (1.0 + 0.08 * sin(_age * 3.0))
	var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	if player == null or (player.has_method("is_dead") and player.is_dead()):
		return
	var d: Vector3 = player.global_position - global_position
	var near: bool = Vector2(d.x, d.z).length() <= radius and absf(d.y) < 2.0
	if near != _prompting:
		_prompting = near
		Story.set_prompt("[E]  TAKE %s" % weapon.to_upper() if near else "")
	if near and (auto or Input.is_action_just_pressed("interact")):
		take(player)


## Gives the weapon to [param player] (its Arsenal) and removes the pickup.
func take(player: Node3D) -> void:
	if _taken:
		return
	_taken = true
	if _prompting:
		Story.set_prompt("")
	var arsenal: Arsenal = player.find_child("Arsenal", true, false) as Arsenal
	if arsenal != null:
		arsenal.give(weapon)
	Sfx.play("pickup", -3.0)
	picked_up.emit(weapon)
	queue_free()


func is_done() -> bool:
	return _taken


func mark_done() -> void:
	_taken = true
	queue_free()
