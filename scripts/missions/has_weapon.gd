class_name HasWeapon
extends Node
## MissionStep condition: done once the player's Arsenal holds [member weapon]
## (e.g. after a WeaponPickup). On a checkpoint resume past this step, mark_done()
## hands the weapon over so later steps start armed. See docs/specs/21-alley.md.

@export var weapon: String = "pistol"
## Fallback: once [member after] (e.g. the Squad whose gunman drops it) is done and
## no pickup for the weapon exists, one appears at this marker (checkpoint reloads).
@export var spawn_at: NodePath
@export var after: NodePath

var _spawned: bool = false


func _process(_delta: float) -> void:
	if _spawned or spawn_at.is_empty() or is_done():
		return
	var gate: Node = get_node_or_null(after)
	if gate != null and gate.has_method("is_done") and not gate.call("is_done"):
		return
	for p: Node in get_tree().get_nodes_in_group("pickups"):
		if p.get("weapon") == weapon and not p.is_queued_for_deletion():
			return
	var at: Node3D = get_node_or_null(spawn_at) as Node3D
	if at == null:
		return
	_spawned = true
	var pickup: WeaponPickup = WeaponPickup.new()
	pickup.weapon = weapon
	at.add_child(pickup)


func is_done() -> bool:
	var a: Arsenal = _arsenal()
	return a != null and a.has_weapon(weapon)


func mark_done() -> void:
	_spawned = true
	var a: Arsenal = _arsenal()
	if a != null and not a.has_weapon(weapon):
		a.give(weapon, false)
	# The level's own pickup for it (if any) is no longer needed.
	for p: Node in get_tree().get_nodes_in_group("pickups"):
		if p.get("weapon") == weapon and p.has_method("mark_done"):
			p.call("mark_done")


func _arsenal() -> Arsenal:
	return get_tree().get_first_node_in_group("arsenal") as Arsenal
