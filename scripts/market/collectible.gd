class_name Collectible
extends Interactable
## A side-task item lying somewhere in the level (spec 22): it bobs and glows with a
## faint beam above it; [E] takes it (Progression.collect). Hidden until
## [member enabled] (the task giver turns it on), unless [member always_visible].

signal taken(id: String)

@export var item_id: String = "lucky_cat"
@export var item_name: String = "LUCKY CAT"
@export var color: Color = Color(1.0, 0.85, 0.3)
@export var always_visible: bool = false

var _gem: Node3D
var _beam: Node3D
var _age: float = 0.0


func _ready() -> void:
	add_to_group("dynamic")
	prompt = "TAKE " + item_name
	radius = 1.8
	var m: BoxMesh = BoxMesh.new()
	m.size = Vector3(0.22, 0.26, 0.18)
	_gem = NeonParts.create(m, color * 2.4, 0.01)
	var ear: PrismMesh = PrismMesh.new()
	ear.size = Vector3(0.07, 0.07, 0.05)
	for x: float in [-0.06, 0.06]:
		var e: Node3D = NeonParts.create(ear, color * 2.4, 0.006)
		e.position = Vector3(x, 0.165, 0)
		_gem.add_child(e)
	add_child(_gem)
	var beam: BoxMesh = BoxMesh.new()
	beam.size = Vector3(0.04, 6.0, 0.04)
	_beam = NeonParts.create(beam, color * 0.9, 0.01)
	_beam.position = Vector3(0, 3.6, 0)
	add_child(_beam)
	var light: OmniLight3D = OmniLight3D.new()
	light.light_color = color
	light.light_energy = 0.8
	light.omni_range = 3.5
	light.position = Vector3(0, 0.8, 0)
	add_child(light)
	if Progression.has_collected(item_id):
		queue_free()
		return
	_sync_visible()


func set_active(on: bool) -> void:
	enabled = on
	_sync_visible()


func _sync_visible() -> void:
	visible = enabled or always_visible


func is_done() -> bool:
	return Progression.has_collected(item_id)


func _process(delta: float) -> void:
	super(delta)
	_age += delta
	_gem.position.y = 0.7 + sin(_age * 2.0) * 0.06
	_gem.rotation.y = _age * 1.2


func _on_used(_by: Node3D) -> void:
	Progression.collect(item_id)
	Sfx.play("pickup", -3.0)
	taken.emit(item_id)
	queue_free()
