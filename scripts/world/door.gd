class_name Door
extends Node3D
## Sliding double door made of two NeonBox leaves (children "LeafL"/"LeafR").
## Locked = red; open() slides the leaves apart (world time) and turns them
## ice cyan. Leaves must be in group "dynamic". See docs/specs/09-prologue-complex.md.

signal opened

@export var width: float = 4.0
@export var height: float = 3.2
@export var locked_color: Color = Color(1.0, 0.15, 0.2)
@export var open_color: Color = Color(0.45, 0.85, 1.0)
@export var open_time: float = 0.9
@export var start_open: bool = false
## Leaves slide along local X; set true for doors in walls that run along Z.
@export var axis_z: bool = false

var is_open: bool = false
var _t: float = 0.0
var _opening: bool = false
var _leaf_l: NeonBox
var _leaf_r: NeonBox


func _ready() -> void:
	_leaf_l = get_node_or_null("LeafL") as NeonBox
	_leaf_r = get_node_or_null("LeafR") as NeonBox
	_set_color(locked_color)
	if start_open:
		open()
		_t = open_time
		_apply(1.0)
	else:
		_apply(0.0)  # leaves side by side across the doorway (generators place them at the centre)


func open() -> void:
	if is_open:
		return
	is_open = true
	_opening = true
	_set_color(open_color)
	Sfx.play_at("door", global_position + Vector3.UP * 1.5, 2.0, 0.0)
	opened.emit()


## Opens with no animation or sound (checkpoint resume).
func open_instantly() -> void:
	if is_open:
		return
	is_open = true
	_set_color(open_color)
	_t = open_time
	_apply(1.0)


func _process(delta: float) -> void:
	if not _opening:
		return
	_t = minf(_t + delta, open_time)
	_apply(smoothstep(0.0, 1.0, _t / open_time))
	if _t >= open_time:
		_opening = false


func _apply(k: float) -> void:
	var slide: float = width * 0.5 * k
	var dir: Vector3 = Vector3.BACK if axis_z else Vector3.RIGHT
	if _leaf_l != null:
		_leaf_l.position = -dir * (width * 0.25 + slide)
	if _leaf_r != null:
		_leaf_r.position = dir * (width * 0.25 + slide)


func _set_color(c: Color) -> void:
	for leaf: NeonBox in [_leaf_l, _leaf_r]:
		if leaf != null:
			leaf.line_color = c
