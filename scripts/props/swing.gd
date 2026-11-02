class_name Swing
extends StaticBody3D
## Swing set with one pendulum seat. push() adds energy; world time.
## Children are built in code; `seat_marker` is where a rider sits.

@export var color: Color = Color(1.0, 0.78, 0.38)
@export var bar_height: float = 2.6
@export var damping: float = 0.25
@export var push_strength: float = 1.1

var seat_marker: Marker3D
var push_point: Vector3
var _pivot: Node3D
var _angle: float = 0.0
var _vel: float = 0.0


func _ready() -> void:
	for sx: float in [-1.4, 1.4]:
		for sz: float in [-0.7, 0.7]:
			var post: BoxMesh = BoxMesh.new()
			post.size = Vector3(0.1, bar_height * 1.05, 0.1)
			var p: Node3D = NeonParts.create(post, color, 0.015)
			p.position = Vector3(sx, bar_height * 0.5, sz * 0.5)
			p.rotation.x = sz * 0.25
			add_child(p)
	var bar: BoxMesh = BoxMesh.new()
	bar.size = Vector3(3.0, 0.1, 0.1)
	var b: Node3D = NeonParts.create(bar, color, 0.015)
	b.position.y = bar_height
	add_child(b)
	_pivot = Node3D.new()
	_pivot.position.y = bar_height
	add_child(_pivot)
	for cx: float in [-0.25, 0.25]:
		var chain: BoxMesh = BoxMesh.new()
		chain.size = Vector3(0.02, bar_height - 0.55, 0.02)
		var c: Node3D = NeonParts.create(chain, Color(1, 1, 1), 0.006)
		c.position = Vector3(cx, -(bar_height - 0.55) * 0.5, 0)
		_pivot.add_child(c)
	var seat: BoxMesh = BoxMesh.new()
	seat.size = Vector3(0.6, 0.05, 0.3)
	var s: Node3D = NeonParts.create(seat, color, 0.012)
	s.position.y = -(bar_height - 0.55)
	_pivot.add_child(s)
	seat_marker = Marker3D.new()
	seat_marker.position = Vector3(0, -(bar_height - 0.55) + 0.03, 0)
	_pivot.add_child(seat_marker)
	push_point = global_position + global_basis * Vector3(0, 0, 1.6)
	for sx: float in [-1.4, 1.4]:
		var shape: CollisionShape3D = CollisionShape3D.new()
		var bs: BoxShape3D = BoxShape3D.new()
		bs.size = Vector3(0.2, bar_height, 0.9)
		shape.shape = bs
		shape.position = Vector3(sx, bar_height * 0.5, 0)
		add_child(shape)


func push() -> void:
	_vel += push_strength
	Sfx.play_at("hit", seat_marker.global_position, -10.0, 0.2)


func _physics_process(delta: float) -> void:
	var g: float = 9.8 / (bar_height - 0.55)
	_vel += -g * sin(_angle) * delta
	_vel *= 1.0 - damping * delta
	_angle = clampf(_angle + _vel * delta, -1.2, 1.2)
	_pivot.rotation.x = _angle
