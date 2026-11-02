class_name NeonTree
extends StaticBody3D
## Faceted low-poly tree: trunk + stacked cone canopies, neon edges.

@export var height: float = 5.0
@export var canopy_color: Color = Color(0.5, 0.89, 0.77)
@export var trunk_color: Color = Color(1.0, 0.78, 0.38)
@export var tiers: int = 2



func _ready() -> void:
	var trunk_h: float = height * 0.35
	_add(_cone(0.14, 0.22, trunk_h, 5), Vector3(0, trunk_h * 0.5, 0), trunk_color)
	for i: int in tiers:
		var r: float = height * (0.32 - i * 0.07)
		var h: float = height * (0.42 - i * 0.06)
		var y: float = trunk_h * 0.8 + i * h * 0.55 + h * 0.5
		_add(_cone(0.0, r, h, 6), Vector3(0, y, 0), canopy_color, deg_to_rad(randf() * 60.0))
	var shape: CollisionShape3D = CollisionShape3D.new()
	var cyl: CylinderShape3D = CylinderShape3D.new()
	cyl.radius = 0.3
	cyl.height = trunk_h
	shape.shape = cyl
	shape.position.y = trunk_h * 0.5
	add_child(shape)


func _add(mesh: ArrayMesh, pos: Vector3, color: Color, yaw: float = 0.0) -> void:
	var part: Node3D = NeonParts.create(mesh, color, 0.02, null, null, 25.0)
	part.position = pos
	part.rotation.y = yaw
	add_child(part)


static func _cone(top: float, bottom: float, h: float, seg: int) -> ArrayMesh:
	var m: CylinderMesh = CylinderMesh.new()
	m.top_radius = top
	m.bottom_radius = bottom
	m.height = h
	m.radial_segments = seg
	m.rings = 1
	return NeonParts.flatten(m)
