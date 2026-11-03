class_name Squad
extends Node3D
## Hand-placed enemies (Grunt children) that fight as one group: when one of them
## notices the player, the rest join after [member alert_delay]. An optional child
## Area3D "Trigger" alerts everyone when the player walks in. Implements the
## encounter interface (start / is_done / mark_done) and emits encounter_started /
## encounter_cleared, so a MissionStep can wait on it like a WaveSpawner.
## See docs/specs/21-alley.md.

## World seconds between the first member noticing and the rest joining.
@export var alert_delay: float = 0.5
## Subtitled radio/shout lines when the squad is alerted (WaveSpawner's format).
@export var on_alert_lines: Array[String] = []
@export var chatter_speaker: String = "THUG"
## Plain grunts may break and run when only this many are left (0 = never).
@export_range(0.0, 1.0) var flee_chance: float = 0.0

var _members: Array[Node3D] = []
var _alerted: bool = false
var _done: bool = false
var _alert_left: float = -1.0


func _ready() -> void:
	for c: Node in get_children():
		if c.has_signal("died"):
			_add(c as Node3D)
	var trigger: Area3D = get_node_or_null("Trigger") as Area3D
	if trigger != null:
		trigger.collision_layer = 0
		trigger.collision_mask = 1 << 1  # player
		trigger.monitorable = false
		trigger.body_entered.connect(func(body: Node3D) -> void:
			if body.is_in_group("player"):
				start())


func _add(m: Node3D) -> void:
	_members.append(m)
	m.tree_exited.connect(_on_gone.bind(m))
	if m.has_signal("alerted"):
		m.connect("alerted", func(_g: Node) -> void: _on_member_alerted())
	if m.has_signal("fled"):
		m.connect("fled", func(_g: Node) -> void: _on_gone(m))
	if flee_chance > 0.0 and m.get("variant") == "grunt" and randf() < flee_chance:
		m.set("can_flee", true)


## Alerts the whole squad now (once).
func start() -> void:
	if _done:
		return
	_on_member_alerted()
	_alert_left = 0.0


func is_done() -> bool:
	return _done


func is_alerted() -> bool:
	return _alerted


func alive_count() -> int:
	return _members.size()


## Checkpoint resume: already dealt with, so remove the members.
func mark_done() -> void:
	_done = true
	_alerted = true
	for m: Node3D in _members.duplicate():
		if is_instance_valid(m):
			m.queue_free()
	_members.clear()


func _on_member_alerted() -> void:
	if _alerted or _done:
		return
	_alerted = true
	_alert_left = alert_delay
	GameEvents.encounter_started.emit()
	if not on_alert_lines.is_empty():
		Chatter.play(self, on_alert_lines, chatter_speaker)


func _physics_process(delta: float) -> void:
	if _alert_left < 0.0:
		return
	_alert_left -= delta
	if _alert_left <= 0.0:
		_alert_left = -1.0
		for m: Node3D in _members:
			if is_instance_valid(m) and m.has_method("alert"):
				m.call("alert")


func _on_gone(m: Node3D) -> void:
	if not _members.has(m):
		return
	_members.erase(m)
	if _done or not is_inside_tree():
		return
	if _members.is_empty():
		_done = true
		if not _alerted:
			GameEvents.encounter_started.emit()  # keeps music layering balanced
		GameEvents.encounter_cleared.emit()
	elif flee_chance > 0.0 and _members.size() == 1:
		var last: Node3D = _members[0]
		if last.get("can_flee") == true and last.has_method("flee"):
			last.call("flee")
