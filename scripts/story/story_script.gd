class_name StoryScript
extends Node
## Base class for scripted story sequences. Override run(); use the awaitable
## helpers. Real time throughout. Set `autoplay` for headless tests: prompts
## auto-confirm and the player is moved to each interaction point.

## Headless tests: auto-confirm interactions.
static var autoplay: bool = false
## Speed-up for autoplay runs (waits are divided by this).
static var autoplay_speed: float = 1.0

signal finished


func _ready() -> void:
	_start.call_deferred()


func _start() -> void:
	await run()
	finished.emit()


## Override in a scene's script.
func run() -> void:
	pass


func wait(seconds: float) -> void:
	var s: float = seconds / (autoplay_speed if autoplay else 1.0)
	await get_tree().create_timer(maxf(s, 0.0), true, false, true).timeout


## Shows a subtitle and waits long enough to read it.
func say(speaker: String, text: String, seconds: float = -1.0) -> void:
	var t: float = seconds if seconds > 0.0 else 1.3 + text.length() * 0.055
	Story.say(speaker, text, t)
	await wait(t + 0.25)


func objective(text: String, at: Vector3 = Vector3.INF) -> void:
	GameEvents.objective_changed.emit(text, at != Vector3.INF, at if at != Vector3.INF else Vector3.ZERO)


func clear_objective() -> void:
	GameEvents.objective_changed.emit("", false, Vector3.ZERO)


## Waits until the player is within `radius` of `at` and presses interact.
func interact(at: Vector3, radius: float, prompt: String) -> void:
	var player: Node3D = player_node()
	while true:
		if autoplay and player != null:
			player.global_position = at + (player.global_position - at).normalized() * minf(radius * 0.5, 1.0)
		var near: bool = player != null and _flat_distance(player.global_position, at) <= radius
		Story.set_prompt("[E]  " + prompt if near else "")
		if near and (autoplay or Input.is_action_just_pressed("interact")):
			break
		await get_tree().process_frame
	Story.set_prompt("")


## Waits until the player is within `radius` of `at`.
func reach(at: Vector3, radius: float) -> void:
	var player: Node3D = player_node()
	while player == null or _flat_distance(player.global_position, at) > radius:
		if autoplay and player != null:
			player.global_position = at
		await get_tree().process_frame


func fade_in(seconds: float = 1.2) -> void:
	await Story.fade_to(0.0, seconds / (autoplay_speed if autoplay else 1.0))


func fade_out(seconds: float = 1.0) -> void:
	await Story.fade_to(1.0, seconds / (autoplay_speed if autoplay else 1.0))


## Fades out and loads another scene (the next scene's script fades back in).
func go_to(scene_path: String, fade_seconds: float = 1.0) -> void:
	await fade_out(fade_seconds)
	Story.reset()
	Surge.reset()
	get_tree().change_scene_to_file(scene_path)


## Plays a music slot (assets/audio/music/<slot>.ogg; missing = silence), crossfading.
func music(slot: String, fade: float = 2.0) -> void:
	Music.play(slot, fade)


func stop_music(fade: float = 1.5) -> void:
	Music.stop(fade)


## Sets the scene's ambience bed ("" = silence).
func ambience(bed: String, fade: float = 2.0) -> void:
	Ambience.set_default(bed, fade)


func player_node() -> Node3D:
	return get_tree().get_first_node_in_group("player") as Node3D


static func _flat_distance(a: Vector3, b: Vector3) -> float:
	return Vector2(a.x - b.x, a.z - b.z).length()
