extends Node3D
## Stand-in for the player in the anim gallery's "live" mode: grunts aim, shoot and
## swing at it; it never dies.

var invulnerable: bool = true


func take_damage(_amount: float, _from: Vector3) -> void:
	pass


func is_dead() -> bool:
	return false
