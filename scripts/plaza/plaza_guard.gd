class_name PlazaGuard
extends Grunt
## A Silva man on the Plaza (spec 23a). Starts neutral (Grunt.neutral: idle pose or a patrol
## loop, ignores sight and gunfire). The story can make him:
##  - raise(): turn on Rhett with the gun up and hold there, never firing (the checkpoint turning
##    Rhett away; the men holding the hotel doors after it kicks off). Still neutral: alert()
##    (a hit, his Squad starting) turns him into an ordinary Grunt.
##  - approach(point): walk (calm) to a point and stand there (Dez walking up to Rhett).
##  - hands_up(): the scared pose (Dez at "WHERE'S MY DAUGHTER?").
##  - make_target(): counts as an enemy for the claw without waking up (the scripted execution).

## Gun up on Rhett, holding (only while still neutral).
var raised: bool = false
var _hands_up: bool = false


func raise() -> void:
	if is_dead() or not is_neutral():
		return
	raised = true
	patrol = PackedVector3Array()
	velocity = Vector3.ZERO


func lower() -> void:
	raised = false


## Walks calmly to [param point] and stays there (a one-point patrol).
func approach(point: Vector3) -> void:
	raised = false
	patrol = PackedVector3Array([point])


func hands_up() -> void:
	if is_dead():
		return
	_hands_up = true
	_rig.play_action(&"hands_up", 0.15)


## In the enemies group (so the claw can pick him) but still standing still.
func make_target() -> void:
	if is_in_group("neutrals"):
		remove_from_group("neutrals")
	add_to_group("enemies")


## Distance to his walk target (INF when not walking anywhere).
func approach_left() -> float:
	if patrol.size() != 1:
		return INF
	return Vector2(patrol[0].x - global_position.x, patrol[0].z - global_position.z).length()


func _physics_process(delta: float) -> void:
	if (raised or _hands_up) and not is_dead() and state == State.IDLE:
		_hold(delta)
		return
	super._physics_process(delta)


## Like LobbyGuard's hold: no movement, faces Rhett, gun up (or hands up), state stays IDLE so the
## neutral rules (alert, provoke, is_neutral) keep working.
func _hold(delta: float) -> void:
	if _target == null or not is_instance_valid(_target):
		_target = get_tree().get_first_node_in_group("player") as Node3D
	if not is_on_floor():
		velocity.y -= _gravity * delta
		move_and_slide()
	velocity.x = 0.0
	velocity.z = 0.0
	if _hands_up:
		if _target != null:
			var to: Vector3 = _target.global_position - global_position
			rotation.y = lerp_angle(rotation.y, atan2(-to.x, -to.z), 1.0 - exp(-turn_speed * delta))
		return
	state = State.COOLDOWN
	_update_facing(delta, Vector3.ZERO)
	_animate(delta, Vector3.ZERO)
	state = State.IDLE


func alert() -> void:
	raised = false
	if _hands_up:
		_hands_up = false
		_rig.stop_action(0.15)
	super.alert()
