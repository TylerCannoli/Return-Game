class_name StoryNPC
extends Node3D
## Background person (park families etc.): a glass mannequin in a soft colour,
## sitting or standing, with a gentle idle sway. Not interactive.

@export var color: Color = Color(0.8, 0.75, 1.0)
@export var child: bool = false
@export var sitting: bool = false
@export var sway: float = 1.0
## Hats/accessories (docs/specs/13-gear-armour.md). Empty + random_outfit =
## a random civilian look.
@export var outfit: Array[String] = []
@export var random_outfit: bool = true
## Accessory tint (alpha 0 = a contrasting pastel picked from the body colour).
@export var accessory_color: Color = Color(0, 0, 0, 0)

var _pivots: Dictionary
var _t: float = 0.0


func _ready() -> void:
	_pivots = NeonMannequin.build(self, color)
	_dress()
	if child:
		(_pivots["Visual"] as Node3D).scale = Vector3.ONE * 0.62
	if sitting:
		NeonMannequin.pose_sit(_pivots, 0.55)
	_t = randf() * 10.0


func _process(delta: float) -> void:
	_t += delta
	(_pivots["Chest"] as Node3D).rotation.z = sin(_t * 0.8) * deg_to_rad(3.0) * sway
	(_pivots["Head"] as Node3D).rotation.y = sin(_t * 0.37) * deg_to_rad(25.0) * sway


func _dress() -> void:
	var pieces: Array[String] = outfit.duplicate()
	if pieces.is_empty() and random_outfit:
		var rng: RandomNumberGenerator = RandomNumberGenerator.new()
		rng.randomize()
		pieces = Outfit.random_civilian(rng, child)
	var tint: Color = accessory_color
	if tint.a <= 0.0:
		# Contrasting pastel: rotate the hue a third of the way round.
		tint = Color.from_hsv(fposmod(color.h + 0.33 + randf_range(-0.08, 0.08), 1.0), 0.45, 1.0)
	for piece: String in Outfit.compatible(pieces):
		Outfit.attach(_pivots, piece, tint, 0.8)
