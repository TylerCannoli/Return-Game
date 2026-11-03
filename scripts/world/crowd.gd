class_name Crowd
extends Node3D
## A cheap crowd of civilians (spec 22): [CrowdPerson] children plus a small lane
## graph ([member points] joined by [member links]) that walkers wander and that
## everyone runs along to an exit ([member exits]) when it panics.
##
## One loop ticks every person, at a rate that drops with distance and when off
## screen (60 Hz up close, 30 / 20 / 12 Hz beyond 10 / 22 / 40 m, 8 Hz off screen, not
## at all beyond [member freeze_distance]); the skipped time is carried so walkers and
## dancers stay in step. All in world time (Surge slows the crowd).
##
## Panic: [method panic] (a Commotion calls it), or by itself on a gunshot
## (GameEvents.noise_made) within [member hear_radius] of a person, or a kill nearby.

signal panicked(from: Vector3)
## Everyone has fled (or stays put).
signal cleared

@export var points: PackedVector3Array = PackedVector3Array()
## Pairs of point indices.
@export var links: PackedInt32Array = PackedInt32Array()
## Point indices people vanish at when fleeing.
@export var exits: PackedInt32Array = PackedInt32Array()
## Panics by itself when a gunshot is heard this close to anyone (0 = only via panic()).
@export var hear_radius: float = 0.0
@export var freeze_distance: float = 60.0
## Updates per second for people within 10 m on screen (further and off-screen ones
## update at 30 / 20 / 12 / 8 per second).
@export var near_rate: float = 60.0

var people: Array[CrowdPerson] = []
var is_panicked: bool = false
## The player's position this frame (Vector3.INF if none), for walkers giving way.
var player_pos: Vector3 = Vector3.INF

var _adj: Array = []  ## Per point: PackedInt32Array of neighbours.
var _dist: Array = []  ## [i][j] path length.
var _next: Array = []  ## [i][j] next point on the shortest path.
var _acc: PackedFloat32Array = PackedFloat32Array()
var _cleared: bool = false


func _ready() -> void:
	_build_graph()
	for c: Node in get_children():
		if c is CrowdPerson:
			var p: CrowdPerson = c
			people.append(p)
			p.setup(self)
			p.gone.connect(_on_gone)
	_acc.resize(people.size())
	if hear_radius > 0.0:
		GameEvents.noise_made.connect(_on_noise)


func _process(delta: float) -> void:
	var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	player_pos = player.global_position if player != null else Vector3.INF
	var cam: Camera3D = get_viewport().get_camera_3d()
	var cam_pos: Vector3 = cam.global_position if cam != null else player_pos
	var far2: float = freeze_distance * freeze_distance
	for i: int in people.size():
		var p: CrowdPerson = people[i]
		if p.mode == CrowdPerson.Mode.GONE:
			continue
		_acc[i] += delta
		var rate: float = near_rate
		if cam != null:
			var pos: Vector3 = p.global_position
			var d2: float = cam_pos.distance_squared_to(pos)
			if d2 > far2 and p.mode != CrowdPerson.Mode.FLEE:
				_acc[i] = 0.0
				continue
			if not cam.is_position_in_frustum(pos + Vector3.UP):
				rate = near_rate if d2 < 9.0 else 8.0
			elif d2 > 40.0 * 40.0:
				rate = 12.0
			elif d2 > 22.0 * 22.0:
				rate = 20.0
			elif d2 > 10.0 * 10.0:
				rate = 30.0
		if _acc[i] < 1.0 / rate:
			continue
		p.tick(minf(_acc[i], 0.25))
		_acc[i] = 0.0


## Everyone runs for the exits, away from [param from] (staggered reactions).
func panic(from: Vector3) -> void:
	if is_panicked:
		return
	is_panicked = true
	for p: CrowdPerson in people:
		if p.mode == CrowdPerson.Mode.GONE:
			continue
		var d: float = p.global_position.distance_to(from)
		var delay: float = clampf(d * 0.025, 0.0, 0.8) + randf_range(0.05, 0.5)
		p.flee(flee_path(p.global_position, from), delay)
	panicked.emit(from)
	_check_cleared()


## People still standing around (not fled).
func remaining() -> int:
	var n: int = 0
	for p: CrowdPerson in people:
		if p.mode != CrowdPerson.Mode.GONE and not p.stays:
			n += 1
	return n


## World points from [param at] to the best exit away from [param threat].
func flee_path(at: Vector3, threat: Vector3) -> PackedVector3Array:
	var out: PackedVector3Array = PackedVector3Array()
	if points.is_empty() or exits.is_empty():
		var away: Vector3 = at - threat
		away.y = 0.0
		out.append(at + (away.normalized() if away.length() > 0.1 else Vector3.FORWARD) * 25.0)
		return out
	var start: int = nearest(at)
	var best: int = -1
	var best_score: float = INF
	for e: int in exits:
		var len_: float = float(_dist[start][e])
		if len_ == INF:
			continue
		var score: float = len_ - 0.8 * Vector2(points[e].x - threat.x, points[e].z - threat.z).length()
		# Don't run past the threat to get there.
		if threat.distance_to(points[start]) < at.distance_to(points[start]) and len_ > 0.0:
			score += 5.0
		if score < best_score:
			best_score = score
			best = e
	if best < 0:
		best = exits[0]
	var jitter: Vector3 = Vector3(randf_range(-0.8, 0.8), 0.0, randf_range(-0.8, 0.8))
	var n: int = start
	out.append(points[n] + jitter)
	var guard: int = 0
	while n != best and guard < 64:
		n = int(_next[n][best])
		if n < 0:
			break
		out.append(points[n] + jitter)
		guard += 1
	return out


func nearest(at: Vector3) -> int:
	var best: int = 0
	var best_d: float = INF
	for i: int in points.size():
		var d: float = Vector2(points[i].x - at.x, points[i].z - at.z).length_squared()
		if d < best_d:
			best_d = d
			best = i
	return best


## Where a walker at [param at] (coming from [param prev]) goes next.
func next_wander(at: int, prev: int, rng: RandomNumberGenerator) -> int:
	var nb: PackedInt32Array = _adj[at]
	if nb.is_empty():
		return at
	var options: Array[int] = []
	for n: int in nb:
		if n != prev and not exits.has(n):
			options.append(n)
	if options.is_empty():
		for n: int in nb:
			if not exits.has(n):
				options.append(n)
	if options.is_empty():
		return prev if prev >= 0 else nb[0]
	return options[rng.randi_range(0, options.size() - 1)]


func _build_graph() -> void:
	var n: int = points.size()
	_adj.clear()
	_dist.clear()
	_next.clear()
	for i: int in n:
		_adj.append(PackedInt32Array())
		var row: Array = []
		var nrow: Array = []
		row.resize(n)
		nrow.resize(n)
		row.fill(INF)
		nrow.fill(-1)
		row[i] = 0.0
		nrow[i] = i
		_dist.append(row)
		_next.append(nrow)
	for k: int in range(0, links.size() - 1, 2):
		var a: int = links[k]
		var b: int = links[k + 1]
		if a >= n or b >= n:
			continue
		var adj_a: PackedInt32Array = _adj[a]  # packed arrays are values: write back
		adj_a.append(b)
		_adj[a] = adj_a
		var adj_b: PackedInt32Array = _adj[b]
		adj_b.append(a)
		_adj[b] = adj_b
		var d: float = points[a].distance_to(points[b])
		_dist[a][b] = d
		_dist[b][a] = d
		_next[a][b] = b
		_next[b][a] = a
	# Floyd-Warshall: the graphs are small (dozens of points).
	for k: int in n:
		for i: int in n:
			var dik: float = _dist[i][k]
			if dik == INF:
				continue
			for j: int in n:
				var alt: float = dik + float(_dist[k][j])
				if alt < float(_dist[i][j]):
					_dist[i][j] = alt
					_next[i][j] = _next[i][k]


func _on_noise(pos: Vector3, radius: float) -> void:
	if is_panicked:
		return
	var r: float = minf(radius, hear_radius)
	for p: CrowdPerson in people:
		if p.mode != CrowdPerson.Mode.GONE and p.global_position.distance_to(pos) <= r:
			panic(pos)
			return


func _on_gone(_p: CrowdPerson) -> void:
	_check_cleared()


func _check_cleared() -> void:
	if is_panicked and not _cleared and remaining() == 0:
		_cleared = true
		cleared.emit()
