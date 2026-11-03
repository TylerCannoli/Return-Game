extends Node3D
## Dev scene (spec 20 task 2): one rigged character per animation clip, frozen at a
## telling frame, labelled, to check poses, joints, feet and the outline in one shot.
## Command-line extras (after --): "only=walk,run" picks entries; "anim" keeps them
## moving; "close" frames tighter; "turn=deg" turns every figure; "cols=N".
## "live" instead spawns real grunts (gunmen, a pipe and a knife thug, three idlers) on
## a navmesh around a dummy target in front of the camera: walking, aiming, firing,
## winding up and swinging, in world time ("surge" in the capture tool slows them).
## "live people" adds Rena seated on a bench, a talking NPC and a seated one.
##   godot.exe --path <proj> -s res://tools/capture_screenshot.gd -- out.png 60 \
##       scene=res://scenes/dev/anim_gallery.tscn only=walk,run turn=90

const COLOR: Color = Color(1.0, 0.35, 0.1)
const SPACING: float = 1.5
## [label, clip, seconds into the clip, weapon, upper clip, aim pitch deg, additive, additive seconds, seat height]
const ENTRIES: Array = [
	["idle", "idle", 1.0, "gun", "", 0.0, "", 0.0, -1.0],
	["idle_phone", "idle_phone", 1.0, "gun", "", 0.0, "", 0.0, -1.0],
	["idle_warm", "idle_warm", 0.5, "pipe", "", 0.0, "", 0.0, -1.0],
	["idle_guard", "idle_guard", 1.0, "pipe", "", 0.0, "", 0.0, -1.0],
	["talk", "talk", 0.6, "", "", 0.0, "", 0.0, -1.0],
	["walk", "walk", 0.0, "gun", "", 0.0, "", 0.0, -1.0],
	["walk mid", "walk", 0.26, "gun", "", 0.0, "", 0.0, -1.0],
	["run", "run", 0.0, "pipe", "", 0.0, "", 0.0, -1.0],
	["run mid", "run", 0.14, "gun", "", 0.0, "", 0.0, -1.0],
	["strafe_left", "strafe_left", 0.2, "gun", "aim_pistol", 0.0, "", 0.0, -1.0],
	["strafe_right", "strafe_right", 0.2, "gun", "aim_pistol", 0.0, "", 0.0, -1.0],
	["walk_back", "walk_back", 0.3, "gun", "", 0.0, "", 0.0, -1.0],
	["flee", "flee", 0.1, "", "", 0.0, "", 0.0, -1.0],
	["aim", "aim_pistol", 0.5, "gun", "aim_pistol", 0.0, "", 0.0, -1.0],
	["aim up 25", "aim_pistol", 0.5, "gun", "aim_pistol", 25.0, "", 0.0, -1.0],
	["fire", "aim_pistol", 0.5, "gun", "aim_pistol", 0.0, "fire", 0.035, -1.0],
	["melee_windup", "melee_windup", 1.0, "pipe", "", 0.0, "", 0.0, -1.0],
	["melee_swing", "melee_swing", 0.07, "pipe", "", 0.0, "", 0.0, -1.0],
	["knife_windup", "knife_windup", 1.0, "knife", "", 0.0, "", 0.0, -1.0],
	["knife_stab", "knife_stab", 0.1, "knife", "", 0.0, "", 0.0, -1.0],
	["hit_front", "idle", 1.0, "gun", "", 0.0, "hit_front", 0.06, -1.0],
	["hit_back", "idle", 1.0, "gun", "", 0.0, "hit_back", 0.06, -1.0],
	["impaled", "impaled", 0.1, "", "", 0.0, "", 0.0, -1.0],
	["sit", "sit", 0.5, "", "", 0.0, "", 0.0, 0.55],
	["sit_desk", "sit_desk", 0.5, "", "", 0.0, "", 0.0, 0.55],
	["hands_up", "sit_desk", 0.5, "", "hands_up", 0.0, "", 0.0, 0.55],
	["sit_swing", "sit_swing", 0.3, "", "", 0.0, "", 0.0, 0.55],
	["ride", "ride", 0.0, "", "", 0.0, "", 0.0, 0.62],
	["ride_aim", "ride_aim", 0.0, "gun", "", 0.0, "", 0.0, 0.62],
	["drive", "drive", 0.0, "", "", 0.0, "", 0.0, 0.55],
	["sit_brace", "sit_brace", 0.0, "", "", 0.0, "", 0.0, 0.55],
	["reach", "idle", 0.0, "", "reach", 0.0, "", 0.0, -1.0],
]


func _ready() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	if args.has("live"):
		_live(args)
		return
	var only: PackedStringArray = PackedStringArray()
	var turn: float = 0.0
	var cols: int = 8
	for a: String in args:
		if a.begins_with("only="):
			only = a.substr(5).split(",")
		elif a.begins_with("turn="):
			turn = a.substr(5).to_float()
		elif a.begins_with("cols="):
			cols = a.substr(5).to_int()
	var list: Array = []
	for e: Array in ENTRIES:
		if only.is_empty() or only.has(e[0]):
			list.append(e)
	cols = mini(cols, list.size())
	var rows: int = ceili(float(list.size()) / cols)
	for i: int in list.size():
		var e: Array = list[i]
		var col: int = i % cols
		var row: int = i / cols
		var pos: Vector3 = Vector3((col - (cols - 1) * 0.5) * SPACING, 0.0, row * SPACING * 2.0)
		_figure(e, pos, turn, args.has("anim"))
	var cam: Camera3D = Camera3D.new()
	add_child(cam)
	var width: float = cols * SPACING
	var depth: float = (rows - 1) * SPACING * 2.0
	cam.fov = 40.0 if args.has("close") else 50.0
	var dist: float = maxf(width * 0.95, 3.2) + depth * 0.5
	if args.has("close"):
		dist = maxf(width * 1.1, 2.6)
	cam.position = Vector3(0.0, 1.6 + depth * 0.35, -dist)
	cam.look_at(Vector3(0.0, 0.9, depth * 0.45))
	cam.current = true


func _figure(e: Array, pos: Vector3, turn: float, keep_moving: bool) -> void:
	var holder: Node3D = Node3D.new()
	holder.position = pos
	holder.rotation_degrees.y = turn
	add_child(holder)
	var p: Dictionary = NeonMannequin.build(holder, COLOR)
	var rig: NeonRig = p["Rig"]
	if e[3] != "":
		(p["HandR"] as Node3D).add_child(Grunt.make_weapon(e[3], COLOR))
	if e[8] >= 0.0:
		rig.root_offset = Vector3(0, float(e[8]) - NeonMannequin.REST_PELVIS_Y, 0)
		_seat(pos, float(e[8]), String(e[1]).begins_with("ride"))
	rig.set_base(&"idle", 0.0)
	rig.play_action(StringName(e[1]), 0.0)
	if e[4] != "":
		rig.set_upper(StringName(e[4]), 1.0)
	rig.set_aim(deg_to_rad(e[5]), 1.0 if e[4] == "aim_pistol" else 0.0)
	rig.snap_layers()
	rig.step(maxf(float(e[2]), 0.001))
	if e[6] != "":
		if e[6] == "fire":
			rig.fire()
		else:
			rig.hit(e[6] == "hit_front")
		rig.step(float(e[7]))
	if not keep_moving:
		rig.sync_all()
		rig.freeze()
	var l: Label3D = Label3D.new()
	l.text = e[0]
	l.font_size = 32
	l.pixel_size = 0.003
	l.modulate = COLOR.lerp(Color.WHITE, 0.6)
	l.position = pos + Vector3(0, 2.15, 0)
	l.rotation_degrees.y = 180.0
	add_child(l)


## A dark box to sit on (a chair, or a bike seat with a tank and bars).
func _seat(pos: Vector3, height: float, bike: bool) -> void:
	var m: BoxMesh = BoxMesh.new()
	m.size = Vector3(0.45, height - 0.06, 0.45)
	var seat: Node3D = NeonParts.create(m, Color(0.4, 0.5, 0.9), 0.006)
	seat.position = pos + Vector3(0, (height - 0.06) * 0.5, 0.05)
	add_child(seat)
	if bike:
		var bar: BoxMesh = BoxMesh.new()
		bar.size = Vector3(0.7, 0.04, 0.04)
		var b: Node3D = NeonParts.create(bar, Color(0.4, 0.5, 0.9), 0.006)
		var off: float = height - NeonMannequin.REST_PELVIS_Y  # model space -> world
		b.position = pos + Vector3(0, RigClips.BIKE_BARS.y + off, RigClips.BIKE_BARS.z)
		add_child(b)
		var peg: BoxMesh = BoxMesh.new()
		peg.size = Vector3(0.6, 0.03, 0.06)
		var pg: Node3D = NeonParts.create(peg, Color(0.4, 0.5, 0.9), 0.006)
		pg.position = pos + Vector3(0, RigClips.BIKE_PEGS.y + off - 0.09, RigClips.BIKE_PEGS.z)
		add_child(pg)


func _live(args: PackedStringArray) -> void:
	var nav: NavigationRegion3D = NavigationRegion3D.new()
	var mesh: NavigationMesh = NavigationMesh.new()
	mesh.vertices = PackedVector3Array([Vector3(-15, 0, -15), Vector3(15, 0, -15), Vector3(15, 0, 15), Vector3(-15, 0, 15)])
	mesh.add_polygon(PackedInt32Array([0, 1, 2, 3]))
	nav.navigation_mesh = mesh
	add_child(nav)
	var floor_body: StaticBody3D = StaticBody3D.new()
	var shape: CollisionShape3D = CollisionShape3D.new()
	var box: BoxShape3D = BoxShape3D.new()
	box.size = Vector3(40, 1, 40)
	shape.shape = box
	shape.position.y = -0.5
	floor_body.add_child(shape)
	add_child(floor_body)
	var target: Node3D = Node3D.new()
	target.name = "Player"
	target.set_script(load("res://scripts/dev/gallery_target.gd"))
	target.add_to_group("player")
	target.position = Vector3(0, 0, -5.0)
	add_child(target)
	var scene: PackedScene = load("res://scenes/enemies/grunt.tscn")
	# [kind, variant, position, yaw, unaware pose ("" = alert)]
	var cast: Array = [
		["gun", "grunt", Vector3(-3.0, 0, 3.0), 180.0, ""],
		["gun", "armored", Vector3(2.5, 0, 4.0), 180.0, ""],
		["gun", "heavy", Vector3(5.5, 0, 1.0), 180.0, ""],
		["pipe", "grunt", Vector3(-1.0, 0, 6.0), 180.0, ""],
		["knife", "grunt", Vector3(1.5, 0, 8.0), 180.0, ""],
		["pipe", "grunt", Vector3(-6.5, 0, 6.0), 90.0, "phone"],
		["knife", "grunt", Vector3(-7.0, 0, 1.5), 60.0, "warm"],
		["gun", "grunt", Vector3(7.0, 0, 7.0), -120.0, "guard"],
	]
	var only: String = ""
	for a: String in args:
		if a.begins_with("only="):
			only = a.substr(5)
	for c: Array in cast:
		if only != "" and not only.contains(c[0] + ":" + c[4]) and not only.contains(String(c[0])):
			continue
		var g: Node3D = scene.instantiate()
		g.set("weapon_kind", c[0])
		g.set("variant", c[1])
		g.set("unaware", c[4] != "")
		if c[4] != "":
			g.set("idle_pose", c[4])
			g.set("sight_range", 0.5)
		g.position = c[2]
		g.rotation_degrees.y = c[3]
		add_child(g)
	if args.has("people"):
		_people()
	var cam: Camera3D = Camera3D.new()
	add_child(cam)
	cam.fov = 60.0
	cam.position = Vector3(0.6, 1.65, -7.2)
	cam.look_at(Vector3(0.0, 0.9, 3.0))
	cam.current = true


func _people() -> void:
	var seat: Node3D = Node3D.new()
	seat.position = Vector3(-2.4, 0.42, -2.0)
	seat.rotation_degrees.y = 25.0
	add_child(seat)
	var bench: BoxMesh = BoxMesh.new()
	bench.size = Vector3(1.2, 0.4, 0.45)
	var b: Node3D = NeonParts.create(bench, Color(0.4, 0.5, 0.9), 0.006)
	b.position = Vector3(-2.4, 0.2, -1.95)
	add_child(b)
	var rena: Daughter = Daughter.new()
	add_child(rena)
	rena.sit_on(seat)
	var talker: StoryNPC = StoryNPC.new()
	talker.talking = true
	talker.color = Color(0.6, 0.9, 1.0)
	talker.position = Vector3(2.2, 0, -1.5)
	talker.rotation_degrees.y = -25.0
	add_child(talker)
	var listener: StoryNPC = StoryNPC.new()
	listener.color = Color(0.9, 0.7, 1.0)
	listener.sitting = true
	listener.position = Vector3(3.2, 0, -2.6)
	listener.rotation_degrees.y = 50.0
	add_child(listener)
	var chair: BoxMesh = BoxMesh.new()
	chair.size = Vector3(0.45, 0.49, 0.45)
	var c: Node3D = NeonParts.create(chair, Color(0.4, 0.5, 0.9), 0.006)
	c.position = Vector3(3.2, 0.245, -2.55)
	add_child(c)
