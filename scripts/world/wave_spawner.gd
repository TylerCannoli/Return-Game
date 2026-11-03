class_name WaveSpawner
extends Node3D
## Spawns waves of enemies at Marker3D children, furthest from the player first.
## Starts on ready ([member autostart]) or when the player enters a child Area3D
## named "Trigger".
## See docs/specs/06-combat-loop.md.

const SPARKS_SCENE: PackedScene = preload("res://scenes/combat/impact_sparks.tscn")

@export var enemy_scene: PackedScene = preload("res://scenes/enemies/grunt.tscn")
@export var waves: Array[int] = [2, 3, 4]
@export var first_delay: float = 1.5
@export var between_delay: float = 2.5
@export var min_player_distance: float = 6.0
@export var autostart: bool = true
## World seconds between enemies of one wave (0 = all at once). With SpawnDoors this
## makes them file out of the doors one after another (spec 21).
@export var stagger: float = 0.0
## Route direction (world, XZ). When set, only spawn points at least
## [member min_ahead] metres ahead of the player along it are used, so enemies come
## from in front (spec 21). Zero = off.
@export var route_forward: Vector3 = Vector3.ZERO
@export var min_ahead: float = 4.0
## Colour applied to spawned enemies (alpha 0 = keep the enemy's default).
@export var enemy_color: Color = Color(0, 0, 0, 0)
## Health applied to spawned enemies (0 = keep the enemy's default).
@export var enemy_health: float = 0.0

@export_group("Tiers")
## Relative odds of each Grunt variant ("grunt", "armored", "heavy") per spawn.
## See docs/specs/13-gear-armour.md.
@export var variant_weights: Dictionary[String, float] = {"grunt": 3.0, "armored": 1.0}
## First wave (0-based) that may contain heavies.
@export var heavy_from_wave: int = 1
## Most heavies in one wave.
@export var max_heavy_per_wave: int = 1

## Chance that a plain grunt spawns as a melee thug (pipe or knife, spec 21).
@export_range(0.0, 1.0) var melee_chance: float = 0.0

@export_group("Fear")
## Radio chatter subtitled when the encounter starts (Chatter format:
## "SPEAKER|text" or "text" said by [member chatter_speaker]). Empty = silent.
@export var on_start_lines: Array[String] = []
@export var chatter_speaker: String = "RADIO"
## In the last wave, once the squad is down to [member flee_when_left] or fewer,
## each remaining plain grunt breaks and runs with this chance (0 = never).
## Fleeing grunts stop counting toward the clear. docs/specs/09-prologue-complex.md.
@export_range(0.0, 1.0) var flee_chance: float = 0.0
@export var flee_when_left: int = 1

var wave_index: int = -1
var _alive: Array[Node3D] = []
var _timer: float = 0.0
var _waiting: bool = false
var _done: bool = false
var _started: bool = false
var _breaking: bool = false
var _queue: Array[Dictionary] = []  # staggered spawns still to come: {point, variant}
var _queue_t: float = 0.0


func _ready() -> void:
	var trigger: Area3D = get_node_or_null("Trigger") as Area3D
	if trigger != null:
		trigger.collision_layer = 0
		trigger.collision_mask = 1 << 1  # player
		trigger.monitorable = false
		trigger.body_entered.connect(func(body: Node3D) -> void:
			if body.is_in_group("player"):
				start())
	if autostart:
		start()


## Begins the encounter (once).
func start() -> void:
	if _started:
		return
	_started = true
	_schedule(first_delay)
	GameEvents.encounter_started.emit.call_deferred()
	Chatter.play(self, on_start_lines, chatter_speaker)


func is_done() -> bool:
	return _done


## Marks the encounter as already cleared (checkpoint resume): never spawns.
func mark_done() -> void:
	_queue.clear()
	_started = true
	_done = true
	_waiting = false


func _physics_process(delta: float) -> void:
	if not _queue.is_empty():
		_queue_t -= delta
		if _queue_t <= 0.0:
			var job: Dictionary = _queue.pop_front()
			_spawn_one(job["point"], job["variant"])
			_queue_t = stagger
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
	var heavies: int = 0
	for i: int in count:
		var point: Marker3D = points[i % points.size()]
		var v: String = pick_variant(wave_index, heavies, randf())
		if v == "heavy":
			heavies += 1
		if stagger > 0.0:
			_queue.append({"point": point, "variant": v})
		else:
			_spawn_one(point, v)
	_queue_t = 0.0


func _spawn_one(point: Marker3D, v: String) -> void:
	var enemy: Node3D = enemy_scene.instantiate()
	if "variant" in enemy:
		enemy.set("variant", v)
		if flee_chance > 0.0 and v == "grunt" and "can_flee" in enemy:
			enemy.set("can_flee", true)
		if melee_chance > 0.0 and v == "grunt" and "weapon_kind" in enemy and randf() < melee_chance:
			enemy.set("weapon_kind", "pipe" if randf() < 0.6 else "knife")
	if enemy_color.a > 0.0 and "faction_color" in enemy:
		enemy.set("faction_color", enemy_color)
	if enemy_health > 0.0 and "max_health" in enemy:
		enemy.set("max_health", enemy_health)
	get_parent().add_child(enemy)
	_alive.append(enemy)
	enemy.tree_exited.connect(_on_enemy_gone.bind(enemy))
	if enemy.has_signal("fled"):
		enemy.connect("fled", func(_e: Node) -> void: _on_enemy_gone(enemy))
	if point.has_method("emerge"):
		point.call("emerge", enemy)  # out of a door: no spawn flash
		return
	enemy.global_position = point.global_position + Vector3(randf_range(-0.5, 0.5), 0.0, randf_range(-0.5, 0.5))
	var sparks: ImpactSparks = SPARKS_SCENE.instantiate()
	get_parent().add_child(sparks)
	sparks.amount = 24
	var spark_color: Color = enemy_color if enemy_color.a > 0.0 else Color(1.0, 0.5, 0.2)
	sparks.setup(point.global_position + Vector3.UP * 0.9, Vector3.UP, spark_color * 1.5)
	Sfx.play_at("spawn", point.global_position + Vector3.UP, -4.0)


## Weighted tier pick for one spawn. [param roll] is uniform in [0, 1).
## Heavies are skipped before [member heavy_from_wave] and past
## [member max_heavy_per_wave] (their weight is dropped from the draw).
func pick_variant(wave: int, heavies_in_wave: int, roll: float) -> String:
	var allow_heavy: bool = wave >= heavy_from_wave and heavies_in_wave < max_heavy_per_wave
	var total: float = 0.0
	for v: String in variant_weights:
		if v != "heavy" or allow_heavy:
			total += maxf(variant_weights[v], 0.0)
	if total <= 0.0:
		return "grunt"
	var t: float = roll * total
	for v: String in variant_weights:
		if v == "heavy" and not allow_heavy:
			continue
		t -= maxf(variant_weights[v], 0.0)
		if t < 0.0:
			return v
	return "grunt"


## An enemy died, despawned or fled: it no longer counts toward the clear.
func _on_enemy_gone(enemy: Node3D) -> void:
	if not _alive.has(enemy):
		return
	_alive.erase(enemy)
	if not _done and is_inside_tree():
		_maybe_break()
	if not _alive.is_empty() or not _queue.is_empty() or _done or not is_inside_tree():
		return
	if wave_index + 1 >= waves.size():
		_done = true
		GameEvents.encounter_cleared.emit()
	else:
		_schedule(between_delay)


## Last wave, squad nearly gone: the survivors may run (see [member flee_chance]).
func _maybe_break() -> void:
	if _breaking or flee_chance <= 0.0 or wave_index + 1 < waves.size() or _alive.size() > flee_when_left:
		return
	_breaking = true
	for e: Node3D in _alive.duplicate():
		if is_instance_valid(e) and e.get("can_flee") == true and e.has_method("flee") and randf() < flee_chance:
			e.call("flee")
	_breaking = false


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
		if route_forward != Vector3.ZERO:
			var fwd: Vector3 = Vector3(route_forward.x, 0.0, route_forward.z).normalized()
			var ahead: Array[Marker3D] = far.filter(func(m: Marker3D) -> bool:
				return (m.global_position - p).dot(fwd) >= min_ahead)
			if not ahead.is_empty():
				return ahead
		if not far.is_empty():
			return far
	return points
