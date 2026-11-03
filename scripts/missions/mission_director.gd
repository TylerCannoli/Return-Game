class_name MissionDirector
extends Node
## Runs MissionStep children in order, drives the HUD objective/waypoint and
## the end card. See docs/specs/09-prologue-complex.md.

signal step_changed(index: int)
signal completed

@export var mission_title: String = "THE LAST JOB"
@export var complete_subtitle: String = "Mission complete"
@export var end_card_delay: float = 2.5  ## Real seconds after the last step.

## Step to resume from after a death (survives scene reloads). 0 = start.
static var checkpoint: int = 0

var index: int = -1
var _steps: Array[MissionStep] = []
var _done: bool = false
var _end_at_usec: int = -1


func _ready() -> void:
	for c: Node in get_children():
		if c is MissionStep:
			_steps.append(c)
	GameEvents.encounter_cleared.connect(_on_encounter_cleared)
	_resume.call_deferred()


## Fast-forwards completed steps (doors open, encounters marked done) and moves
## the player to the active step's checkpoint spawn.
func _resume() -> void:
	var resume_at: int = clampi(checkpoint, 0, _steps.size() - 1)
	for i: int in resume_at:
		var s: MissionStep = _steps[i]
		var enc: Node = s.get_node_or_null(s.encounter)
		if enc != null and enc.has_method("mark_done"):
			enc.mark_done()
		var cond: Node = s.get_node_or_null(s.condition)
		if cond != null and cond.has_method("mark_done"):
			cond.mark_done()
		var door: Node = s.get_node_or_null(s.opens)
		if door != null and door.has_method("open_instantly"):
			door.open_instantly()
	if resume_at > 0:
		var spawn: Node3D = _steps[resume_at].get_node_or_null(_steps[resume_at].checkpoint_spawn) as Node3D
		var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
		if spawn != null and player != null:
			player.global_transform = spawn.global_transform
	index = resume_at - 1
	_advance()


func current_step() -> MissionStep:
	return _steps[index] if index >= 0 and index < _steps.size() else null


func is_complete() -> bool:
	return _done


func _process(_delta: float) -> void:
	if _end_at_usec > 0 and Time.get_ticks_usec() >= _end_at_usec:
		_end_at_usec = -1
		GameEvents.mission_complete.emit(mission_title, complete_subtitle)
		completed.emit()
	var step: MissionStep = current_step()
	if step == null or _done:
		return
	if not step.condition.is_empty():
		var cond: Node = step.get_node_or_null(step.condition)
		if cond != null and cond.has_method("is_done") and cond.is_done():
			_complete_step()
		return
	if step.encounter.is_empty() and step.target.is_empty() and not step.waypoint.is_empty():
		var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
		var wp: Node3D = step.get_node_or_null(step.waypoint) as Node3D
		if player != null and wp != null and player.global_position.distance_to(wp.global_position) < step.reach_radius:
			_complete_step()


func _advance() -> void:
	index += 1
	var step: MissionStep = current_step()
	if step == null:
		_done = true
		GameEvents.objective_changed.emit("", false, Vector3.ZERO)
		_end_at_usec = Time.get_ticks_usec() + int(end_card_delay * 1_000_000.0)
		return
	var wp: Node3D = step.get_node_or_null(step.waypoint) as Node3D
	checkpoint = index
	GameEvents.objective_changed.emit(step.text, wp != null, wp.global_position if wp != null else Vector3.ZERO)
	step_changed.emit(index)
	var enc: Node = step.get_node_or_null(step.encounter)
	if enc != null:
		if enc.has_method("is_done") and enc.is_done():
			_complete_step.call_deferred()
	var tgt: Node = step.get_node_or_null(step.target)
	if tgt != null and tgt.has_signal("died"):
		tgt.connect("died", func(_t: Node) -> void: _complete_step(), CONNECT_ONE_SHOT)


func _on_encounter_cleared() -> void:
	var step: MissionStep = current_step()
	if step == null:
		return
	var enc: Node = step.get_node_or_null(step.encounter)
	if enc != null and enc.has_method("is_done") and enc.is_done():
		_complete_step()


func _complete_step() -> void:
	var step: MissionStep = current_step()
	if step == null:
		return
	var door: Node = step.get_node_or_null(step.opens)
	if door != null and door.has_method("open"):
		door.open()
	_advance()
