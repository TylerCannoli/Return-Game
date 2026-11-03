extends StoryScript
## The Alley's story beats and tutorial cards (spec 21): Rhett's lines, the smoker's
## phone call, and a card the first time each mechanic matters. Runs beside the
## MissionDirector, skipping beats that a checkpoint resume has already passed.

var _player: Node3D


func run() -> void:
	_player = player_node()
	var cp: int = MissionDirector.checkpoint
	if cp <= 0:
		await _intro()
	if cp <= 1:
		await _courtyard()
	if cp <= 2:
		await _pistol()
	if cp <= 3:
		await _armour()
	if cp <= 4:
		await _street()
	await _until(func() -> bool: return _pos().z < -158.0)
	await say("RHETT", "The Night Market. Somebody here knows who took her.", 3.5)


func _intro() -> void:
	await wait(1.4)
	await say("RHETT", "They brought her through here.", 2.6)
	tutorial("They took your guns. Not the claw.", "[V]  Claw strike", 6.0)
	await _until(func() -> bool: return _pos().z < -11.0)
	var smoker: Node = _find("Smoker")
	if smoker != null and not bool(smoker.call("is_alert")):
		await say("THUG (PHONE)", "...nah, it's dead out here. Nobody's coming down this alley.", 3.2)
		await say("THUG (PHONE)", "Garett's paranoid. They hit the guy with a truck.", 3.0)
		await say("THUG (PHONE)", "Even Rhett doesn't walk that off.", 2.6)
	smoker = _find("Smoker")
	if smoker != null and not bool(smoker.call("is_alert")) and _dist(smoker) < 14.0:
		tutorial("He hasn't seen you. Get close.", "[X]  Execute  -  unarmoured enemies only", 7.0)
	await _until(func() -> bool: return _find("Smoker") == null)
	await wait(0.6)
	await say("RHETT", "Walked it off.", 2.0)
	tutorial("Executions restore health and refill Surge.", "", 5.0)


func _courtyard() -> void:
	await _until(func() -> bool: return _pos().x > 5.0)
	tutorial("Gunfire wakes everyone. Stay low, stay quiet.", "[CTRL]  Crouch", 6.0)


func _pistol() -> void:
	await _until(func() -> bool: return _has("pistol"))
	await wait(0.4)
	await say("RHETT", "Better.", 1.6)
	tutorial("Armed again.", "[LMB] Fire    [R] Reload    [RMB] Surge  -  short since the crash", 7.0)


func _armour() -> void:
	await _until(func() -> bool: return _armoured_near(26.0))
	tutorial("Armour blocks executions.", "Shoot it off first, then [X]", 6.0)


func _street() -> void:
	await _until(func() -> bool: return _pos().z < -84.5)
	tutorial("Traffic kills. Enemies too.", "Time the gaps  -  or hold [RMB] to Surge", 6.5)


# --- helpers ---------------------------------------------------------------------

func tutorial(title: String, keys: String, seconds: float) -> void:
	GameEvents.tutorial_shown.emit(title, keys, seconds)


func _until(cond: Callable) -> void:
	while not cond.call():
		await get_tree().process_frame


func _pos() -> Vector3:
	return _player.global_position if is_instance_valid(_player) else Vector3.ZERO


func _dist(n: Node) -> float:
	return (n as Node3D).global_position.distance_to(_pos())


func _find(n: String) -> Node:
	var found: Node = get_tree().current_scene.find_child(n, true, false)
	if found == null or found.is_queued_for_deletion() or (found.has_method("is_dead") and found.call("is_dead")):
		return null
	return found


func _has(weapon: String) -> bool:
	var a: Arsenal = get_tree().get_first_node_in_group("arsenal") as Arsenal
	return a != null and a.has_weapon(weapon)


func _armoured_near(r: float) -> bool:
	for e: Node in get_tree().get_nodes_in_group("enemies"):
		if e.has_method("armor_pieces") and not (e.call("armor_pieces") as Array).is_empty() \
				and (e as Node3D).global_position.distance_to(_pos()) < r:
			return true
	return false
