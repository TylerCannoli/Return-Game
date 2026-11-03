class_name AltitudeFog
extends Node
## Thins the scene fog as the player climbs, and lays a height haze over the
## streets below, so the city reads clearly from a high floor (the prologue's
## executive level). Works on a duplicate of the scene's Environment, so the
## shared resource is never changed. See docs/specs/09-prologue-complex.md.

## Fog density at the top (the ground value is read from the Environment).
@export var top_density: float = 0.0045
## Player feet height where the thinning starts / is complete.
@export var low_height: float = 8.0
@export var high_height: float = 50.0
## Height fog: denser below this height once the player is up high.
@export var haze_height: float = 18.0
@export var haze_density: float = 0.035

var _env: Environment
var _ground_density: float = 0.025
var _player: Node3D


func _ready() -> void:
	_setup.call_deferred()


func _setup() -> void:
	var scene: Node = get_tree().current_scene
	if scene == null:
		return
	var found: Array[Node] = scene.find_children("*", "WorldEnvironment", true, false)
	if found.is_empty():
		return
	var we: WorldEnvironment = found[0] as WorldEnvironment
	if we.environment == null:
		return
	_env = we.environment.duplicate() as Environment
	we.environment = _env
	_ground_density = _env.fog_density
	_env.fog_height = haze_height


## 0 at/below [member low_height], 1 at/above [member high_height].
func altitude_blend(y: float) -> float:
	return smoothstep(low_height, high_height, y)


func _process(_delta: float) -> void:
	if _env == null:
		return
	if _player == null or not is_instance_valid(_player):
		_player = get_tree().get_first_node_in_group("player") as Node3D
		if _player == null:
			return
	var t: float = altitude_blend(_player.global_position.y)
	_env.fog_density = lerpf(_ground_density, top_density, t)
	_env.fog_height_density = haze_density * t
