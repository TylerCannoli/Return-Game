class_name FlagCondition
extends Node
## MissionStep condition (spec 22): done once Progression has [member flag]. A
## checkpoint resume past the step sets it.

@export var flag: String = ""


func is_done() -> bool:
	return Progression.has_flag(flag)


func mark_done() -> void:
	Progression.set_flag(flag)
