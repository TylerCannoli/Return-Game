class_name Flicker
extends Node3D
## Makes neon tubes and lamps misbehave: child NeonBoxes / NeonProps blink off and
## child Light3Ds dip with them. "buzz" = mostly on with short drop-outs, "dying" =
## off as often as on, stuttering back. World time. Children must be in group
## "dynamic" so the StaticBatcher leaves them alone. Spec 21.

@export_enum("buzz", "dying") var pattern: String = "buzz"
@export var seed_offset: int = 0

var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _next: float = 0.0
var _on: bool = true
var _t: float = 0.0
var _energy: Dictionary = {}


func _ready() -> void:
	add_to_group("dynamic")
	_rng.seed = hash(get_path()) + seed_offset
	_next = _rng.randf_range(0.5, 3.0)
	for c: Node in get_children():
		if c is Light3D:
			_energy[c] = (c as Light3D).light_energy


func _process(delta: float) -> void:
	_t += delta
	if _t < _next:
		return
	_on = not _on
	if pattern == "buzz":
		_next = _t + (_rng.randf_range(0.03, 0.12) if not _on else _rng.randf_range(0.8, 5.0))
		if _on and _rng.randf() < 0.35:
			_next = _t + 0.05  # a double blink
	else:
		_next = _t + (_rng.randf_range(0.05, 1.4) if not _on else _rng.randf_range(0.04, 0.9))
	for c: Node in get_children():
		if c is Light3D:
			(c as Light3D).light_energy = float(_energy.get(c, 1.0)) * (1.0 if _on else 0.04)
		elif c is Node3D:
			(c as Node3D).visible = _on
