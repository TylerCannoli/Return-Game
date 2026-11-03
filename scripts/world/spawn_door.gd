class_name SpawnDoor
extends Marker3D
## A door the player can't use, where enemies come from (spec 21). It is a spawn point
## for WaveSpawner (it is a Marker3D): on emerge() the leaf slides open into the wall,
## the lamp over it turns from red to amber, the enemy steps out of the dark doorway
## to a spot [member walk_out] metres in front, and the door shuts again behind it.
## Stands on the wall face; its local -Z points out of the wall. World time.
## Children (made by the generator): "Leaf" (NeonBox, group dynamic), "Lamp" (NeonBox).

signal emerged(enemy: Node3D)

@export var width: float = 1.6
@export var walk_out: float = 2.2
@export var open_time: float = 0.45
@export var hold_open: float = 1.6
@export var closed_color: Color = Color(1.0, 0.15, 0.2)
@export var open_color: Color = Color(1.0, 0.7, 0.25)

var _leaf: Node3D
var _lamp: NeonBox
var _leaf_rest: Vector3
var _open: float = 0.0  # 0 shut .. 1 open
var _target: float = 0.0
var _close_at: float = -1.0
var _t: float = 0.0
var _light: OmniLight3D


func _ready() -> void:
	add_to_group("spawn_doors")
	_leaf = get_node_or_null("Leaf") as Node3D
	_lamp = get_node_or_null("Lamp") as NeonBox
	if _leaf != null:
		_leaf_rest = _leaf.position
	if _lamp != null:
		_lamp.line_color = closed_color
	# Light spilling out of the doorway while it is open (so you see where they come from).
	_light = OmniLight3D.new()
	_light.light_color = open_color
	_light.light_energy = 0.0
	_light.omni_range = 6.0
	_light.shadow_enabled = false
	_light.position = Vector3(0.0, 1.8, -0.6)
	add_child(_light)


## Where an enemy coming out of this door should walk to (world space).
func exit_point() -> Vector3:
	return global_transform * Vector3(0.0, 0.0, -walk_out)


## Opens the door and sends [param enemy] (already placed at this marker) out of it.
func emerge(enemy: Node3D) -> void:
	enemy.global_position = global_position
	enemy.rotation.y = global_rotation.y
	if enemy.has_method("enter_from_door"):
		enemy.call("enter_from_door", exit_point())
	_target = 1.0
	_close_at = _t + open_time + hold_open
	if _open < 0.05:
		Sfx.play_at("door", global_position + Vector3.UP * 1.5, -4.0)
	if _lamp != null:
		_lamp.line_color = open_color
	emerged.emit(enemy)


func is_open() -> bool:
	return _open > 0.5


func _process(delta: float) -> void:
	_t += delta
	if _close_at > 0.0 and _t >= _close_at:
		_close_at = -1.0
		_target = 0.0
		if _lamp != null:
			_lamp.line_color = closed_color
	if is_equal_approx(_open, _target):
		return
	_open = move_toward(_open, _target, delta / open_time)
	_light.light_energy = 2.2 * _open
	if _leaf != null:
		var e: float = _open * _open * (3.0 - 2.0 * _open)
		_leaf.position = _leaf_rest + Vector3(width * e, 0.0, 0.0)
