class_name ArmorPiece
extends Hitbox
## A shoot-off armour plate: a hit area (layer 4, like any Hitbox) under its
## pivot, holding the plate's mesh. Shots that land here damage the plate, not
## the body; when its HP runs out it breaks off (the plate tumbles away with a
## burst of facet shards) and frees itself, exposing the body behind it. Built by Outfit.attach_armor().
## See docs/specs/13-gear-armour.md.

## Emitted on every hit that lands on this plate.
signal struck(piece: ArmorPiece, point: Vector3, direction: Vector3, broke: bool)

const SPARKS_SCENE: PackedScene = preload("res://scenes/combat/impact_sparks.tscn")
## Facet shards in the break burst (the plate itself flies off whole).
const SHATTER_SHARDS: int = 28

@export var piece: String = ""
@export var max_hp: float = 20.0
@export var tint: Color = Color.WHITE

var hp: float = 0.0
var _broken: bool = false


func _ready() -> void:
	super._ready()
	hp = max_hp


## Damages the plate (the body behind it takes nothing). Never kills: returns false.
func hit(damage: float, point: Vector3, direction: Vector3) -> bool:
	if _broken:
		return false
	if _receiver != null and _receiver.has_method("is_dead") and bool(_receiver.call("is_dead")):
		return false
	hp -= damage * damage_multiplier
	var broke: bool = hp <= 0.0
	GameEvents.armor_hit.emit(broke)
	struck.emit(self, point, direction, broke)
	if broke:
		_break(point, direction)
	else:
		Sfx.play_at("armor_hit", point, -3.0)
	return false


func is_broken() -> bool:
	return _broken


func _break(point: Vector3, direction: Vector3) -> void:
	_broken = true
	set_deferred("monitorable", false)
	collision_layer = 0
	var fx_parent: Node = _fx_parent()
	if fx_parent != null:
		# A light burst of the plate's facets, then the plate itself tumbles away.
		Shatter.spawn(fx_parent, self, tint * 0.7, point, direction, SHATTER_SHARDS)
		var sparks: ImpactSparks = SPARKS_SCENE.instantiate()
		fx_parent.add_child(sparks)
		sparks.amount = 6
		sparks.setup(point, -direction.normalized(), tint * 0.8)
		for c: Node in get_children():
			if c is MeshInstance3D:
				ArmorDebris.launch(fx_parent, c as MeshInstance3D, point, direction)
	Sfx.play_at("armor_break", point, 0.0)
	queue_free()


func _fx_parent() -> Node:
	if _receiver != null and _receiver.get_parent() != null:
		return _receiver.get_parent()
	return get_tree().current_scene if is_inside_tree() else null
