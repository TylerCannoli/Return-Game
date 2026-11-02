extends SceneTree
## Dev tool: renders the main scene for a moment, saves a PNG, quits.
## Needs a real GPU, so run it with the Windows build, e.g. from WSL:
##   godot.exe --path <win project path> --resolution 1920x1080 -s res://tools/capture_screenshot.gd -- <win out.png> [frames]

func _initialize() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var out_path: String = args[0] if args.size() > 0 else "user://capture.png"
	var frames: int = int(args[1]) if args.size() > 1 else 45
	var scene: Node = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	root.add_child(scene)
	for i: int in frames:
		await process_frame
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var img: Image = root.get_texture().get_image()
	var err: Error = img.save_png(out_path)
	print("capture -> ", out_path, " err=", err)
	quit()
