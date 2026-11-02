extends SceneTree
## Dev tool: renders the main scene for a moment, saves a PNG, quits.
## Needs a real GPU, so run it with the Windows build, e.g. from WSL:
##   godot.exe --path <win project path> --resolution 1920x1080 -s res://tools/capture_screenshot.gd -- <win out.png> [frames] [surge]
## Extra args after [frames]: "surge" holds Surge for the second half of the frames;
## "fire" fires the pistol 3 frames before the capture;
## "kill" headshots the nearest enemy 30 frames before the capture (shatter shot).

func _initialize() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var out_path: String = args[0] if args.size() > 0 else "user://capture.png"
	var frames: int = int(args[1]) if args.size() > 1 else 45
	var scene: Node = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	root.add_child(scene)
	current_scene = scene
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
	var img: Image = root.get_texture().get_image()
	var err: Error = img.save_png(out_path)
	print("capture -> ", out_path, " err=", err)
	quit()
