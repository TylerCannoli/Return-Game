class_name StoryNPC
extends Node3D
## Background person (park families etc.): a glass mannequin in a soft colour,
## sitting, standing or talking (NeonRig clips, spec 20). Not interactive.

@export var color: Color = Color(0.8, 0.75, 1.0)
@export var child: bool = false
@export var sitting: bool = false
## Playback speed of the idle (0 = a frozen pose: cheapest, for distant crowds).
@export var sway: float = 1.0
## Gestures as if in conversation (the "talk" clip) instead of idling.
@export var talking: bool = false
## Hats/accessories (docs/specs/13-gear-armour.md). Empty + random_outfit =
## a random civilian look.
@export var outfit: Array[String] = []
@export var random_outfit: bool = true
## Accessory tint (alpha 0 = a contrasting pastel picked from the body colour).
@export var accessory_color: Color = Color(0, 0, 0, 0)

var _pivots: Dictionary


func _ready() -> void:
	_pivots = NeonMannequin.build(self, color)
	_dress()
	if child:
		(_pivots["Visual"] as Node3D).scale = Vector3.ONE * 0.62
	var rig: NeonRig = NeonMannequin.rig_of(_pivots)
	if rig == null:
		return
	rig.body_scale = 0.62 if child else 1.0
	rig.set_base(&"talk" if talking else &"idle", 0.0)
	if sitting:
		NeonMannequin.pose_sit(_pivots, 0.55)
	rig.player.speed_scale = sway * randf_range(0.85, 1.15)
	rig.step(randf() * 4.0)  # out of step with the people around
	if sway <= 0.0:
		rig.sync_all()
		rig.freeze()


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
