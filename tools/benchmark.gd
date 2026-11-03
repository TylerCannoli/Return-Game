extends SceneTree
## Dev tool: GPU/CPU benchmark of the main scene, optionally with N extra
## NeonBox "buildings" scattered over a 150x150 m district. Windows build only.
##   godot.exe --path <proj> --resolution 1920x1080 -s res://tools/benchmark.gd -- [extra_boxes] [nobatch] [nokit]
##       [scene=res://...] [at=x,y,z,yaw] [grunts=N] [chase_t=T]
## "grunts=N" spawns N alert grunts 6-18 m in front of the player (who is made
## invulnerable), to measure character cost (rig + animation) in isolation.
## "chase_t=T" (story scenes without a Player, e.g. the chase): seeks the scene's Director to
## world time T and holds it there (the seated camera keeps rendering from the car).
## The test room batches itself; extra boxes are batched too unless "nobatch" is passed.
## "nokit" skips all building-kit facade detail (KitLibrary.enabled = false).
## Prints avg FPS, CPU/GPU frame times, draw calls and primitive count.

const BOX_SCENE: PackedScene = preload("res://scenes/world/neon_box.tscn")

func _initialize() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var extra: int = int(args[0]) if args.size() > 0 else 0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	await process_frame  # root is not inside the tree during _initialize
	if args.has("nokit"):
		KitLibrary.enabled = false
	var main: Node = (load(_scene_arg(args)) as PackedScene).instantiate()
	if args.has("nobatch"):
		var sb: Node = main.find_child("StaticBatcher", true, false)
		if sb != null:
			sb.set("enabled", false)  # before _ready
	root.add_child(main)
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 42
	var district: Node3D = Node3D.new()
	main.add_child(district)
	for i: int in extra:
		var b: NeonBox = BOX_SCENE.instantiate()
		b.size = Vector3(rng.randf_range(2, 10), rng.randf_range(2, 30), rng.randf_range(2, 10))
		b.line_color = Color.from_hsv(rng.randf(), 0.8, 1.0)
		b.panel_lines = 1.0 if b.size.y > 8 else 0.0
		b.position = Vector3(rng.randf_range(-75, 75), 0, rng.randf_range(-75, 75))
		if absf(b.position.x) < 6 and b.position.z > -20 and b.position.z < 14:
			b.position.x += 12.0 * signf(b.position.x + 0.01)  # keep the alley clear
		district.add_child(b)
	for a: String in args:
		if a.begins_with("at="):
			var v: PackedStringArray = a.substr(3).split(",")
			var pl: Node3D = main.get_node("Player")
			pl.global_position = Vector3(v[0].to_float(), v[1].to_float(), v[2].to_float())
			pl.rotation.y = deg_to_rad(v[3].to_float())
	for a: String in args:
		if a.begins_with("grunts="):
			_spawn_grunts(main, a.substr(7).to_int())
	var batch_district: bool = not args.has("nobatch")
	if batch_district and extra > 0:
		var batcher: Node3D = (load("res://scenes/world/static_batcher.tscn") as PackedScene).instantiate()
		batcher.set("target", NodePath(".."))
		district.add_child(batcher)
	for a: String in args:
		if a.begins_with("chase_t="):
			await process_frame
			var dir: Node = main.find_child("Director", true, false)
			dir.call("seek", a.substr(8).to_float())
			dir.set_process(false)
			root.get_node("Surge").call("reset")  # measure the scene, not a forced-Surge post effect
			Engine.time_scale = 1.0
	# Look down the long axis so most of the district is in view (worst case).
	var player: Node3D = main.get_node_or_null("Player")
	if extra > 0 and player != null:
		player.global_position = Vector3(0, 0, 70)
	var vp: RID = root.get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(vp, true)
	for i: int in 120:
		await process_frame
	var frames: int = 300
	var cpu: float = 0.0
	var gpu: float = 0.0
	var phys: float = 0.0
	var t0: int = Time.get_ticks_usec()
	for i: int in frames:
		await process_frame
		cpu += RenderingServer.viewport_get_measured_render_time_cpu(vp) + RenderingServer.get_frame_setup_time_cpu()
		gpu += RenderingServer.viewport_get_measured_render_time_gpu(vp)
		phys += Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0
	var secs: float = (Time.get_ticks_usec() - t0) / 1_000_000.0
	print("BENCH %s%s extra=%d  fps=%.0f  frame=%.2fms  render_cpu=%.2fms  gpu=%.2fms  draw_calls=%d  primitives=%d  physics=%.2fms  enemies=%d" % [
		"batched" if batch_district else "unbatched", " nokit" if args.has("nokit") else "", extra, frames / secs, secs * 1000.0 / frames, cpu / frames, gpu / frames,
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
		phys / frames, get_nodes_in_group("enemies").size()])
	quit()


## "scene=res://..." picks the scene; default is the project's main scene.
func _scene_arg(args: PackedStringArray) -> String:
	for a: String in args:
		if a.begins_with("scene="):
			return a.substr(6)
	return ProjectSettings.get_setting("application/run/main_scene")


## Alert grunts in a fan 6-18 m ahead of the player; the player can't be hurt.
func _spawn_grunts(main: Node, count: int) -> void:
	var player: Node3D = main.get_node("Player")
	player.set("invulnerable", true)
	var scene: PackedScene = load("res://scenes/enemies/grunt.tscn")
	var fwd: Vector3 = -player.global_basis.z
	var right: Vector3 = player.global_basis.x
	for i: int in count:
		var g: Node3D = scene.instantiate()
		g.set("weapon_kind", ["gun", "gun", "pipe", "knife"][i % 4])
		g.set("variant", ["grunt", "armored", "heavy"][i % 3])
		main.add_child(g)
		var row: int = i / 6
		g.global_position = player.global_position + fwd * (6.0 + row * 3.0) + right * ((i % 6) - 2.5) * 1.6
