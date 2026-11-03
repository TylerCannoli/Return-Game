class_name LobbyGuard
extends Grunt
## A lobby guard in the prologue's alarm cutscene (spec 09): files out of a SpawnDoor,
## walks to its [member post] and holds there with its gun trained on Rhett, never
## firing, until [method release] (the beat drop). Then it is an ordinary Grunt.

## Holding: walk to the post, aim, don't fire.
var held: bool = true
## Where to take position (world). INF = stay where the door left it.
var post: Vector3 = Vector3.INF

var _post_set: bool = false


func _physics_process(delta: float) -> void:
	if not held or _dead or state == State.IMPALED:
		super._physics_process(delta)
		return
	if _target == null or not is_instance_valid(_target):
		_target = get_tree().get_first_node_in_group("player") as Node3D
	if not is_on_floor():
		velocity.y -= _gravity * delta
	var desired: Vector3 = Vector3.ZERO
	if _door_exit != Vector3.INF:
		_door_time += delta
		var out: Vector3 = _door_exit - global_position
		out.y = 0.0
		if out.length() < 0.3 or _door_time > 2.5:
			_door_exit = Vector3.INF
		else:
			desired = out.normalized() * move_speed
	elif post != Vector3.INF:
		if not _post_set:
			_post_set = true
			_agent.target_position = post
		var flat: Vector3 = post - global_position
		flat.y = 0.0
		if flat.length() > 0.35:
			var next: Vector3 = _agent.get_next_path_position()
			var dir: Vector3 = next - global_position
			dir.y = 0.0
			if _agent.is_navigation_finished() or dir.length() < 0.05:
				dir = flat  # straight in for the last stretch
			desired = dir.normalized() * move_speed * 1.15
	# Walking: face the way it goes; in position: gun up on Rhett (aim pose, no telegraph).
	state = State.REPOSITION if desired.length() > 0.1 else State.COOLDOWN
	_state_time = 0.0
	var horizontal: Vector3 = Vector3(velocity.x, 0.0, velocity.z).move_toward(desired, 20.0 * delta)
	velocity.x = horizontal.x
	velocity.z = horizontal.z
	move_and_slide()
	_update_facing(delta, horizontal)
	_animate(delta, horizontal)


## Places it at its post at once (checkpoint resume: no walk-in).
func snap_to_post() -> void:
	_door_exit = Vector3.INF
	if post != Vector3.INF:
		global_position = post


## In position (or never sent anywhere).
func is_in_position() -> bool:
	if _door_exit != Vector3.INF:
		return false
	if post == Vector3.INF:
		return true
	return Vector2(post.x - global_position.x, post.z - global_position.z).length() < 0.6


## The fight starts: first shot telegraphs at once if it can see him.
func release() -> void:
	if not held:
		return
	held = false
	if _dead:
		return
	_door_exit = Vector3.INF
	_enter(State.AIM if (not is_melee() and _has_los()) else State.REPOSITION)


func take_hit(damage: float, point: Vector3, direction: Vector3, is_head: bool) -> bool:
	release()  # shot before the drop (shouldn't happen: the player is locked): fight back
	return super.take_hit(damage, point, direction, is_head)
