class_name SuitCompare
extends Node3D
## Dev scene for spec 20 task 3: the current angular body next to the suited
## body (tools/blender/build_suit_character.py) in three line modes.
## Command-line extras (after --): "close" frames the suits only; "turn=deg"
## rotates every figure; "faces" shows the three face styles (hybrid lines) close up.

const SUIT_PATH: String = "res://assets/models/characters/suit.glb"
const COLOR: Color = Color(1.0, 0.3, 0.85)
const LINE_WIDTH: float = 0.0045
## [label, x, threshold (deg), faint full wireframe]
const SUIT_MODES: Array = [
	["B  EVERY EDGE", -0.6, 10.0, false],
	["A  FEATURE EDGES", 0.6, 50.0, false],
	["C  HYBRID", 1.8, 50.0, true],
]


func _ready() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var turn: float = 0.0
	for a: String in args:
		if a.begins_with("turn="):
			turn = a.substr(5).to_float()
	if args.has("faces"):
		_faces(turn)
		return
	var current: Node3D = _holder(Vector3(-1.8, 0, 0), turn)
	NeonMannequin.build(current, COLOR, NeonMannequin.ANGULAR_FILL)
	_label("CURRENT", -1.8)
	for m: Array in SUIT_MODES:
		_suit(_holder(Vector3(m[1], 0, 0), turn), m[2], m[3], SUIT_PATH)
		_label(m[0], m[1])
	var cam: Camera3D = Camera3D.new()
	add_child(cam)
	if args.has("close"):
		cam.fov = 40.0
		cam.position = Vector3(0.6, 1.35, -3.6)
		cam.look_at(Vector3(0.6, 1.2, 0.0))
	else:
		cam.fov = 50.0
		cam.position = Vector3(0.0, 1.4, -4.6)
		cam.look_at(Vector3(0.0, 1.1, 0.0))
	cam.current = true


## Sculpted, clean and shades heads side by side in the hybrid mode.
func _faces(turn: float) -> void:
	var styles: Array = [["SCULPTED", "sculpt", -0.5], ["CLEAN", "clean", 0.0], ["SHADES", "shades", 0.5]]
	for f: Array in styles:
		_suit(_holder(Vector3(f[2], 0, 0), turn), 50.0, true, "res://assets/models/characters/suit_%s.glb" % f[1])
		var l: Label3D = _label(f[0], f[2])
		l.position.y = 2.0
		l.font_size = 24
	var cam: Camera3D = Camera3D.new()
	add_child(cam)
	cam.fov = 30.0
	cam.position = Vector3(0.0, 1.75, -1.6)
	cam.look_at(Vector3(0.0, 1.72, 0.0))
	cam.current = true


func _holder(pos: Vector3, turn: float) -> Node3D:
	var n: Node3D = Node3D.new()
	n.position = pos
	n.rotation_degrees.y = turn
	add_child(n)
	return n


func _label(text: String, x: float) -> Label3D:
	var l: Label3D = Label3D.new()
	l.text = text
	l.font_size = 40
	l.pixel_size = 0.003
	l.modulate = COLOR.lerp(Color.WHITE, 0.5)
	l.position = Vector3(x, 2.15, 0)
	l.rotation_degrees.y = 180.0  # faces the camera (characters face -Z)
	add_child(l)
	return l


func _suit(parent: Node3D, threshold: float, faint: bool, path: String) -> void:
	var pivots: Dictionary = {}
	var visual: Node3D = Node3D.new()
	parent.add_child(visual)
	for p: Array in NeonMannequin.PIVOTS:
		var n: Node3D = Node3D.new()
		n.name = p[0]
		n.position = p[2]
		(visual if p[1] == "" else pivots[p[1]] as Node3D).add_child(n)
		pivots[p[0]] = n
	var src: Node = (load(path) as PackedScene).instantiate()
	var lines_total: int = 0
	for mi: MeshInstance3D in src.find_children("*", "MeshInstance3D", true, false):
		var pivot: String = NeonMannequin.PART_PIVOTS.get(String(mi.name), "")
		if pivot == "":
			continue
		var face: ArrayMesh = NeonParts.flatten(mi.mesh)
		var edges: PackedVector3Array = EdgeLineBuilder.find_feature_edges(face, threshold)
		lines_total += edges.size() / 2
		var part: Node3D = NeonParts.create_from(face, EdgeLineBuilder.build_line_mesh(edges, LINE_WIDTH),
				COLOR, NeonMannequin.ANGULAR_FILL)
		if faint:
			var wire: MeshInstance3D = MeshInstance3D.new()
			wire.mesh = EdgeLineBuilder.build_for_mesh(face, LINE_WIDTH * 0.7, 10.0)
			wire.material_override = NeonParts.LINE_MATERIAL
			wire.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			wire.set_instance_shader_parameter("line_color", COLOR * 0.3)
			part.add_child(wire)
		var shell: MeshInstance3D = MeshInstance3D.new()
		shell.mesh = NeonParts.smooth_normals(mi.mesh)
		shell.material_override = NeonMannequin.OUTLINE_MATERIAL
		shell.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		shell.set_instance_shader_parameter("line_color", COLOR)
		part.add_child(shell)
		(pivots[pivot] as Node3D).add_child(part)
	src.free()
	print("suit threshold %.0f: %d lines" % [threshold, lines_total])
