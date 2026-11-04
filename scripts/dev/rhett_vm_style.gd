extends Node3D
## STYLE TEST (preview only; not used in game): Rhett full-body in the design language of
## his first-person viewmodel arms (tools/blender/build_rhett_vm_style.py ->
## rhett_vm_style.glb), styled like the viewmodel: NeonParts.create with dark faces and
## glowing feature edges at 30 degrees, cyan body/cyberware lines, violet coat lines, small
## glow accents. Shown beside the current in-game Rhett (NeonMannequin + Duster/TallCollar/
## Fedora, as in rhett_preview.gd) and the style_dark Rhett (style_dark.gd).
## Command-line extras (after --): "only=vm" shows just the new model at x = 0;
## "turn=deg" rotates the new model; "fps" prints the average fps over 4 s and quits.

const BODY_SHADER: Shader = preload("res://shaders/style_dark_body.gdshader")
const GLOW_SHADER: Shader = preload("res://shaders/style_dark_glow.gdshader")
const MODEL: String = "res://assets/models/characters/rhett_vm_style.glb"
const HAND_COLOR: Color = Color(0.45, 0.85, 1.0)  # Weapon.hand_color
const SLEEVE_COLOR: Color = Color(0.55, 0.48, 0.78)  # Weapon.sleeve_color
const GLOW_BOOST: float = 1.3  # Weapon.glow_boost
const LINE_WIDTH: float = 0.0042
const COAT_PARTS: Array[String] = ["Coat", "Collar", "Lapel", "Epaulet", "Sleeve", "Hat"]
## +X is screen-left (the camera looks along +Z at the characters' fronts).
const X_CURRENT: float = 1.7
const X_VM: float = 0.0
const X_DARK: float = -1.7


func _ready() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var turn: float = 0.0
	var only: bool = false
	for a: String in args:
		if a.begins_with("turn="):
			turn = a.substr(5).to_float()
		elif a == "only=vm":
			only = true
	_add_vm_style(_holder(X_VM, turn))
	if not only:
		_label("VIEWMODEL STYLE", X_VM)
		_add_current(_holder(X_CURRENT, 0.0))
		_label("CURRENT IN-GAME", X_CURRENT)
		_add_style_dark(_holder(X_DARK, 0.0))
		_label("STYLE DARK", X_DARK)
	var cam: Camera3D = Camera3D.new()
	cam.fov = 40.0
	add_child(cam)
	cam.position = Vector3(0.0, 1.15, -6.4) if not only else Vector3(0.0, 1.0, -3.4)
	cam.look_at(Vector3(0.0, 0.95, 0.0))
	cam.current = true
	if args.has("fps"):
		_measure_fps()


func _part_color(part: String) -> Color:
	if part.begins_with("GlowV"):
		return SLEEVE_COLOR * 1.6
	if part.begins_with("Glow"):
		return HAND_COLOR * GLOW_BOOST
	for p: String in COAT_PARTS:
		if part.begins_with(p):
			return SLEEVE_COLOR
	return HAND_COLOR


func _add_vm_style(parent: Node3D) -> void:
	var src: Node = (load(MODEL) as PackedScene).instantiate()
	var face_tris: int = 0
	var line_tris: int = 0
	for mi: MeshInstance3D in src.find_children("*", "MeshInstance3D", true, false):
		var part: String = String(mi.name)
		var col: Color = _part_color(part)
		var holder: Node3D = Node3D.new()
		holder.name = part
		holder.transform = mi.transform
		parent.add_child(holder)
		face_tris += _tris(mi.mesh)
		if part.begins_with("Glow"):
			var glow: MeshInstance3D = MeshInstance3D.new()
			glow.mesh = mi.mesh
			glow.material_override = NeonParts.LINE_MATERIAL
			glow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			glow.set_instance_shader_parameter("line_color", col)
			holder.add_child(glow)
			continue
		var n: Node3D = NeonParts.create(mi.mesh, col, LINE_WIDTH, null, null, 30.0)
		holder.add_child(n)
		line_tris += _tris((n.get_node("Lines") as MeshInstance3D).mesh)
	src.free()
	print("rhett_vm_style: %d model triangles + %d edge-line triangles = %d" % [face_tris, line_tris,
			face_tris + line_tris])


func _tris(mesh: Mesh) -> int:
	var t: int = 0
	for s: int in mesh.get_surface_count():
		var arr: Array = mesh.surface_get_arrays(s)
		if arr[Mesh.ARRAY_INDEX] != null:
			t += (arr[Mesh.ARRAY_INDEX] as PackedInt32Array).size() / 3
		else:
			t += (arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() / 3
	return t


func _add_current(parent: Node3D) -> void:
	var piv: Dictionary = NeonMannequin.build(parent, HAND_COLOR)
	for piece: String in ["Duster", "TallCollar", "Fedora"]:
		Outfit.attach(piv, piece, SLEEVE_COLOR, 0.8)
	var rig: NeonRig = NeonMannequin.rig_of(piv)
	if rig != null:
		rig.set_base(&"idle_guard", 0.0)


func _add_style_dark(parent: Node3D) -> void:
	var body: ShaderMaterial = ShaderMaterial.new()
	body.shader = BODY_SHADER
	var glow: ShaderMaterial = ShaderMaterial.new()
	glow.shader = GLOW_SHADER
	var hot: ShaderMaterial = ShaderMaterial.new()
	hot.shader = GLOW_SHADER
	hot.set_shader_parameter("whiten", 0.55)
	hot.set_shader_parameter("energy", 4.0)
	var src: Node = (load("res://assets/models/characters/style_dark_rhett.glb") as PackedScene).instantiate()
	parent.add_child(src)
	for mi: MeshInstance3D in src.find_children("*", "MeshInstance3D", true, false):
		var n: String = String(mi.name)
		mi.material_override = hot if n.begins_with("GlowHot") else (glow if n.begins_with("Glow") else body)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if n.begins_with("Glow") \
				else GeometryInstance3D.SHADOW_CASTING_SETTING_ON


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
	l.position = Vector3(x, 2.15, 0.0)
	l.rotation_degrees.y = 180.0
	add_child(l)


func _measure_fps() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await get_tree().create_timer(2.0).timeout
	var f0: int = Engine.get_frames_drawn()
	var t0: int = Time.get_ticks_usec()
	await get_tree().create_timer(4.0).timeout
	var fps: float = float(Engine.get_frames_drawn() - f0) / (float(Time.get_ticks_usec() - t0) / 1e6)
	print("rhett_vm_style fps: %.1f" % fps)
	get_tree().quit()
