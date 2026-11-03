class_name Interactable
extends Node3D
## Something Rhett can walk up to and use with [E] (spec 22): shop counters, the
## bartender, the side-task giver, a collectible. Of all enabled interactables in
## range, only the nearest shows its prompt (via Story.set_prompt) and gets the press,
## so several can sit side by side without fighting over the prompt.

signal used(by: Node3D)

@export var prompt: String = "TALK"
@export var radius: float = 2.2
@export var enabled: bool = true

static var _all: Array[Interactable] = []
static var _frame: int = -1
static var _current: Interactable = null
static var _shown: String = ""


func _enter_tree() -> void:
	_all.append(self)


func _exit_tree() -> void:
	_all.erase(self)
	if _current == self:
		_current = null
		_set_prompt("")


## Uses it now (the press; autoplay and tests call it directly).
func use(by: Node3D = null) -> void:
	if not enabled:
		return
	used.emit(by)
	_on_used(by)


## Override in subclasses.
func _on_used(_by: Node3D) -> void:
	pass


## The interactable currently prompting (null if none).
static func current() -> Interactable:
	return _current


func _process(_delta: float) -> void:
	var f: int = Engine.get_process_frames()
	if f == _frame:
		return
	_frame = f
	_select(get_tree().get_first_node_in_group("player") as Node3D)


static func _select(player: Node3D) -> void:
	var best: Interactable = null
	var best_d: float = INF
	if player != null and not (player.has_method("is_dead") and player.call("is_dead")):
		for it: Interactable in _all:
			if not it.enabled or not it.is_visible_in_tree():
				continue
			var d: Vector3 = it.global_position - player.global_position
			var flat: float = Vector2(d.x, d.z).length()
			if flat <= it.radius and absf(d.y) < 2.5 and flat < best_d:
				best = it
				best_d = flat
	_current = best
	_set_prompt("[E]  " + best.prompt if best != null else "")
	if best != null and Input.is_action_just_pressed("interact"):
		best.use(player)


static func _set_prompt(text: String) -> void:
	if text == _shown:
		return
	_shown = text
	Story.set_prompt(text)
