class_name WaveSpawner
extends Node3D
## Spawns waves of enemies at Marker3D children, furthest from the player first.
## See docs/specs/06-combat-loop.md.

const SPARKS_SCENE: PackedScene = preload("res://scenes/combat/impact_sparks.tscn")

@export var enemy_scene: PackedScene = preload("res://scenes/enemies/grunt.tscn")
@export var waves: Array[int] = [2, 3, 4]
@export var first_delay: float = 1.5
@export var between_delay: float = 2.5
@export var min_player_distance: float = 6.0
@export var autostart: bool = true

var wave_index: int = -1
var _alive: Array[Node3D] = []
var _timer: float = 0.0
var _waiting: bool = false
var _done: bool = false


func _ready() -> void:
	if autostart:
		_schedule(first_delay)


func _physics_process(delta: float) -> void:
	if _done or not _waiting:
		return
	_timer -= delta
	if _timer <= 0.0:
		_waiting = false
		_spawn_next_wave()


func alive_count() -> int:
	return _alive.size()


func _schedule(delay: float) -> void:
	_timer = delay
	_waiting = true


func _spawn_next_wave() -> void:
	wave_index += 1
	GameEvents.wave_changed.emit(wave_index + 1, waves.size())
	var points: Array[Marker3D] = _sorted_points()
	var count: int = waves[wave_index]
	for i: int in count:
		var point: Marker3D = points[i % points.size()]
		var enemy: Node3D = enemy_scene.instantiate()
		get_parent().add_child(enemy)
		enemy.global_position = point.global_position + Vector3(randf_range(-0.5, 0.5), 0.0, randf_range(-0.5, 0.5))
		_alive.append(enemy)
		enemy.tree_exited.connect(_on_enemy_gone.bind(enemy))
		var sparks: ImpactSparks = SPARKS_SCENE.instantiate()
		get_parent().add_child(sparks)
		sparks.amount = 24
		sparks.setup(point.global_position + Vector3.UP * 0.9, Vector3.UP, Color(1.0, 0.5, 0.2) * 1.5)
		Sfx.play_at("spawn", point.global_position + Vector3.UP, -4.0)


func _on_enemy_gone(enemy: Node3D) -> void:
	_alive.erase(enemy)
	if not _alive.is_empty() or _done or not is_inside_tree():
		return
	if wave_index + 1 >= waves.size():
		_done = true
		GameEvents.room_cleared.emit()
	else:
		_schedule(between_delay)


func _sorted_points() -> Array[Marker3D]:
	var points: Array[Marker3D] = []
	for c: Node in get_children():
		if c is Marker3D:
			points.append(c)
	var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	if player != null:
		var p: Vector3 = player.global_position
		points.sort_custom(func(a: Marker3D, b: Marker3D) -> bool:
			return a.global_position.distance_squared_to(p) > b.global_position.distance_squared_to(p))
		var far: Array[Marker3D] = points.filter(func(m: Marker3D) -> bool:
			return m.global_position.distance_to(p) >= min_player_distance)
		if not far.is_empty():
			return far
	return points
