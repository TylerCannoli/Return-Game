extends GdUnitTestSuite
## The rigged character: skeleton, parts, pivots, clips, shatter, seated poses, stride
## matching and world time. See docs/specs/20-visual-sprint.md (task 2).

const GRUNT_SCENE: PackedScene = preload("res://scenes/enemies/grunt.tscn")
const MIXAMO: Array[String] = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head",
	"LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand", "RightShoulder", "RightArm", "RightForeArm", "RightHand",
	"LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase"]
## Old pivot -> its joint (unchanged, so gear built for the old body still fits).
const OLD_JOINTS: Dictionary = {
	"Pelvis": Vector3(0, 0.98, 0), "HipL": Vector3(-0.11, 0.94, 0), "HipR": Vector3(0.11, 0.94, 0),
	"KneeL": Vector3(-0.11, 0.49, 0), "KneeR": Vector3(0.11, 0.49, 0), "Chest": Vector3(0, 1.32, 0),
	"ShoulderL": Vector3(-0.26, 1.5, 0), "ShoulderR": Vector3(0.26, 1.5, 0), "Head": Vector3(0, 1.74, 0),
}


func _build() -> Dictionary:
	var root: Node3D = auto_free(Node3D.new())
	add_child(root)
	return NeonMannequin.build(root, Color(1, 0.4, 0.1))


func test_skeleton_has_the_mixamo_bones() -> void:
	var sk: Skeleton3D = _build()["Skeleton"]
	assert_int(sk.get_bone_count()).is_equal(MIXAMO.size())
	for b: String in MIXAMO:
		assert_int(sk.find_bone("mixamorig_" + b)).override_failure_message("missing " + b).is_greater_equal(0)
	assert_int(sk.get_bone_parent(sk.find_bone("mixamorig_LeftHand"))).is_equal(sk.find_bone("mixamorig_LeftForeArm"))
	assert_int(sk.get_bone_parent(sk.find_bone("mixamorig_RightLeg"))).is_equal(sk.find_bone("mixamorig_RightUpLeg"))
	# Identity rest rotations: a clip key is the joint rotation from the standing pose.
	for i: int in sk.get_bone_count():
		assert_bool(sk.get_bone_rest(i).basis.is_equal_approx(Basis())).is_true()


func test_every_part_is_rigid_on_one_bone() -> void:
	var p: Dictionary = _build()
	var body: MeshInstance3D = p["Body"]
	var arrays: Array = body.mesh.surface_get_arrays(0)
	var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
	for i: int in range(0, weights.size(), 4):
		assert_float(weights[i]).is_equal(1.0)  # 100 % one bone: facets never stretch
	var bones_used: Dictionary = {}
	var bones: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
	for i: int in range(0, bones.size(), 4):
		bones_used[bones[i]] = true
	var sk: Skeleton3D = p["Skeleton"]
	var parts: Array[String] = ["Hips", "Spine", "Spine2", "Neck", "Head", "LeftShoulder", "LeftArm", "LeftForeArm",
		"LeftHand", "RightShoulder", "RightArm", "RightForeArm", "RightHand", "LeftUpLeg", "LeftLeg", "LeftFoot",
		"RightUpLeg", "RightLeg", "RightFoot"]
	for b: String in parts:
		assert_bool(bones_used.has(sk.find_bone("mixamorig_" + b))).override_failure_message("no part on " + b).is_true()
	assert_int(bones_used.size()).is_equal(parts.size())
	assert_object(body.skin).is_not_null()


func test_old_pivots_keep_their_joints() -> void:
	var p: Dictionary = _build()
	for k: String in OLD_JOINTS:
		var n: Node3D = p[k]
		assert_vector(n.global_position).override_failure_message(k).is_equal_approx(OLD_JOINTS[k], Vector3.ONE * 0.002)
	for k: String in ["HandL", "HandR", "ElbowL", "ElbowR", "FootL", "FootR", "Spine", "Neck", "ClavicleL"]:
		assert_object(p.get(k)).override_failure_message(k).is_not_null()
	assert_object(p["Rig"]).is_instanceof(NeonRig)


func test_clips_exist() -> void:
	var names: PackedStringArray = RigClips.clip_names()
	for c: String in ["idle", "idle_phone", "idle_warm", "idle_guard", "walk", "run", "strafe_left", "strafe_right",
			"walk_back", "aim_pistol", "fire", "melee_windup", "melee_swing", "knife_windup", "knife_stab", "hit_front",
			"hit_back", "flee", "impaled", "sit", "sit_desk", "sit_swing", "ride", "ride_aim", "talk", "hands_up", "reach"]:
		assert_bool(names.has(c)).override_failure_message("missing clip " + c).is_true()
	for c: String in RigClips.SPEED:
		assert_float(float(RigClips.SPEED[c])).is_greater(0.5)


func test_shatter_collects_the_posed_body() -> void:
	var g: Grunt = GRUNT_SCENE.instantiate()
	g.accessories = []
	add_child(g)
	auto_free(g)
	var visual: Node3D = g.get_node("Visual")
	var rest: PackedVector3Array = Shatter.collect_triangles(visual)
	assert_int(rest.size() / 3).is_greater(800)
	var rig: NeonRig = visual.get_node("Rig")
	rig.play_action(&"impaled", 0.0)
	rig.step(0.1)
	var posed: PackedVector3Array = Shatter.collect_triangles(visual)
	assert_int(posed.size()).is_equal(rest.size())
	var moved: int = 0
	for i: int in posed.size():
		if posed[i].distance_to(rest[i]) > 0.05:
			moved += 1
	assert_int(moved).is_greater(posed.size() / 5)  # the arms flung out took their facets along


func test_pose_sit_manual_and_animated() -> void:
	var p: Dictionary = _build()
	NeonMannequin.pose_sit(p, 0.55)  # manual mode: the old API, pivots stay hand-posable
	assert_float((p["Pelvis"] as Node3D).position.y).is_equal_approx(0.55, 0.0001)
	assert_float(rad_to_deg((p["HipL"] as Node3D).rotation.x)).is_equal_approx(90.0, 2.0)
	(p["ShoulderR"] as Node3D).rotation.x = deg_to_rad(80.0)
	var rig: NeonRig = p["Rig"]
	rig._process(0.016)
	var sk: Skeleton3D = p["Skeleton"]
	var q: Quaternion = sk.get_bone_pose_rotation(sk.find_bone("mixamorig_RightArm"))
	assert_float(rad_to_deg(q.get_euler().x)).is_equal_approx(80.0, 0.5)  # pivots drive the bones
	NeonMannequin.pose_stand(p)
	assert_float((p["Pelvis"] as Node3D).position.y).is_equal_approx(0.98, 0.0001)
	# Animated: the sit clip loops, the hips sit at pelvis_y.
	var p2: Dictionary = _build()
	var rig2: NeonRig = p2["Rig"]
	rig2.set_base(&"idle", 0.0)
	NeonMannequin.pose_sit(p2, 0.55)
	assert_str(String(rig2.current_action())).is_equal("sit")
	rig2.step(0.5)
	var sk2: Skeleton3D = p2["Skeleton"]
	assert_float(sk2.get_bone_global_pose(0).origin.y).is_equal_approx(0.55, 0.02)
	NeonMannequin.pose_stand(p2)
	assert_str(String(rig2.current_action())).is_equal("")


func test_walk_feet_stay_planted() -> void:
	# Mid-stance the right foot is flat on the ground and slides back at exactly the
	# clip's reference speed, so a body moving at that speed leaves it in place.
	var p: Dictionary = _build()
	var rig: NeonRig = p["Rig"]
	var sk: Skeleton3D = p["Skeleton"]
	var foot: int = sk.find_bone("mixamorig_RightFoot")
	rig.play_action(&"walk", 0.0)
	var length: float = rig.player.current_animation_length
	var v: float = RigClips.SPEED["walk"]
	rig.step(length * 0.15)
	var a: Vector3 = sk.get_bone_global_pose(foot).origin
	rig.step(length * 0.2)
	var b: Vector3 = sk.get_bone_global_pose(foot).origin
	assert_float(a.y).is_equal_approx(RigClips.ANKLE_Y, 0.015)
	assert_float(b.y).is_equal_approx(RigClips.ANKLE_Y, 0.015)
	assert_float(b.z - a.z).is_equal_approx(v * length * 0.2, 0.02)
	assert_float(absf(b.x - a.x)).is_less(0.02)


func test_locomotion_matches_stride_to_speed() -> void:
	var p: Dictionary = _build()
	var rig: NeonRig = p["Rig"]
	rig.locomote(Vector3(0, 0, -3.2), &"idle")
	assert_str(rig.player.current_animation).is_equal("run")
	assert_float(rig.player.speed_scale).is_equal_approx(3.2 / RigClips.SPEED["run"], 0.001)
	rig.locomote(Vector3(0, 0, -1.2))
	assert_str(rig.player.current_animation).is_equal("walk")
	rig.locomote(Vector3(1.4, 0, 0))
	assert_str(rig.player.current_animation).is_equal("strafe_right")
	rig.locomote(Vector3.ZERO)
	assert_str(rig.player.current_animation).is_equal("idle")
	# A child (scale 0.62) takes shorter strides: same speed, faster cadence.
	rig.body_scale = 0.62
	rig.locomote(Vector3(0, 0, -1.2))
	assert_float(rig.player.speed_scale).is_greater(1.0)


## Accumulates the frame's (scaled) delta, the clock enemies run on.
class WorldClockProbe:
	extends Node
	var world: float = 0.0

	func _process(delta: float) -> void:
		world += delta


func test_animation_runs_in_world_time() -> void:
	# The rig advances by the frame's delta, which Engine.time_scale (Surge) scales.
	var p: Dictionary = _build()
	var rig: NeonRig = p["Rig"]
	rig.play_action(&"idle", 0.0)
	var probe: WorldClockProbe = auto_free(WorldClockProbe.new())
	var old_scale: float = Engine.time_scale
	Engine.time_scale = 0.1  # Surge
	await get_tree().process_frame
	add_child(probe)
	await get_tree().process_frame
	var start: float = rig.player.current_animation_position - probe.world
	for i: int in 20:
		await get_tree().process_frame
	var advanced: float = rig.player.current_animation_position - start
	Engine.time_scale = old_scale
	assert_float(advanced).is_equal_approx(probe.world, 0.005)
	# No hidden real-time clock: a manual frame advances by exactly its delta.
	var before: float = rig.player.current_animation_position
	rig._process(0.05)
	assert_float(rig.player.current_animation_position - before).is_equal_approx(0.05, 0.0001)


func test_grunt_animates_its_states() -> void:
	var g: Grunt = GRUNT_SCENE.instantiate()
	g.weapon_kind = "pipe"
	add_child(g)
	auto_free(g)
	var rig: NeonRig = g.get_node("Visual/Rig")
	assert_bool(rig.is_animated()).is_true()
	assert_object(g.get_node("Visual/HandR/Weapon")).is_not_null()
	g._enter(Grunt.State.AIM)
	assert_str(String(rig.current_action())).is_equal("melee_windup")
	# The wind-up is fitted to the telegraph.
	assert_float(rig.player.get_playing_speed()).is_equal_approx(1.0 / g.telegraph_time, 0.01)
	g._swing()
	assert_str(String(rig.current_action())).is_equal("melee_swing")
	g.impale(Vector3.ZERO)
	assert_str(String(rig.current_action())).is_equal("impaled")


func test_retarget_from_a_tpose_skeleton_with_rolls() -> void:
	# A Mixamo-style source: same bone names, arms out in a T-pose, every bone with a
	# random rest roll. Its clip lowers the left arm straight down and leaves the right
	# one at rest (horizontal). On our rig the left arm must hang down and the right one
	# stick out sideways.
	var rest: Array = NeonMannequin.rig_rest()
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 7
	var src: Skeleton3D = auto_free(Skeleton3D.new())
	var gpos: Array[Vector3] = []
	var grot: Array[Basis] = []
	for i: int in rest.size():
		var nm: String = rest[i][0]
		var p: Vector3 = rest[i][3]
		for side: int in [-1, 1]:
			var s: String = "Left" if side < 0 else "Right"
			if nm == s + "ForeArm":
				p = Vector3(side * (0.26 + 0.275), 1.5, 0)
			elif nm == s + "Hand":
				p = Vector3(side * (0.26 + 0.525), 1.5, 0)
		var r: Basis = Basis(Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1)).normalized(),
			rng.randf_range(-PI, PI))
		gpos.append(p)
		grot.append(r)
		src.add_bone("mixamorig_" + nm)
		var parent: int = rest[i][1]
		if parent >= 0:
			src.set_bone_parent(i, parent)
			src.set_bone_rest(i, Transform3D(grot[parent].inverse() * r, grot[parent].inverse() * (p - gpos[parent])))
		else:
			src.set_bone_rest(i, Transform3D(r, p))
	var arm: int = src.find_bone("mixamorig_LeftArm")
	var shoulder: int = src.find_bone("mixamorig_LeftShoulder")
	var down: Basis = Basis(Vector3.BACK, PI * 0.5)  # (-1,0,0) -> (0,-1,0)
	var anim: Animation = Animation.new()
	anim.length = 1.0
	var t: int = anim.add_track(Animation.TYPE_ROTATION_3D)
	anim.track_set_path(t, NodePath("Skeleton3D:mixamorig_LeftArm"))
	var local: Basis = grot[shoulder].inverse() * down * grot[arm]
	anim.rotation_track_insert_key(t, 0.0, local.get_rotation_quaternion())
	var out: Animation = RigClips.retarget(anim, src)
	var p2: Dictionary = _build()
	var rig: NeonRig = p2["Rig"]
	var lib: AnimationLibrary = AnimationLibrary.new()
	lib.add_animation(&"mixamo", out)
	rig.player.add_animation_library(&"test", lib)
	rig.play_action(&"test/mixamo", 0.0)
	rig.step(0.01)
	var sk: Skeleton3D = p2["Skeleton"]
	var l0: Vector3 = sk.get_bone_global_pose(sk.find_bone("mixamorig_LeftArm")).origin
	var l1: Vector3 = sk.get_bone_global_pose(sk.find_bone("mixamorig_LeftForeArm")).origin
	var r0: Vector3 = sk.get_bone_global_pose(sk.find_bone("mixamorig_RightArm")).origin
	var r1: Vector3 = sk.get_bone_global_pose(sk.find_bone("mixamorig_RightForeArm")).origin
	assert_vector((l1 - l0).normalized()).is_equal_approx(Vector3.DOWN, Vector3.ONE * 0.06)
	assert_vector((r1 - r0).normalized()).is_equal_approx(Vector3.RIGHT, Vector3.ONE * 0.06)
