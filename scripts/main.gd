class_name Main
extends Node3D
## Game flow for the test room: death -> restart, room clear -> replay.
## See docs/specs/06-combat-loop.md.

@export var restart_delay_real: float = 2.5

var _restart_at_usec: int = -1
var _cleared: bool = false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	GameEvents.player_died.connect(_on_player_died)
	GameEvents.room_cleared.connect(_on_room_cleared)


func _process(_delta: float) -> void:
	if _restart_at_usec > 0 and Time.get_ticks_usec() >= _restart_at_usec:
		restart()
	if _cleared and Input.is_action_just_pressed("ui_accept"):
		restart()


func restart() -> void:
	_restart_at_usec = -1
	Surge.reset()
	get_tree().reload_current_scene()


func _on_player_died() -> void:
	Surge.reset()
	Surge.enabled = false
	_restart_at_usec = Time.get_ticks_usec() + int(restart_delay_real * 1_000_000.0)


func _on_room_cleared() -> void:
	_cleared = true
