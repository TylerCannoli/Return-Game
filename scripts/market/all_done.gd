class_name AllDone
extends Node
## MissionStep condition (spec 22): done when every node in [member parts] (encounters,
## squads, conditions with is_done()) is done. mark_done() marks them all.

@export var parts: Array[NodePath] = []


func is_done() -> bool:
	for p: NodePath in parts:
		var n: Node = get_node_or_null(p)
		if n != null and n.has_method("is_done") and not n.call("is_done"):
			return false
	return true


func mark_done() -> void:
	for p: NodePath in parts:
		var n: Node = get_node_or_null(p)
		if n != null and n.has_method("mark_done"):
			n.call("mark_done")
