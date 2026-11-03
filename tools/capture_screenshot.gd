extends SceneTree
## Dev tool: renders the main scene for a moment, saves a PNG, quits.
## Needs a real GPU, so run it with the Windows build, e.g. from WSL:
##   godot.exe --path <win project path> --resolution 1920x1080 -s res://tools/capture_screenshot.gd -- <win out.png> [frames] [surge]
## Extra args after [frames]: "surge" holds Surge for the second half of the frames;
## "fire" fires the pistol 3 frames before the capture;
## "kill" headshots the nearest enemy 30 frames before the capture (shatter shot);
## "clean" hides the HUD and viewmodel;
## "at=x,y,z,yaw,pitch" (repeatable) captures one image per viewpoint, saved as
## <out>_1.png, <out>_2.png ... (player feet position, degrees).
## "execute" (with at=): at each viewpoint starts a claw execution on the enemy in
## reach and saves <out>_<view>_<k>.png at 4 moments (stab, crack, fall, after). Spec 21.
## "chase_t=T" fast-forwards a story director with seek(T) (e.g. ChaseDirector, world seconds)
## right after the scene loads; use a small [frames] to catch that moment.
## "cam=x,y,z,tx,ty,tz" renders from a free camera at x,y,z looking at tx,ty,tz
## (repeatable like at=: one image per camera, re-placed each time). With "follow=Node" the
## numbers are in that node's local space and the camera rides along (a moving car).
## "clean" also hides the Story overlay (subtitles, fades).
## "floor=Node:N" swaps that floor_plane's material for neon_paving pattern N
## (keeps its colours), to preview alternative ground surfaces.

func _initialize() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var out_path: String = args[0] if args.size() > 0 else "user://capture.png"
	var frames: int = int(args[1]) if args.size() > 1 else 45
	var scene: Node = (load(_scene_arg(args)) as PackedScene).instantiate()
	root.add_child(scene)
	current_scene = scene
	for a: String in args:
		if a.begins_with("floor="):
			_swap_floor(scene, a.substr(6))
	for a: String in args:
		if a.begins_with("chase_t="):
			await process_frame  # the scene's _ready runs on the first frame
			var dir: Node = scene.find_child("Director", true, false)
			if dir != null and dir.has_method("seek"):
				dir.call("seek", a.substr(8).to_float())
	var hold_surge: bool = args.has("surge")
	var fire: bool = args.has("fire")
	var kill: bool = args.has("kill")
	for i: int in frames:
		if hold_surge and i == frames / 2:
			Input.action_press("surge")
		if kill and i == frames - 30:
			var enemies: Array[Node] = get_nodes_in_group("enemies")
			var g: Node = enemies[0] if not enemies.is_empty() else null
			if g != null:
				var head: Node = g.get_node("HeadHitbox")
				head.call("hit", 100.0, g.global_position + Vector3.UP * 1.7, Vector3(0.3, 0.1, -1.0))
		if fire and i == frames - 3:
			var pistol: Node = scene.find_child("Pistol", true, false)
			if pistol != null:
				pistol.call("_fire")
		await process_frame
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if args.has("clean"):
		for n: String in ["Hud"]:
			var node: Node = scene.get_node_or_null(n)
			if node != null:
				node.queue_free()
		var pistol: Node3D = scene.find_child("Pistol", true, false) as Node3D
		if pistol != null:
			pistol.visible = false
	if args.has("clean"):
		var story: CanvasLayer = root.get_node_or_null("Story") as CanvasLayer
		if story != null:
			story.visible = false
	var views: Array[String] = []
	var cams: Array[String] = []
	for a: String in args:
		if a.begins_with("at="):
			views.append(a.substr(3))
		elif a.begins_with("cam="):
			cams.append(a.substr(4))
	if not cams.is_empty():
		var cam: Camera3D = Camera3D.new()
		cam.fov = 70.0
		cam.near = 0.05
		cam.far = 2000.0
		scene.add_child(cam)
		cam.current = true
		var follow: Node3D = null
		for a: String in args:
			if a.begins_with("follow="):
				follow = scene.find_child(a.substr(7), true, false) as Node3D
		for i: int in cams.size():
			var c: PackedFloat64Array = PackedFloat64Array(Array(cams[i].split(",")).map(func(x: String) -> float: return x.to_float()))
			for k: int in 3:
				var xf: Transform3D = follow.global_transform if follow != null else Transform3D.IDENTITY
				cam.global_position = xf * Vector3(c[0], c[1], c[2])
				cam.look_at(xf * Vector3(c[3], c[4], c[5]), xf.basis.y if follow != null else Vector3.UP)
				await process_frame
			_save(out_path.get_basename() + "_cam%d.png" % (i + 1))
		quit()
		return
	if views.is_empty():
		_save(out_path)
	else:
		var player: Node3D = scene.get_node("Player")
		var head: Node3D = player.find_child("Head", true, false)
		for i: int in views.size():
			var v: PackedFloat64Array = PackedFloat64Array(Array(views[i].split(",")).map(func(x: String) -> float: return x.to_float()))
			player.global_position = Vector3(v[0], v[1], v[2])
			player.rotation.y = deg_to_rad(v[3])
			head.rotation.x = deg_to_rad(v[4]) if v.size() > 4 else 0.0
			for k: int in 25:
				await process_frame
			if args.has("execute"):
				var arsenal: Node = get_first_node_in_group("arsenal")
				print("execute started: ", arsenal.call("try_execute"))
				var at_frames: Array[int] = [16, 45, 75, 110]
				var f: int = 0
				for k: int in at_frames.size():
					while f < at_frames[k]:
						await process_frame
						f += 1
					_save(out_path.get_basename() + "_%d_%d.png" % [i + 1, k + 1])
				continue
			_save(out_path.get_basename() + "_%d.png" % (i + 1))
	quit()


func _save(path: String) -> void:
	var img: Image = root.get_texture().get_image()
	print("capture -> ", path, " err=", img.save_png(path))


## "scene=res://..." picks the scene; default is the project's main scene.
func _scene_arg(args: PackedStringArray) -> String:
	for a: String in args:
		if a.begins_with("scene="):
			return a.substr(6)
	return ProjectSettings.get_setting("application/run/main_scene")


func _swap_floor(scene: Node, spec: String) -> void:
	var parts: PackedStringArray = spec.split(":")
	var mi: MeshInstance3D = scene.find_child(parts[0], true, false) as MeshInstance3D
	if mi == null:
		push_warning("capture: no floor named " + parts[0])
		return
	var old: ShaderMaterial = mi.mesh.surface_get_material(0) as ShaderMaterial
	var mat: ShaderMaterial = ShaderMaterial.new()
	mat.shader = load("res://shaders/neon_paving.gdshader")
	for param: String in ["line_color_a", "line_color_b", "gradient_start_x", "gradient_end_x", "line_energy"]:
		if old != null and old.get_shader_parameter(param) != null:
			mat.set_shader_parameter(param, old.get_shader_parameter(param))
	mat.set_shader_parameter("pattern", int(parts[1]) if parts.size() > 1 else 0)
	mi.material_override = mat
