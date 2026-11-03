extends Node3D
## Style test "dark solid + selected glow" (preview only; not used in game).
## Shows the style_dark_*.glb characters (tools/blender/build_style_dark.py) full-body on a
## dark reflective floor next to the current angular-clean grunt.
## Command-line extras (after --): "only=rhett" shows one character; "turn=deg" rotates
## them; "fps" disables vsync, prints the average fps over 4 s and quits.

const BODY_SHADER: Shader = preload("res://shaders/style_dark_body.gdshader")
const GLOW_SHADER: Shader = preload("res://shaders/style_dark_glow.gdshader")
const GRUNT_COLOR: Color = Color(1.0, 0.35, 0.1)
## [file id, label, x]
const CHARS: Array = [["rhett", "RHETT", 0.6], ["silva", "SILVA SOLDIER", -0.6], ["suit", "SUIT", -1.8]]
const GRUNT_X: float = 1.8  # +X is screen-left (the camera looks along +Z)

var _body_mat: ShaderMaterial
var _glow_mat: ShaderMaterial
var _hot_mat: ShaderMaterial


func _ready() -> void:
	_body_mat = ShaderMaterial.new()
	_body_mat.shader = BODY_SHADER
	_glow_mat = ShaderMaterial.new()
	_glow_mat.shader = GLOW_SHADER
	_hot_mat = ShaderMaterial.new()
	_hot_mat.shader = GLOW_SHADER
	_hot_mat.set_shader_parameter("whiten", 0.55)
	_hot_mat.set_shader_parameter("energy", 4.0)
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var turn: float = 0.0
	var only: String = ""
	for a: String in args:
		if a.begins_with("turn="):
			turn = a.substr(5).to_float()
		elif a.begins_with("only="):
			only = a.substr(5)
	for c: Array in CHARS:
		if only != "" and only != c[0]:
			continue
		var x: float = 0.0 if only != "" else float(c[2])
		_add_character(String(c[0]), _holder(x, turn))
		if only == "":
			_label(String(c[1]), x)
	if only == "":
		var g: Node3D = _holder(GRUNT_X, turn)
		var piv: Dictionary = NeonMannequin.build(g, GRUNT_COLOR)
		var rig: NeonRig = NeonMannequin.rig_of(piv)
		if rig != null:
			rig.set_base(&"idle_guard", 0.0)
		_label("CURRENT GRUNT", GRUNT_X)
	var cam: Camera3D = Camera3D.new()
	cam.fov = 40.0
	add_child(cam)
	if only != "":
		cam.position = Vector3(0.0, 1.0, -3.3)
		cam.look_at(Vector3(0.0, 0.95, 0.0))
	else:
		cam.position = Vector3(0.0, 1.15, -5.6)
		cam.look_at(Vector3(0.0, 0.95, 0.0))
	cam.current = true
	if args.has("fps"):
		_measure_fps()


func _add_character(id: String, parent: Node3D) -> void:
	var src: Node = (load("res://assets/models/characters/style_dark_%s.glb" % id) as PackedScene).instantiate()
	parent.add_child(src)
	var tris: int = 0
	for mi: MeshInstance3D in src.find_children("*", "MeshInstance3D", true, false):
		var n: String = String(mi.name)
		mi.material_override = _hot_mat if n.begins_with("GlowHot") else (_glow_mat if n.begins_with("Glow") else _body_mat)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if n.begins_with("Glow") \
				else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		for s: int in mi.mesh.get_surface_count():
			tris += (mi.mesh.surface_get_arrays(s)[Mesh.ARRAY_INDEX] as PackedInt32Array).size() / 3
	print("style_dark %s: %d triangles, %d draw calls" % [id, tris, 3])


func _holder(x: float, turn: float) -> Node3D:
	var n: Node3D = Node3D.new()
	n.position = Vector3(x, 0.0, 0.0)
	n.rotation_degrees.y = turn
	add_child(n)
	return n


func _label(text: String, x: float) -> void:
	var l: Label3D = Label3D.new()
	l.text = text
	l.font_size = 32
	l.pixel_size = 0.0025
	l.modulate = Color(0.55, 0.65, 1.0, 0.8)
	l.position = Vector3(x, 2.12, 0.0)
	l.rotation_degrees.y = 180.0  # faces the camera (characters face -Z)
	add_child(l)


func _measure_fps() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await get_tree().create_timer(2.0).timeout
	var f0: int = Engine.get_frames_drawn()
	var t0: int = Time.get_ticks_usec()
	await get_tree().create_timer(4.0).timeout
	var fps: float = float(Engine.get_frames_drawn() - f0) / (float(Time.get_ticks_usec() - t0) / 1e6)
	print("style_dark fps: %.1f" % fps)
	get_tree().quit()
