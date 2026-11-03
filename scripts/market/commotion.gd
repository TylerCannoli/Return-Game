class_name Commotion
extends Node3D
## "When shit hits the fan" for one area of the market (spec 22). Calm until Rhett
## fires a gun inside [member bounds], hurts or kills someone there, one of the
## neutral Silva men is alerted, or a story beat calls [method kick_off]. Then, once:
## the crowds panic and flee, the Silva squads turn hostile (Squad.start), the
## bystander gunmen run (Grunt.provoke), the door encounters start, the speakers cut.

signal kicked_off(from: Vector3)

## World-space box this commotion listens in.
@export var bounds: AABB = AABB(Vector3(-20, -2, -20), Vector3(40, 12, 40))
@export var crowds: Array[NodePath] = []
## Squads of neutral Silva men (they turn hostile).
@export var squads: Array[NodePath] = []
## Grunts, or nodes whose Grunt children are bystanders (they run).
@export var bystanders: Array[NodePath] = []
## WaveSpawners (SpawnDoors) started on the kick-off.
@export var encounters: Array[NodePath] = []
## Nodes with stop() (SpeakerMusic) called on the kick-off.
@export var speakers: Array[NodePath] = []

var is_kicked_off: bool = false


func _ready() -> void:
	GameEvents.noise_made.connect(_on_noise)
	GameEvents.enemy_killed.connect(_on_killed)


func _on_noise(pos: Vector3, _radius: float) -> void:
	if bounds.has_point(pos):
		kick_off(pos)


func _on_killed(e: Node3D) -> void:
	if is_instance_valid(e) and e.is_inside_tree() and bounds.has_point(e.global_position):
		kick_off(e.global_position)


func _physics_process(_delta: float) -> void:
	if is_kicked_off:
		set_physics_process(false)
		return
	for sp: NodePath in squads:
		var s: Node = get_node_or_null(sp)
		if s != null and s.has_method("is_alerted") and s.call("is_alerted"):
			kick_off(_player_pos())
			return
	for g: Grunt in _bystander_grunts():
		if not g.is_neutral():
			kick_off(g.global_position)
			return


## It kicks off (once).
func kick_off(from: Vector3 = Vector3.INF) -> void:
	if is_kicked_off:
		return
	is_kicked_off = true
	if from == Vector3.INF:
		from = _player_pos()
	for cp: NodePath in crowds:
		var c: Crowd = get_node_or_null(cp) as Crowd
		if c != null:
			c.panic(from)
	for sp: NodePath in squads:
		var s: Node = get_node_or_null(sp)
		if s != null and s.has_method("start"):
			s.call("start")
	for g: Grunt in _bystander_grunts():
		g.provoke()
	for ep: NodePath in encounters:
		var e: Node = get_node_or_null(ep)
		if e != null and e.has_method("start"):
			e.call("start")
	for spk: NodePath in speakers:
		var n: Node = get_node_or_null(spk)
		if n != null and n.has_method("stop"):
			n.call("stop")
	kicked_off.emit(from)


func _bystander_grunts() -> Array[Grunt]:
	var out: Array[Grunt] = []
	for bp: NodePath in bystanders:
		var n: Node = get_node_or_null(bp)
		if n == null:
			continue
		if n is Grunt:
			out.append(n)
		for c: Node in n.get_children():
			if c is Grunt:
				out.append(c)
	return out


func _player_pos() -> Vector3:
	var p: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	return p.global_position if p != null else global_position
