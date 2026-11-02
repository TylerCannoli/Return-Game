class_name Main
extends Node3D
## Game flow: player death -> restart the scene.
## See docs/specs/06-combat-loop.md.

@export var restart_delay_real: float = 2.5
## Scene loaded when the player presses Enter on the mission end card ("" = replay).
@export_file("*.tscn") var next_scene: String = ""

var _restart_at_usec: int = -1
var _mission_done: bool = false
var _pause_at_usec: int = -1


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	GameEvents.player_died.connect(_on_player_died)
	Story.reset()
	Story.fade_to(0.0, 1.2)  # scenes arrive from a fade-out
	GameEvents.mission_complete.connect(_on_mission_complete)


func _process(_delta: float) -> void:
	if _restart_at_usec > 0 and Time.get_ticks_usec() >= _restart_at_usec:
		restart()
	if _pause_at_usec > 0 and Time.get_ticks_usec() >= _pause_at_usec:
		_pause_at_usec = -1
		get_tree().paused = true  # freeze the world behind the end card
	if _mission_done and Input.is_action_just_pressed("ui_accept"):
		MissionDirector.checkpoint = 0
		if next_scene != "":
			_mission_done = false
			get_tree().paused = false
			Surge.reset()
			Story.set_black(1.0)
			get_tree().change_scene_to_file(next_scene)
		else:
			restart()


func restart() -> void:
	_restart_at_usec = -1
	get_tree().paused = false
	Surge.reset()
	get_tree().reload_current_scene()


func _on_mission_complete(_title: String, _subtitle: String) -> void:
	_mission_done = true
	_pause_at_usec = Time.get_ticks_usec() + 1_600_000


func _on_player_died() -> void:
	Surge.reset()
	Surge.enabled = false
	_restart_at_usec = Time.get_ticks_usec() + int(restart_delay_real * 1_000_000.0)

