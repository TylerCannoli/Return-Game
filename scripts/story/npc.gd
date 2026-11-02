class_name StoryNPC
extends Node3D
## Background person (park families etc.): a glass mannequin in a soft colour,
## sitting or standing, with a gentle idle sway. Not interactive.

@export var color: Color = Color(0.8, 0.75, 1.0)
@export var child: bool = false
@export var sitting: bool = false
@export var sway: float = 1.0

var _pivots: Dictionary
var _t: float = 0.0


func _ready() -> void:
	_pivots = NeonMannequin.build(self, color)
	if child:
		(_pivots["Visual"] as Node3D).scale = Vector3.ONE * 0.62
	if sitting:
		NeonMannequin.pose_sit(_pivots, 0.55)
	_t = randf() * 10.0


func _process(delta: float) -> void:
	_t += delta
	(_pivots["Chest"] as Node3D).rotation.z = sin(_t * 0.8) * deg_to_rad(3.0) * sway
	(_pivots["Head"] as Node3D).rotation.y = sin(_t * 0.37) * deg_to_rad(25.0) * sway
