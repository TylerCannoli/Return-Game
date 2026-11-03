class_name NeonRig
extends Node
## Animation controller for a NeonMannequin skeleton (spec 20 task 2). Lives under
## the character's "Visual" next to its Skeleton3D and AnimationPlayer.
##
## Layers, applied in this order every frame:
## 1. base: one clip on the AnimationPlayer (crossfades on change). [method locomote]
##    picks idle / walk / run / strafe / walk_back from the velocity and plays it at
##    speed / reference speed, so planted feet never slide; [method play_action] overrides
##    it with a one-shot or looping full-body clip (melee, impaled, sit...).
## 2. upper: an upper-body clip blended over the base by weight ([method set_upper],
##    e.g. aim_pistol while walking, hands_up while seated).
## 3. aim pitch: chest, head and arms tilt toward the target ([method set_aim]).
## 4. additive one-shots: fire recoil, hit reacts ([method fire], [method hit]).
## 5. root offset (seated heights) added to the hips.
##
## Everything advances by the frame's [code]delta[/code], i.e. WORLD time: Surge slows
## the animation with the enemies. Far or off-screen characters update less often
## (the skipped time is carried, so they stay in step).
##
## The pivot nodes (the old NeonMannequin names: "Pelvis", "ShoulderR"...) start as a
## plain Node3D tree mirroring the bones: until a clip is played the rig is in manual
## mode, code may pose the pivots directly (the old API, e.g. the chase riders) and the
## rig copies them onto the bones. The first clip switches to animated mode: the pivots
## are re-parented flat under the Visual (no cascading transform updates) and each one
## that carries something (gear, weapons) gets its bone's pose every update.

signal footstep(right: bool)

const LOCO_BLEND: float = 0.22
const UPPER_RATE: float = 8.0
## Update every frame within this distance (m); every 2nd frame beyond, every 3rd off-screen.
const NEAR_LOD: float = 28.0

var skeleton: Skeleton3D
var player: AnimationPlayer
## Hips offset added after the clips (pose_sit's pelvis height).
var root_offset: Vector3 = Vector3.ZERO
## Locomotion step phase (radians: a footstep every PI). Grunt footsteps read it.
var step_phase: float = 0.0
## Scale of the Visual (children are smaller): strides shrink, so clips speed up.
var body_scale: float = 1.0
## Clips used by [method locomote] (swap "run" for "flee" etc.).
var walk_clip: StringName = &"walk"
var run_clip: StringName = &"run"
## Walk/run switch speed (m/s at scale 1).
var run_above: float = 2.3
var frozen: bool = false

var _pivots: Array[Node3D] = []  ## Per bone index.
var _rest: PackedVector3Array = PackedVector3Array()
var _sync: PackedInt32Array = PackedInt32Array()  ## Bones whose pivots carry something.
var _sync_scan: int = 0
var _manual: bool = true
var _base: StringName = &""
var _action: StringName = &""
var _action_loops: bool = false
var _upper_anim: Animation = null
var _upper_time: float = 0.0
var _upper_weight: float = 0.0
var _upper_target: float = 0.0
var _aim_pitch: float = 0.0
var _aim_weight: float = 0.0
var _aim_target_weight: float = 0.0
var _adds: Array = []  ## [Animation, time]
var _twist: float = 0.0
var _pending: float = 0.0
var _frame: int = 0
var _lod_offset: int = 0
var _last_pos: float = 0.0
var _upper_bones: PackedInt32Array = PackedInt32Array()
var _bone_hips: int = 0
var _bone_spine2: int = -1
var _bone_head: int = -1
var _bone_neck: int = -1
var _bone_arms: PackedInt32Array = PackedInt32Array()
var _spine: PackedInt32Array = PackedInt32Array()
var _shatter: Array = []  ## [bone index, PackedVector3Array model-space faces, rest origin]


func setup(skel: Skeleton3D, anim_player: AnimationPlayer, pivots_by_bone: Array[Node3D], shatter_faces: Array) -> void:
	skeleton = skel
	player = anim_player
	_pivots = pivots_by_bone
	_shatter = shatter_faces
	_rest.resize(skel.get_bone_count())
	for i: int in skel.get_bone_count():
		_rest[i] = skel.get_bone_rest(i).origin
	for b: String in RigClips.UPPER_BONES:
		_upper_bones.append(skel.find_bone("mixamorig_" + b))
	_bone_hips = skel.find_bone("mixamorig_Hips")
	_bone_spine2 = skel.find_bone("mixamorig_Spine2")
	_bone_neck = skel.find_bone("mixamorig_Neck")
	_bone_head = skel.find_bone("mixamorig_Head")
	_bone_arms = PackedInt32Array([skel.find_bone("mixamorig_LeftArm"), skel.find_bone("mixamorig_RightArm")])
	_spine = PackedInt32Array([skel.find_bone("mixamorig_Spine"), skel.find_bone("mixamorig_Spine1"), _bone_spine2])
	_lod_offset = randi() % 6


# --- API ----------------------------------------------------------------------------------

## True once a clip has been played (bones drive the pivots).
func is_animated() -> bool:
	return not _manual


## Base clip for standing still (idle, idle_phone, aim_pistol, sit...). Applies when
## [method locomote] sees no movement and no action is playing.
func set_base(clip: StringName, blend: float = LOCO_BLEND) -> void:
	_base = clip
	if _action == &"" and not _is_moving_clip(player.current_animation):
		_play(clip, blend, 1.0)


## Drives locomotion from a velocity in the character's own space (x right, -z forward),
## in m/s. Picks the clip and matches its playback speed to the stride.
func locomote(local_velocity: Vector3, base: StringName = &"") -> void:
	if base != &"":
		_base = base
	if _action != &"":
		return
	var flat: Vector2 = Vector2(local_velocity.x, local_velocity.z) / maxf(body_scale, 0.05)
	var speed: float = flat.length()  # at scale 1
	var clip: StringName = _base
	var rate: float = 1.0
	var cur: StringName = StringName(player.current_animation)
	var moving_now: bool = _is_moving_clip(cur)
	if speed > (0.35 if moving_now else 0.5):
		var fwd: float = -flat.y
		var side: float = flat.x
		if absf(side) > absf(fwd) * 1.3 and speed < run_above * 1.2:
			clip = &"strafe_right" if side > 0.0 else &"strafe_left"
		elif fwd < -0.3 and speed < run_above:
			clip = &"walk_back"
		else:
			var to_run: float = run_above * (0.9 if cur == run_clip else 1.0)
			clip = run_clip if speed > to_run else walk_clip
		rate = speed / float(RigClips.SPEED.get(String(clip), 1.0))
		rate = clampf(rate, 0.45, 2.2)
	_play(clip, LOCO_BLEND, rate)


## A full-body clip that overrides locomotion: one-shots return to the base when they
## end (melee, knife), loops hold until [method stop_action] (impaled, ride...).
## [param speed] < 0 plays it to fit [param fit_seconds] instead.
func play_action(clip: StringName, blend: float = 0.12, speed: float = 1.0, fit_seconds: float = 0.0) -> void:
	_go_animated()
	var anim: Animation = player.get_animation(clip)
	if anim == null:
		return
	if fit_seconds > 0.0:
		speed = anim.length / fit_seconds
	_action = clip
	_action_loops = anim.loop_mode != Animation.LOOP_NONE
	player.speed_scale = 1.0  # locomotion leaves its stride rate here
	player.play(clip, blend, speed)
	player.seek(0.0, true)


func stop_action(blend: float = 0.2) -> void:
	if _action == &"":
		return
	_action = &""
	_play(_base if _base != &"" else &"idle", blend, 1.0)


func current_action() -> StringName:
	return _action


## Upper-body layer: [param clip] blended over the base with [param weight] (eased).
func set_upper(clip: StringName, weight: float) -> void:
	_upper_target = clampf(weight, 0.0, 1.0)
	if clip != &"" and (_upper_anim == null or player.get_animation(clip) != _upper_anim):
		_upper_anim = player.get_animation(clip)
		_upper_time = 0.0


## Aim pitch (radians, + = up) applied to chest, head and arms with [param weight].
func set_aim(pitch: float, weight: float = 1.0) -> void:
	_aim_pitch = pitch
	_aim_target_weight = clampf(weight, 0.0, 1.0)


## Turns the torso by [param yaw] radians (+ = left), spread over the three spine bones
## (a rider aiming back, ride_aim). 0 = off.
func set_twist(yaw: float) -> void:
	_twist = yaw


## Pistol recoil (additive one-shot).
func fire() -> void:
	_add_shot(&"fire")


## Hit react (additive). [param from_front]: struck from the front (snaps back).
func hit(from_front: bool) -> void:
	_add_shot(&"hit_front" if from_front else &"hit_back")


## Plays one clip as a static pose on the pivots and stays in manual mode, so code can
## still adjust pivots afterwards (pose_sit for the legacy callers). Manual mode only.
## [param lower_only]: just the hips and legs (the old pose_sit left the arms alone).
func apply_pose(clip: StringName, time: float = 0.0, lower_only: bool = false) -> void:
	if not _manual:
		return
	var anim: Animation = player.get_animation(clip)
	if anim == null:
		return
	var pairs: PackedInt32Array = RigClips.track_bones(anim, skeleton)
	for i: int in range(0, pairs.size(), 2):
		var b: int = pairs[i + 1]
		if lower_only and not _is_lower(b):
			continue
		_pivots[b].quaternion = anim.rotation_track_interpolate(pairs[i], time)


func _is_lower(bone: int) -> bool:
	var nm: String = skeleton.get_bone_name(bone)
	return nm.ends_with("Hips") or nm.ends_with("UpLeg") or nm.ends_with("Leg") or nm.ends_with("Foot")


## Copies the current bone poses to every pivot now (before reading pivots' transforms).
func sync_all() -> void:
	if _manual:
		return
	for i: int in _pivots.size():
		_set_pivot(i)


## Faces of the body at its current pose in world space, for Shatter.
func append_shatter_triangles(out: PackedVector3Array) -> void:
	var sk: Transform3D = skeleton.global_transform
	for e: Array in _shatter:
		var b: int = e[0]
		var xf: Transform3D = sk * skeleton.get_bone_global_pose(b) * Transform3D(Basis(), -(e[2] as Vector3))
		for v: Vector3 in (e[1] as PackedVector3Array):
			out.append(xf * v)


## Advances everything by [param dt] now (tests, the anim gallery).
func step(dt: float) -> void:
	_advance(dt)


## Jumps the upper/aim layer weights to their targets (no easing).
func snap_layers() -> void:
	_upper_weight = _upper_target
	_aim_weight = _aim_target_weight


## Stops animating (the slow-shatter keeps the victim's last pose).
func freeze() -> void:
	frozen = true
	set_process(false)


# --- Frame --------------------------------------------------------------------------------

func _process(delta: float) -> void:
	if frozen or skeleton == null:
		return
	if _manual:
		for i: int in _pivots.size():
			skeleton.set_bone_pose_rotation(i, _pivots[i].quaternion)
			skeleton.set_bone_pose_position(i, _pivots[i].position)
		return
	_pending += delta
	_frame += 1
	var every: int = _lod_every()
	if every > 1 and (_frame + _lod_offset) % every != 0:
		return
	var dt: float = _pending
	_pending = 0.0
	_advance(dt)


func _advance(dt: float) -> void:
	var cur: StringName = StringName(player.current_animation)
	var before: float = player.current_animation_position
	player.advance(dt)
	_track_steps(cur, before)
	if _action != &"" and not _action_loops and not player.is_playing():
		stop_action(0.25)
	# Upper-body layer.
	_upper_weight = move_toward(_upper_weight, _upper_target, dt * UPPER_RATE)
	if _upper_anim != null and _upper_weight > 0.001:
		_upper_time = fposmod(_upper_time + dt, maxf(_upper_anim.length, 0.001))
		var pairs: PackedInt32Array = RigClips.track_bones(_upper_anim, skeleton)
		for i: int in range(0, pairs.size(), 2):
			var b: int = pairs[i + 1]
			if not _upper_bones.has(b):
				continue
			var q: Quaternion = _upper_anim.rotation_track_interpolate(pairs[i], _upper_time)
			skeleton.set_bone_pose_rotation(b, skeleton.get_bone_pose_rotation(b).slerp(q, _upper_weight))
	# Aim pitch: spread over chest, neck/head and the arms.
	_aim_weight = move_toward(_aim_weight, _aim_target_weight, dt * UPPER_RATE)
	if _aim_weight > 0.001 and absf(_aim_pitch) > 0.001:
		var p: float = _aim_pitch * _aim_weight
		_tilt(_bone_spine2, p * 0.35)
		_tilt(_bone_neck, p * 0.2)
		_tilt(_bone_head, p * 0.25)
		for b: int in _bone_arms:
			_tilt(b, p * 0.65)
	if _twist != 0.0:
		for b: int in _spine:
			skeleton.set_bone_pose_rotation(b, skeleton.get_bone_pose_rotation(b) * Quaternion(Vector3.UP, _twist / 3.0))
	# Additive one-shots.
	var i2: int = _adds.size() - 1
	while i2 >= 0:
		var e: Array = _adds[i2]
		var anim: Animation = e[0]
		var t: float = float(e[1]) + dt
		if t >= anim.length:
			_adds.remove_at(i2)
		else:
			e[1] = t
			var pairs: PackedInt32Array = RigClips.track_bones(anim, skeleton)
			for k: int in range(0, pairs.size(), 2):
				var b: int = pairs[k + 1]
				skeleton.set_bone_pose_rotation(b, skeleton.get_bone_pose_rotation(b) * anim.rotation_track_interpolate(pairs[k], t))
		i2 -= 1
	if root_offset != Vector3.ZERO:
		skeleton.set_bone_pose_position(_bone_hips, skeleton.get_bone_pose_position(_bone_hips) + root_offset)
	# Pivots that carry gear or weapons follow their bones.
	_sync_scan -= 1
	if _sync_scan <= 0:
		_rescan_sync()
	for b: int in _sync:
		_set_pivot(b)


func _tilt(bone: int, angle: float) -> void:
	if bone < 0:
		return
	skeleton.set_bone_pose_rotation(bone, skeleton.get_bone_pose_rotation(bone) * Quaternion(Vector3.RIGHT, angle))


func _set_pivot(b: int) -> void:
	_pivots[b].transform = skeleton.get_bone_global_pose(b)  # flat under the Visual, like the skeleton


## Bones whose pivot holds something other than child pivots (gear, weapons, props).
func _rescan_sync() -> void:
	_sync_scan = 30
	_sync.clear()
	for b: int in _pivots.size():
		for c: Node in _pivots[b].get_children():
			if not c.has_meta("pivot"):
				_sync.append(b)
				break


## Manual -> animated: every pivot moves flat under the Visual (the skeleton's parent,
## the skeleton at its origin), at its current pose.
func _go_animated() -> void:
	if not _manual:
		return
	_manual = false
	var visual: Node = skeleton.get_parent()
	for b: int in _pivots.size():
		skeleton.set_bone_pose_rotation(b, _pivots[b].quaternion)
		skeleton.set_bone_pose_position(b, _pivots[b].position)
	for b: int in _pivots.size():
		var n: Node3D = _pivots[b]
		if n.get_parent() != visual:
			n.get_parent().remove_child(n)
			visual.add_child(n)
		n.transform = skeleton.get_bone_global_pose(b)
	_sync_scan = 0


func _play(clip: StringName, blend: float, rate: float) -> void:
	if clip == &"":
		return
	_go_animated()
	var cur: StringName = StringName(player.current_animation)
	if cur == clip:
		player.speed_scale = rate
		return
	var keep_phase: bool = RigClips.is_locomotion(cur) and RigClips.is_locomotion(clip)
	var norm: float = 0.0
	if keep_phase and player.current_animation_length > 0.0:
		norm = player.current_animation_position / player.current_animation_length
	player.play(clip, blend)
	player.speed_scale = rate
	if keep_phase:
		player.seek(norm * player.current_animation_length, false)
		_last_pos = player.current_animation_position


func _is_moving_clip(clip: StringName) -> bool:
	return RigClips.is_locomotion(clip)


func _track_steps(cur: StringName, before: float) -> void:
	if not RigClips.is_locomotion(cur) or StringName(player.current_animation) != cur:
		return
	var length: float = player.current_animation_length
	if length <= 0.0:
		return
	var d: float = player.current_animation_position - before
	if d < -length * 0.5:
		d += length
	var prev: float = step_phase
	step_phase += d / length * TAU
	var steps: int = floori(step_phase / PI) - floori(prev / PI)
	if steps > 0:
		footstep.emit(posmod(floori(step_phase / PI), 2) == 0)


func _add_shot(clip: StringName) -> void:
	var anim: Animation = player.get_animation(clip)
	if anim == null:
		return
	for e: Array in _adds:
		if e[0] == anim:
			e[1] = 0.0
			return
	_adds.append([anim, 0.0])


func _lod_every() -> int:
	var cam: Camera3D = get_viewport().get_camera_3d()
	if cam == null:
		return 1
	var pos: Vector3 = skeleton.global_position
	var d2: float = cam.global_position.distance_squared_to(pos)
	if d2 > 16.0 and not cam.is_position_in_frustum(pos + Vector3.UP):
		return 3
	return 2 if d2 > NEAR_LOD * NEAR_LOD else 1
