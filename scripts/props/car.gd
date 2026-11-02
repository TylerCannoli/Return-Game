class_name NeonCar
extends StaticBody3D
## Family car built from neon boxes, with an interior (seen from the driver's
## seat). Faces -Z. Markers: driver_eye, back_seat, door_point.

@export var body_color: Color = Color(0.5, 0.89, 0.77)
@export var trim_color: Color = Color(0.55, 0.6, 0.78)
@export var collide: bool = true
@export var lights_on: bool = true

var driver_eye: Marker3D
var back_seat: Marker3D
var door_point: Marker3D
var body: Node3D  ## Everything visual (the rollover rotates this).


func _ready() -> void:
	collision_layer = 1 if collide else 0
	collision_mask = 0
	body = Node3D.new()
	body.name = "Body"
	add_child(body)
	var c: Color = body_color
	var t: Color = trim_color
	# name, size, position, rotation (deg), colour, glow
	var parts: Array = [
		["Lower", Vector3(1.9, 0.75, 4.4), Vector3(0, 0.25, 0), Vector3.ZERO, c, false],
		["Roof", Vector3(1.7, 0.06, 2.0), Vector3(0, 1.48, 0.15), Vector3.ZERO, c, false],
		["PillarAL", Vector3(0.07, 0.62, 0.07), Vector3(-0.82, 1.0, -0.98), Vector3(-35, 0, 0), c, false],
		["PillarAR", Vector3(0.07, 0.62, 0.07), Vector3(0.82, 1.0, -0.98), Vector3(-35, 0, 0), c, false],
		["PillarBL", Vector3(0.07, 0.48, 0.07), Vector3(-0.82, 1.0, 0.25), Vector3.ZERO, c, false],
		["PillarBR", Vector3(0.07, 0.48, 0.07), Vector3(0.82, 1.0, 0.25), Vector3.ZERO, c, false],
		["PillarCL", Vector3(0.07, 0.6, 0.07), Vector3(-0.82, 1.0, 1.32), Vector3(35, 0, 0), c, false],
		["PillarCR", Vector3(0.07, 0.6, 0.07), Vector3(0.82, 1.0, 1.32), Vector3(35, 0, 0), c, false],
		["Dash", Vector3(1.7, 0.28, 0.45), Vector3(0, 0.9, -0.95), Vector3.ZERO, t, false],
		["DashGlow", Vector3(0.5, 0.12, 0.02), Vector3(-0.4, 1.0, -0.72), Vector3(-20, 0, 0), Color(0.5, 0.9, 1.0), true],
		["Radio", Vector3(0.3, 0.1, 0.02), Vector3(0.05, 0.98, -0.72), Vector3(-20, 0, 0), Color(1.0, 0.8, 0.4), true],
		["SeatDL", Vector3(0.55, 0.3, 0.55), Vector3(-0.42, 0.45, -0.1), Vector3.ZERO, t, false],
		["BackDL", Vector3(0.55, 0.62, 0.1), Vector3(-0.42, 0.75, 0.2), Vector3(-10, 0, 0), t, false],
		["SeatPR", Vector3(0.55, 0.3, 0.55), Vector3(0.42, 0.45, -0.1), Vector3.ZERO, t, false],
		["BackPR", Vector3(0.55, 0.62, 0.1), Vector3(0.42, 0.75, 0.2), Vector3(-10, 0, 0), t, false],
		["Bench", Vector3(1.5, 0.3, 0.55), Vector3(0, 0.45, 0.85), Vector3.ZERO, t, false],
		["BenchBack", Vector3(1.5, 0.62, 0.1), Vector3(0, 0.75, 1.15), Vector3(-10, 0, 0), t, false],
		["HeadlightL", Vector3(0.45, 0.12, 0.04), Vector3(-0.6, 0.72, -2.21), Vector3.ZERO, Color(1, 0.95, 0.8), true],
		["HeadlightR", Vector3(0.45, 0.12, 0.04), Vector3(0.6, 0.72, -2.21), Vector3.ZERO, Color(1, 0.95, 0.8), true],
		["Taillight", Vector3(1.6, 0.08, 0.04), Vector3(0, 0.8, 2.21), Vector3.ZERO, Color(1, 0.2, 0.25), true],
		["Mirror", Vector3(0.25, 0.07, 0.02), Vector3(0, 1.38, -0.75), Vector3.ZERO, t, false],
	]
	for p: Array in parts:
		if not lights_on and p[5]:
			continue
		var box: BoxMesh = BoxMesh.new()
		box.size = p[1]
		var mat: Material = NeonParts.LINE_MATERIAL if p[5] else null
		# Thin lines: the interior is right in front of the camera.
		var part: Node3D = NeonParts.create(box, p[4], 0.006, mat)
		part.name = p[0]
		part.position = p[2] + Vector3(0, p[1].y * 0.5, 0)
		part.rotation_degrees = p[3]
		body.add_child(part)
	_add_wheel_ring(Vector3(-0.42, 1.05, -0.62))
	for wx: float in [-0.95, 0.95]:
		for wz: float in [-1.35, 1.35]:
			var w: CylinderMesh = CylinderMesh.new()
			w.top_radius = 0.34
			w.bottom_radius = 0.34
			w.height = 0.25
			w.radial_segments = 8
			w.rings = 1
			var wheel: Node3D = NeonParts.create(NeonParts.flatten(w), t, 0.012)
			wheel.position = Vector3(wx, 0.34, wz)
			wheel.rotation.z = PI * 0.5
			body.add_child(wheel)
	driver_eye = _marker("DriverEye", Vector3(-0.42, 1.28, 0.0))
	back_seat = _marker("BackSeat", Vector3(0.42, 0.75, 0.85))
	door_point = _marker("DoorPoint", Vector3(-1.5, 0.0, -0.1))
	if collide:
		var shape: CollisionShape3D = CollisionShape3D.new()
		var bs: BoxShape3D = BoxShape3D.new()
		bs.size = Vector3(1.9, 1.5, 4.4)
		shape.shape = bs
		shape.position.y = 0.75
		add_child(shape)


func _marker(n: String, pos: Vector3) -> Marker3D:
	var m: Marker3D = Marker3D.new()
	m.name = n
	m.position = pos
	body.add_child(m)
	return m


func _add_wheel_ring(centre: Vector3) -> void:
	var ring: Node3D = Node3D.new()
	ring.position = centre
	ring.rotation.x = deg_to_rad(-62.0)
	body.add_child(ring)
	for i: int in 10:
		var seg: BoxMesh = BoxMesh.new()
		seg.size = Vector3(0.12, 0.03, 0.03)
		var s: Node3D = NeonParts.create(seg, trim_color, 0.004)
		var a: float = i * TAU / 10.0
		s.position = Vector3(cos(a), 0, sin(a)) * 0.19
		s.rotation.y = -a + PI * 0.5
		ring.add_child(s)
	var spoke: BoxMesh = BoxMesh.new()
	spoke.size = Vector3(0.36, 0.025, 0.03)
	ring.add_child(NeonParts.create(spoke, trim_color, 0.004))
