class_name TrafficLane
extends Node3D
## One lane of fast traffic along this node's local -Z, from z = 0 to z = -length.
## Vehicles (pooled VehicleProps) spawn every [member interval] seconds and drive at
## [member speed] in world time, so Surge slows them and makes crossing possible.
## Each car is a kill box: the player dies, enemies shatter. Headlight cones on the
## asphalt warn before a car arrives. See docs/specs/21-alley.md.

const MODELS: Array[String] = ["suv", "family_car", "family_car", "suv", "motorcycle", "family_car"]
const TRUCK: String = "armored_truck"
## Kill-box half extents per model (x, y, z) in metres.
const HALF: Dictionary = {
	"suv": Vector3(1.05, 0.9, 2.45),
	"family_car": Vector3(0.98, 0.8, 2.3),
	"motorcycle": Vector3(0.45, 0.75, 1.15),
	"armored_truck": Vector3(1.35, 1.5, 3.6),
}
## Half-width of the strip a car sweeps, plus a body's radius and a margin (m).
const DANGER_HALF_WIDTH: float = 2.1
const PLAYER_MASK: int = 1 << 1
const ENEMY_MASK: int = 1 << 2

@export var length: float = 160.0
@export var speed: Vector2 = Vector2(22.0, 32.0)  ## m/s, random per car.
@export var interval: Vector2 = Vector2(1.6, 4.2)  ## seconds between cars.
@export var truck_chance: float = 0.06
@export var colors: Array[Color] = [
	Color(1.0, 0.75, 0.3), Color(0.35, 0.85, 1.0), Color(1.0, 0.3, 0.75), Color(0.85, 0.85, 0.95),
	Color(0.55, 1.0, 0.6), Color(0.7, 0.45, 1.0),
]
## Cars already on the road when the level starts.
@export var prewarm: bool = true
@export var headlight_energy: float = 3.0
@export var sound: bool = true

var _cars: Array[Dictionary] = []  # {node, area, model, speed, z, horned, passed, loop}
var _pool: Dictionary = {}  # model -> Array[Dictionary]
var _timer: float = 0.0
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()

static var _lanes: Array[TrafficLane] = []


## Is [param pos] standing in any lane's path? (For enemies picking where to stand.)
static func on_road(pos: Vector3) -> bool:
	for lane: TrafficLane in _lanes:
		var l: Vector3 = lane.to_local(pos)
		if absf(l.x) < DANGER_HALF_WIDTH and l.z < 0.0 and l.z > -lane.length:
			return true
	return false


## If a car will sweep through [param pos] within [param horizon] world seconds,
## returns the horizontal direction (unit) to step out of its path; else ZERO.
static func escape_from(pos: Vector3, horizon: float = 1.6) -> Vector3:
	for lane: TrafficLane in _lanes:
		var l: Vector3 = lane.to_local(pos)
		if absf(l.x) >= DANGER_HALF_WIDTH or l.z > 2.0 or l.z < -lane.length:
			continue
		for car: Dictionary in lane._cars:
			var ahead: float = float(car["z"]) - l.z  # metres until the car's nose reaches us
			var half: float = (HALF.get(car["model"], Vector3.ONE) as Vector3).z
			if ahead > -half and ahead < float(car["speed"]) * horizon + half:
				var side: float = signf(l.x) if absf(l.x) > 0.05 else 1.0
				var out: Vector3 = lane.global_basis * Vector3(side, 0.0, 0.0)
				out.y = 0.0
				return out.normalized()
	return Vector3.ZERO


func _enter_tree() -> void:
	if not _lanes.has(self):
		_lanes.append(self)


func _exit_tree() -> void:
	_lanes.erase(self)


func _ready() -> void:
	add_to_group("dynamic")
	_rng.seed = hash(name) ^ int(global_position.x * 13.0) ^ int(global_position.z * 7.0)
	_timer = _rng.randf_range(0.0, interval.y)
	if prewarm:
		var z: float = -_rng.randf_range(4.0, 20.0)
		while z > -length + 6.0:
			var car: Dictionary = _spawn()
			car["z"] = z
			car["passed"] = true
			_place(car)
			z -= float(car["speed"]) * _rng.randf_range(interval.x, interval.y)


func _physics_process(delta: float) -> void:
	_timer -= delta
	if _timer <= 0.0:
		_timer = _rng.randf_range(interval.x, interval.y)
		_spawn()
	var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	for i: int in range(_cars.size() - 1, -1, -1):
		var car: Dictionary = _cars[i]
		car["z"] = float(car["z"]) - float(car["speed"]) * delta
		if float(car["z"]) < -length - 8.0:
			_recycle(i)
			continue
		_place(car)
		if player != null and sound:
			_car_audio(car, player)


## Number of cars currently on the lane.
func car_count() -> int:
	return _cars.size()


func _spawn() -> Dictionary:
	var model: String = TRUCK if _rng.randf() < truck_chance else MODELS[_rng.randi() % MODELS.size()]
	var car: Dictionary = _take(model)
	car["speed"] = _rng.randf_range(speed.x, speed.y) * (0.8 if model == TRUCK else 1.0)
	car["z"] = 6.0
	car["horned"] = false
	car["passed"] = false
	var node: VehicleProp = car["node"]
	node.visible = true
	(car["area"] as Area3D).monitoring = true
	_cars.append(car)
	_place(car)
	if sound:
		car["loop"] = Sfx.play_loop_3d("engine_loop", node, -16.0 if model != TRUCK else -10.0, 5.0, 60.0)
	return car


func _take(model: String) -> Dictionary:
	var free: Array = _pool.get(model, [])
	if not free.is_empty():
		return free.pop_back()
	var col: Color = colors[_rng.randi() % colors.size()]
	if model == TRUCK:
		col = Color(0.3, 0.3, 0.36)
	var node: VehicleProp = VehicleProp.create(model, col, 0.012 if model != "motorcycle" else 0.008)
	node.add_to_group("dynamic")
	add_child(node)
	# One soft spot per car throws its headlight cone on the asphalt ahead of it.
	var spot: SpotLight3D = SpotLight3D.new()
	spot.light_color = Color(1.0, 0.94, 0.8)
	spot.light_energy = headlight_energy
	spot.spot_range = 26.0
	spot.spot_angle = 24.0
	spot.spot_attenuation = 0.9
	spot.shadow_enabled = false
	spot.position = Vector3(0.0, 0.9, -HALF.get(model, Vector3.ONE).z)
	spot.rotation.x = deg_to_rad(-9.0)
	node.add_child(spot)
	var area: Area3D = Area3D.new()
	area.collision_layer = 0
	area.collision_mask = PLAYER_MASK | ENEMY_MASK
	area.monitorable = false
	var shape: CollisionShape3D = CollisionShape3D.new()
	var box: BoxShape3D = BoxShape3D.new()
	var half: Vector3 = HALF.get(model, Vector3(1, 0.9, 2.3))
	box.size = half * 2.0
	shape.shape = box
	shape.position = Vector3(0.0, half.y, 0.0)
	area.add_child(shape)
	node.add_child(area)
	var car: Dictionary = {"node": node, "area": area, "model": model}
	area.body_entered.connect(_on_hit.bind(car))
	return car


func _place(car: Dictionary) -> void:
	var node: Node3D = car["node"]
	node.position = Vector3(0.0, 0.0, float(car["z"]))


func _recycle(i: int) -> void:
	var car: Dictionary = _cars[i]
	_cars.remove_at(i)
	(car["node"] as Node3D).visible = false
	(car["area"] as Area3D).set_deferred("monitoring", false)
	if car.get("loop") != null:
		Sfx.stop_loop(car["loop"], 0.0)
		car["loop"] = null
	var model: String = car["model"]
	if not _pool.has(model):
		_pool[model] = []
	(_pool[model] as Array).append(car)


func _on_hit(body: Node3D, car: Dictionary) -> void:
	var node: Node3D = car["node"]
	if not node.visible:
		return
	var dir: Vector3 = -node.global_basis.z
	var point: Vector3 = body.global_position + Vector3.UP * 1.0
	if body.is_in_group("player"):
		if body.has_method("is_dead") and body.is_dead():
			return
		Sfx.play("crash", 0.0, 0.05)
		if body.has_method("take_damage"):
			body.call("take_damage", 999.0, point - dir * 2.0)
		var cb: CharacterBody3D = body as CharacterBody3D
		if cb != null:
			cb.velocity = dir * float(car["speed"]) * 0.6 + Vector3.UP * 4.0
	elif body.has_method("take_hit"):
		if body.has_method("is_dead") and body.call("is_dead"):
			return
		Sfx.play_at("thump", point, 2.0)
		body.call("take_hit", 9999.0, point, dir, false)


## A whoosh as the car passes the player, and a horn if the player is in its path.
func _car_audio(car: Dictionary, player: Node3D) -> void:
	var node: Node3D = car["node"]
	var local: Vector3 = to_local(player.global_position)
	var ahead: float = float(car["z"]) - local.z  # metres until the car reaches the player's z
	var spd: float = float(car["speed"])
	if not bool(car["passed"]) and ahead < spd * 0.45 and ahead > -2.0:
		car["passed"] = true
		if absf(local.x) < 14.0:
			var at: Vector3 = to_global(Vector3(0.0, 0.8, local.z))
			Sfx.play_at("car_pass", at, -2.0 if absf(local.x) < 5.0 else -7.0, 0.1, 8.0)
	if not bool(car["horned"]) and absf(local.x) < 2.2 and ahead > 4.0 and ahead < spd * 1.1:
		car["horned"] = true
		Sfx.play_at("horn", node.global_position + Vector3.UP, 0.0, 0.08, 10.0)
