class_name MissionTarget
extends StaticBody3D
## The man behind the desk: seated, unarmed. Raises his hands when the player
## gets close; one hit kills him (shatter). See docs/specs/09-prologue-complex.md.

signal died(target: MissionTarget)

const SPARKS_SCENE: PackedScene = preload("res://scenes/combat/impact_sparks.tscn")

@export var color: Color = Color(1.0, 0.9, 0.65)
@export var notice_distance: float = 7.0
## He sees Rhett coming and speaks (once) within this distance.
@export var talk_distance: float = 12.0
## The exchange (Chatter format: "SPEAKER|text").
@export var talk_lines: Array[String] = [
	"TARGET|Rhett? No... no. They told me you were finished.",
	"RHETT|I am. After this one.",
	"TARGET|Wait - whatever they're paying you, I can double it-",
]
## Suit look (docs/specs/13-gear-armour.md).
@export var outfit: Array[String] = ["Collar", "Tie"]
@export var suit_color: Color = Color(0.75, 0.85, 1.0)

var _pivots: Dictionary = {}
var _dead: bool = false
var _hands_up: float = 0.0
var _t: float = 0.0
var _talked: bool = false


func _ready() -> void:
	collision_layer = 0
	collision_mask = 0
	_pivots = NeonMannequin.build(self, color)
	for piece: String in outfit:
		Outfit.attach(_pivots, piece, suit_color if piece != "Tie" else Color(1.0, 0.35, 0.3), 0.7)
	_sit()


func _process(delta: float) -> void:
	if _dead:
		return
	_t += delta
	var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	var dist: float = player.global_position.distance_to(global_position) if player != null else INF
	if not _talked and dist < talk_distance:
		_talked = true
		Chatter.play(self, talk_lines, "TARGET")
	var near: bool = dist < notice_distance
	_hands_up = move_toward(_hands_up, 1.0 if near else 0.0, delta * 2.5)
	# Arms: resting forward on the desk -> raised beside the head.
	var arm_x: float = lerpf(deg_to_rad(70.0), deg_to_rad(165.0), _hands_up)
	for arm: String in ["ShoulderL", "ShoulderR"]:
		(_pivots[arm] as Node3D).rotation.x = arm_x
	(_pivots["ShoulderL"] as Node3D).rotation.z = lerpf(0.0, deg_to_rad(-25.0), _hands_up)
	(_pivots["ShoulderR"] as Node3D).rotation.z = lerpf(0.0, deg_to_rad(25.0), _hands_up)
	# Head: looks down at the desk, up at the player; a nervous tremble when close.
	(_pivots["Head"] as Node3D).rotation.x = lerpf(deg_to_rad(-12.0), deg_to_rad(6.0), _hands_up)
	(_pivots["Chest"] as Node3D).rotation.z = sin(_t * 23.0) * deg_to_rad(1.2) * _hands_up


func take_hit(_damage: float, point: Vector3, direction: Vector3, _is_head: bool) -> bool:
	if _dead:
		return false
	_dead = true
	var parent: Node = get_parent()
	Shatter.spawn(parent, _pivots["Visual"], color, point, direction)
	var sparks: ImpactSparks = SPARKS_SCENE.instantiate()
	parent.add_child(sparks)
	sparks.amount = 40
	sparks.setup(point, -direction.normalized(), color * 1.5)
	Sfx.play_at("kill", point, 2.0)
	GameEvents.hit_confirmed.emit(true, _is_head)
	died.emit(self)
	queue_free()
	return true


func is_dead() -> bool:
	return _dead


func _sit() -> void:
	# Seated pose: pelvis lowered onto the chair, thighs forward, shins down.
	(_pivots["Pelvis"] as Node3D).position.y = 0.55
	(_pivots["HipL"] as Node3D).rotation.x = deg_to_rad(90.0)
	(_pivots["HipR"] as Node3D).rotation.x = deg_to_rad(90.0)
	(_pivots["KneeL"] as Node3D).rotation.x = deg_to_rad(-90.0)
	(_pivots["KneeR"] as Node3D).rotation.x = deg_to_rad(-90.0)
