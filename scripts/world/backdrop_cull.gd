class_name BackdropCull
extends Node
## Hides big non-interactive backdrops (the prologue's city, spec 09) whenever the player
## is somewhere they can't be seen from (windowless interiors), so they cost nothing there.
## [member backdrop] shows above [member visible_above] metres; [member near_backdrop]
## (e.g. the street outside the lobby glass) also shows inside any of [member rects].
## Each backdrop has its own StaticBatcher under it, so hiding the root hides its batches.

@export var backdrop: NodePath
@export var near_backdrop: NodePath
@export var visible_above: float = 4.5
## World boxes (e.g. the glazed lobby) the near backdrop shows from.
@export var rects: Array[AABB] = []

var _far: Node3D
var _near: Node3D
var _player: Node3D


func _ready() -> void:
	_far = get_node_or_null(backdrop) as Node3D
	_near = get_node_or_null(near_backdrop) as Node3D


func _process(_delta: float) -> void:
	if _player == null or not is_instance_valid(_player):
		_player = get_tree().get_first_node_in_group("player") as Node3D
		if _player == null:
			return
	var p: Vector3 = _player.global_position
	_toggle(_far, p.y > visible_above)
	_toggle(_near, should_show_near(p))


func should_show_near(p: Vector3) -> bool:
	if p.y > visible_above:
		return true
	for r: AABB in rects:
		if r.has_point(p):
			return true
	return false


static func _toggle(n: Node3D, on: bool) -> void:
	if n != null and n.visible != on:
		n.visible = on
