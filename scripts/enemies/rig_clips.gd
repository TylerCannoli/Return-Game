class_name RigClips
extends RefCounted
## The character animation clips, authored in code (spec 20 task 2): one shared
## AnimationLibrary of bone tracks for the NeonMannequin skeleton (Mixamo bone names,
## identity rest rotations, so a clip key is just the joint's rotation from the
## standing rest pose). Locomotion is generated: foot paths with heel strike and
## toe-off, solved with two-bone leg IK, so planted feet move at exactly the clip's
## reference speed ([member SPEED]); NeonRig plays it at speed / reference so feet
## never slide. Everything else is hand-keyed poses.
##
## Conventions (degrees, Godot euler order YXZ): +X swings an arm/thigh forward,
## bends an elbow, lifts the toes, leans the spine/head back (look up); a knee bends
## with -X. +Y turns left. +Z on a left limb moves it in toward the body (right limb:
## out) — use [method _mirror] to write one side and copy it. Clavicles: L -Z / R +Z shrug.
## See docs/specs/20-visual-sprint.md.

const TRACK_PREFIX: String = "Skeleton:mixamorig_"
## Every bone a full-body clip keys (the AnimationPlayer runs non-deterministic, so a
## clip must set every bone it could inherit from the previous one; toes never move).
const ALL_BONES: Array[String] = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head",
	"LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand", "RightShoulder", "RightArm", "RightForeArm", "RightHand",
	"LeftUpLeg", "LeftLeg", "LeftFoot", "RightUpLeg", "RightLeg", "RightFoot"]
const UPPER_BONES: Array[String] = ["Spine2", "Neck", "Head", "LeftShoulder", "LeftArm", "LeftForeArm",
	"LeftHand", "RightShoulder", "RightArm", "RightForeArm", "RightHand"]

## Locomotion clips: reference speed (m/s at scale 1) at speed_scale 1.
const SPEED: Dictionary = {
	"walk": 1.4, "run": 3.6, "strafe_left": 1.6, "strafe_right": 1.6, "flee": 4.3, "walk_back": 1.3,
}

# Rest geometry (matches tools/blender/build_rig.py; checked by tests/test_rig.gd).
const HIPS: Vector3 = Vector3(0, 0.98, 0)
const HIP_OFFSET: float = 0.11
const HIP_DROP: float = 0.04
const THIGH: float = 0.45
const SHIN: float = 0.40
const ANKLE_Y: float = 0.09
const HEEL: Vector3 = Vector3(0, -0.09, 0.08)  ## Heel contact, foot space (from the ankle).
const TOE: Vector3 = Vector3(0, -0.09, -0.17)  ## Ball/toe contact.
## Local rest offsets of the upper chain (Godot axes), for arm IK.
const OFFSETS: Dictionary = {
	"Spine": Vector3(0, 0.08, 0), "Spine1": Vector3(0, 0.14, 0), "Spine2": Vector3(0, 0.12, 0),
	"LeftShoulder": Vector3(-0.06, 0.16, 0), "RightShoulder": Vector3(0.06, 0.16, 0),
	"LeftArm": Vector3(-0.2, 0.02, 0), "RightArm": Vector3(0.2, 0.02, 0),
	"LeftForeArm": Vector3(0.012, -0.275, 0), "RightForeArm": Vector3(-0.012, -0.275, 0),
	"LeftHand": Vector3(0.002, -0.25, 0), "RightHand": Vector3(-0.002, -0.25, 0),
}
## Vehicle geometry in the rider's model space (rest pose, before the seated hips offset):
## the chase motorcycle with the pelvis 8 cm over its RiderSeat (right side; mirror x),
## the armoured truck's wheel and dash from its DriverSeat / PassengerSeat (VehicleCrew).
const BIKE_BARS: Vector3 = Vector3(0.3, 0.93, -0.83)
const BIKE_PEGS: Vector3 = Vector3(0.17, 0.42, -0.16)
const TRUCK_WHEEL: Vector3 = Vector3(0.0, 1.5, -0.85)
const TRUCK_DASH: Vector3 = Vector3(0.13, 1.38, -1.15)
const UPPER_ARM: float = 0.275
const FOREARM: float = 0.25

static var _lib: AnimationLibrary = null
## Animation instance id -> PackedInt32Array of (track, bone index) pairs for rotation tracks.
static var _track_bones: Dictionary = {}


## The shared library (built once). Clip names: see [method clip_names].
static func library() -> AnimationLibrary:
	if _lib != null:
		return _lib
	_lib = AnimationLibrary.new()
	_build_locomotion()
	_build_idles()
	_build_combat()
	_build_seated()
	return _lib


static func clip_names() -> PackedStringArray:
	var out: PackedStringArray = PackedStringArray()
	for n: StringName in library().get_animation_list():
		out.append(String(n))
	return out


static func is_locomotion(clip: StringName) -> bool:
	return SPEED.has(String(clip))


## (track, bone) pairs of an animation's rotation tracks for [param skeleton] (cached).
static func track_bones(anim: Animation, skeleton: Skeleton3D) -> PackedInt32Array:
	var key: int = anim.get_instance_id()
	if _track_bones.has(key):
		return _track_bones[key]
	var pairs: PackedInt32Array = PackedInt32Array()
	for t: int in anim.get_track_count():
		if anim.track_get_type(t) != Animation.TYPE_ROTATION_3D:
			continue
		var b: int = skeleton.find_bone(String(anim.track_get_path(t).get_concatenated_subnames()))
		if b >= 0:
			pairs.append(t)
			pairs.append(b)
	_track_bones[key] = pairs
	return pairs


# --- Authoring helpers ----------------------------------------------------------------

## Adds a clip from keys [[time, pose], ...]. A pose maps a bone (short Mixamo name) to
## an euler in degrees; "pos" offsets the hips from rest. Bones missing in a key sit at rest.
## [param full]: key every bone and the hips position (clips the player plays); additive
## clips (sampled by NeonRig) only key what they move.
static func _add(clip_name: String, length: float, loop: bool, keys: Array,
		interp: Animation.InterpolationType = Animation.INTERPOLATION_LINEAR, full: bool = true) -> Animation:
	var anim: Animation = Animation.new()
	anim.length = length
	anim.loop_mode = Animation.LOOP_LINEAR if loop else Animation.LOOP_NONE
	var bones: Array[String] = []
	var has_pos: bool = full
	if full:
		bones.assign(ALL_BONES)
	for k: Array in keys:
		for b: String in (k[1] as Dictionary):
			if b == "pos":
				has_pos = true
			elif not bones.has(b):
				bones.append(b)
	for b: String in bones:
		var t: int = anim.add_track(Animation.TYPE_ROTATION_3D)
		anim.track_set_path(t, NodePath(TRACK_PREFIX + b))
		anim.track_set_interpolation_type(t, interp)
		for k: Array in keys:
			var e: Vector3 = (k[1] as Dictionary).get(b, Vector3.ZERO)
			anim.rotation_track_insert_key(t, k[0], _quat(e))
	if has_pos:
		var t: int = anim.add_track(Animation.TYPE_POSITION_3D)
		anim.track_set_path(t, NodePath(TRACK_PREFIX + "Hips"))
		anim.track_set_interpolation_type(t, interp)
		for k: Array in keys:
			anim.position_track_insert_key(t, k[0], HIPS + (k[1] as Dictionary).get("pos", Vector3.ZERO))
	_lib.add_animation(clip_name, anim)
	return anim


static func _quat(euler_deg: Vector3) -> Quaternion:
	return Quaternion.from_euler(euler_deg * (PI / 180.0))


## Left <-> right copy of a pose (Y and Z flip sign; hips x offset flips).
static func _mirror(pose: Dictionary) -> Dictionary:
	var out: Dictionary = {}
	for b: String in pose:
		var v: Vector3 = pose[b]
		var nb: String = b
		if b.begins_with("Left"):
			nb = "Right" + b.substr(4)
		elif b.begins_with("Right"):
			nb = "Left" + b.substr(5)
		out[nb] = Vector3(-v.x, v.y, v.z) if b == "pos" else Vector3(v.x, -v.y, -v.z)
	return out


## Pose a + b (euler sums: fine for the small offsets used here).
static func _sum(a: Dictionary, b: Dictionary) -> Dictionary:
	var out: Dictionary = a.duplicate()
	for k: String in b:
		out[k] = (out.get(k, Vector3.ZERO) as Vector3) + (b[k] as Vector3)
	return out


## Leg rotations that put the ankles at [param ankle_l]/[param ankle_r] (model space,
## Godot axes) with the feet pitched [param pitch_l]/[param pitch_r] degrees (+ = toes
## up) and turned [param yaw_l]/[param yaw_r], for hips at offset [param pos] / euler [param hips].
static func _legs(pos: Vector3, hips: Vector3, ankle_l: Vector3, ankle_r: Vector3,
		pitch_l: float = 0.0, pitch_r: float = 0.0, yaw_l: float = 0.0, yaw_r: float = 0.0) -> Dictionary:
	var out: Dictionary = {}
	var hb: Basis = Basis.from_euler(hips * (PI / 180.0))
	var hp: Vector3 = HIPS + pos
	for side: int in [-1, 1]:
		var nm: String = "Left" if side < 0 else "Right"
		var joint: Vector3 = hp + hb * Vector3(side * HIP_OFFSET, -HIP_DROP, 0)
		var ankle: Vector3 = ankle_l if side < 0 else ankle_r
		var to: Vector3 = ankle - joint
		var d: float = clampf(to.length(), 0.05, THIGH + SHIN - 0.002)
		var dir: Vector3 = to.normalized()
		var a: float = (THIGH * THIGH - SHIN * SHIN + d * d) / (2.0 * d)
		var h: float = sqrt(maxf(THIGH * THIGH - a * a, 0.0))
		var pole: Vector3 = Vector3(side * 0.12, 0.0, -1.0).normalized()  # knees forward, a touch out
		var perp: Vector3 = (pole - dir * pole.dot(dir)).normalized()
		var knee: Vector3 = joint + dir * a + perp * h
		var foot_at: Vector3 = joint + dir * d
		var thigh: Basis = _limb_basis(joint - knee, hb.x)
		var shin: Basis = _limb_basis(knee - foot_at, thigh.x)
		var yaw: float = yaw_l if side < 0 else yaw_r
		var pitch: float = pitch_l if side < 0 else pitch_r
		var foot: Basis = Basis(Vector3.UP, deg_to_rad(yaw)) * Basis(Vector3.RIGHT, deg_to_rad(pitch))
		out[nm + "UpLeg"] = _euler_deg(hb.inverse() * thigh)
		out[nm + "Leg"] = _euler_deg(thigh.inverse() * shin)
		out[nm + "Foot"] = _euler_deg(shin.inverse() * foot)
	return out


## Global transform (model space) of [param bone] for [param pose], walking the chain
## Hips > Spine > Spine1 > Spine2 > Shoulder > Arm > ForeArm > Hand.
static func _frame(pose: Dictionary, bone: String) -> Transform3D:
	var t: Transform3D = Transform3D(Basis.from_euler((pose.get("Hips", Vector3.ZERO) as Vector3) * (PI / 180.0)),
		HIPS + (pose.get("pos", Vector3.ZERO) as Vector3))
	if bone == "Hips":
		return t
	var side: String = "Left" if bone.begins_with("Left") else "Right"
	var chain: Array[String] = ["Spine", "Spine1", "Spine2", side + "Shoulder", side + "Arm", side + "ForeArm", side + "Hand"]
	for b: String in chain:
		t = t * Transform3D(Basis.from_euler((pose.get(b, Vector3.ZERO) as Vector3) * (PI / 180.0)), OFFSETS[b])
		if b == bone:
			break
	return t


## Two-bone arm IK: sets [param side] ("Left"/"Right") Arm and ForeArm in [param pose] so
## the wrist reaches [param wrist] (model space) with the elbow toward [param pole]
## (a direction). [param hand] is the wrist's own euler. Returns the pose.
static func _reach(pose: Dictionary, side: String, wrist: Vector3, pole: Vector3, hand: Vector3 = Vector3.ZERO) -> Dictionary:
	var clav: Transform3D = _frame(pose, side + "Shoulder")
	var s: Vector3 = clav * (OFFSETS[side + "Arm"] as Vector3)
	var to: Vector3 = wrist - s
	var d: float = clampf(to.length(), 0.08, UPPER_ARM + FOREARM - 0.004)
	var dir: Vector3 = to.normalized()
	var a: float = (UPPER_ARM * UPPER_ARM - FOREARM * FOREARM + d * d) / (2.0 * d)
	var h: float = sqrt(maxf(UPPER_ARM * UPPER_ARM - a * a, 0.0))
	var perp: Vector3 = pole - dir * pole.dot(dir)
	perp = perp.normalized() if perp.length() > 0.001 else Vector3.DOWN
	var e: Vector3 = s + dir * a + perp * h
	var w: Vector3 = s + dir * d
	var d1: Vector3 = (e - s).normalized()
	var d2: Vector3 = (w - e).normalized()
	var x: Vector3 = d1.cross(d2)
	if x.length() < 0.02:  # straight arm: keep the hinge level, elbow toward the pole
		x = pole.cross(-d1) if pole.cross(-d1).length() > 0.01 else clav.basis.x
	x = x.normalized()
	var upper: Basis = Basis(x, -d1, x.cross(-d1).normalized())
	var x2: Vector3 = (x - d2 * x.dot(d2)).normalized()
	var fore: Basis = Basis(x2, -d2, x2.cross(-d2).normalized())
	pose[side + "Arm"] = _euler_deg(clav.basis.inverse() * upper)
	pose[side + "ForeArm"] = _euler_deg(upper.inverse() * fore)
	pose[side + "Hand"] = hand
	return pose


## Model-space wrist position of [param side] for [param pose] (FK).
static func _wrist(pose: Dictionary, side: String) -> Vector3:
	return _frame(pose, side + "Hand").origin


## A limb frame whose +Y runs along [param up] (child joint -> parent joint), X near [param lateral].
static func _limb_basis(up: Vector3, lateral: Vector3) -> Basis:
	var y: Vector3 = up.normalized()
	var x: Vector3 = lateral - y * lateral.dot(y)
	if x.length() < 0.01:
		x = Vector3.RIGHT
	x = x.normalized()
	return Basis(x, y, x.cross(y).normalized())


static func _euler_deg(b: Basis) -> Vector3:
	return b.orthonormalized().get_euler() * (180.0 / PI)


## A standing pose with planted feet: hips offset/euler, feet at the default stance
## plus offsets ([param feet] = [left offset, right offset, left yaw, right yaw]).
static func _stand(pose: Dictionary, pos: Vector3, hips: Vector3, feet: Array = []) -> Dictionary:
	var fl: Vector3 = Vector3(-0.11, ANKLE_Y, 0.0) + (feet[0] if feet.size() > 0 else Vector3.ZERO)
	var fr: Vector3 = Vector3(0.11, ANKLE_Y, 0.0) + (feet[1] if feet.size() > 1 else Vector3.ZERO)
	var yl: float = feet[2] if feet.size() > 2 else 4.0
	var yr: float = feet[3] if feet.size() > 3 else -4.0
	var out: Dictionary = pose.duplicate()
	out["pos"] = pos
	out["Hips"] = hips
	out.merge(_legs(pos, hips, fl, fr, 0.0, 0.0, yl, yr), true)
	return out


# --- Locomotion -------------------------------------------------------------------------

## One gait cycle sampled into keys. Right heel strike at phase 0, left at 0.5 (NeonRig
## counts a footstep each half cycle). [param g]: speed, cycle, duty, lift, dir (unit
## motion direction, model space), track (half width), bob, roll (deg heel strike/toe off),
## upper (Callable(phase) -> pose), lean (hips pitch).
static func _gait(g: Dictionary) -> Array:
	var n: int = g.get("samples", 16)
	var v: float = g["speed"]
	var cycle: float = g["cycle"]
	var duty: float = g["duty"]
	var dir: Vector3 = g.get("dir", Vector3.FORWARD)
	var contact: float = v * cycle * duty
	var hs: float = g.get("heel", 14.0)
	var tof: float = g.get("toe", 28.0)
	var lift: float = g.get("lift", 0.12)
	var track: float = g.get("track", 0.1)
	var upper: Callable = g["upper"]
	var lean: float = g.get("lean", 0.0)
	var flight: bool = duty < 0.5
	# Pass 1: ankle targets and foot pitch per sample and side.
	var ankles: Array = []
	var pitches: Array = []
	for i: int in n:
		var ph: float = float(i) / n
		var row_a: Array = []
		var row_p: Array = []
		for side: int in [-1, 1]:
			var lp: float = fposmod(ph + (0.5 if side < 0 else 0.0), 1.0)
			var base: Vector3 = Vector3(side * track, ANKLE_Y, 0.0)
			var res: Array = _foot(lp, duty, contact, hs, tof, lift, dir, flight)
			row_a.append(base + (res[0] as Vector3))
			row_p.append(res[1])
		ankles.append(row_a)
		pitches.append(row_p)
	# Pass 2: hips height: the bob, capped so both legs reach their feet, smoothed.
	var reach: float = THIGH + SHIN - 0.012
	var hy: PackedFloat32Array = PackedFloat32Array()
	var cap: PackedFloat32Array = PackedFloat32Array()
	for i: int in n:
		var ph: float = float(i) / n
		var want: float = g.get("height", 0.0) + _bob(ph, g.get("bob", 0.02), duty, flight)
		var c: float = 1.0
		for s: int in 2:
			var a: Vector3 = ankles[i][s]
			var dx: float = a.x - (-1 if s == 0 else 1) * HIP_OFFSET
			var dz: float = a.z
			var up: float = sqrt(maxf(reach * reach - dx * dx - dz * dz, 0.0))
			c = minf(c, a.y + up + HIP_DROP - HIPS.y)
		cap.append(c)
		hy.append(minf(want, c))
	for pass_i: int in 3:
		var sm: PackedFloat32Array = hy.duplicate()
		for i: int in n:
			sm[i] = minf(0.25 * hy[(i + n - 1) % n] + 0.5 * hy[i] + 0.25 * hy[(i + 1) % n], cap[i])
		hy = sm
	# Pass 3: poses.
	var keys: Array = []
	for i: int in n:
		var ph: float = float(i) / n
		var c2: float = cos(TAU * ph)
		var hips: Vector3 = Vector3(lean, g.get("hips_yaw", 0.0) * c2, g.get("hips_roll", 0.0) * sin(TAU * ph * 2.0 - 0.6))
		var pos: Vector3 = Vector3(g.get("sway", 0.0) * c2, hy[i], 0.0)
		var pose: Dictionary = upper.call(ph)
		pose["pos"] = pos
		pose["Hips"] = hips
		var a: Array = ankles[i]
		var p: Array = pitches[i]
		pose.merge(_legs(pos, hips, a[0], a[1], p[0], p[1], 3.0, -3.0), true)
		keys.append([ph * cycle, pose])
	return keys


## Foot offset (from its neutral stance point) and pitch at leg phase [param lp].
static func _foot(lp: float, duty: float, contact: float, hs: float, tof: float, lift: float,
		dir: Vector3, flight: bool) -> Array:
	var flat_dir: Vector3 = Vector3(dir.x, 0.0, dir.z).normalized()
	var sagittal: bool = absf(flat_dir.z) > 0.7
	var roll: float = 1.0 if sagittal else 0.0
	if lp < duty:
		var s: float = lp / duty
		var ankle: Vector3 = flat_dir * (contact * 0.5 - s * contact)  # planted: slides back at exactly v
		var pitch: float = 0.0
		var heel_end: float = 0.18 if not flight else 0.0
		var toe_start: float = 0.62 if not flight else 0.55
		if s < heel_end:  # rolling down onto the heel
			pitch = hs * (1.0 - s / heel_end) * roll
			return [_pivot_about(ankle, pitch, HEEL), pitch]
		if s > toe_start:  # heel rising, rolling over the toes
			pitch = -tof * ((s - toe_start) / (1.0 - toe_start)) * roll
			return [_pivot_about(ankle, pitch, TOE), pitch]
		return [ankle, 0.0]
	var u: float = (lp - duty) / (1.0 - duty)
	var from: Vector3 = _pivot_about(flat_dir * (-contact * 0.5), -tof * roll, TOE)
	var to: Vector3 = _pivot_about(flat_dir * (contact * 0.5), hs * roll if not flight else 0.0, HEEL)
	var e: float = u * u * (3.0 - 2.0 * u)
	var p: Vector3 = from.lerp(to, e)
	# Lift early (the heel kicks up first in a run), then reach forward.
	var k: float = pow(sin(PI * pow(u, 0.75 if flight else 0.9)), 1.0)
	p.y += lift * k
	if flight:
		p += flat_dir * (-0.12 * sin(PI * minf(u * 1.6, 1.0)))  # heel tucks back under the hips
	var pitch2: float = lerpf(-tof * roll, (hs if not flight else 4.0) * roll, e) + (10.0 * k * roll)
	return [p, pitch2]


## Ankle offset when the foot pitches [param pitch] about a contact point (foot space)
## that stays where it would be with the foot flat at [param flat_ankle].
static func _pivot_about(flat_ankle: Vector3, pitch: float, contact_pt: Vector3) -> Vector3:
	var ground: Vector3 = flat_ankle + contact_pt
	return ground - Basis(Vector3.RIGHT, deg_to_rad(pitch)) * contact_pt - Vector3.ZERO


static func _bob(ph: float, amount: float, duty: float, flight: bool) -> float:
	if flight:  # lowest mid-stance, highest in the air
		return -amount * cos(TAU * 2.0 * (ph - duty * 0.5))
	return -amount * cos(TAU * 2.0 * (ph - 0.32))  # lowest just after each heel strike


static func _build_locomotion() -> void:
	var walk_upper: Callable = func(ph: float) -> Dictionary:
		var c: float = cos(TAU * (ph - 0.06))
		var p: Dictionary = {
			"LeftArm": Vector3(24.0 * c, 0, -5), "RightArm": Vector3(-24.0 * c, 0, 5),
			"LeftForeArm": Vector3(16.0 + 14.0 * maxf(c, 0.0), 0, 0), "RightForeArm": Vector3(16.0 + 14.0 * maxf(-c, 0.0), 0, 0),
			"Spine": Vector3(-2, 0, 0), "Spine2": Vector3(1.5 * sin(TAU * ph * 2.0), -7.0 * cos(TAU * ph), 0),
			"Neck": Vector3(2, 0, 0), "Head": Vector3(0, 3.0 * cos(TAU * ph), 0),
			"LeftHand": Vector3(-6, 0, 0), "RightHand": Vector3(-6, 0, 0),
		}
		return p
	_add("walk", 1.05, true, _gait({"speed": SPEED["walk"], "cycle": 1.05, "duty": 0.6, "lift": 0.11,
		"bob": 0.022, "hips_yaw": 6.0, "hips_roll": 3.0, "track": 0.1, "upper": walk_upper, "lean": -3.0}))
	var back: Callable = func(ph: float) -> Dictionary:
		var p: Dictionary = walk_upper.call(ph)
		p["Spine"] = Vector3(4, 0, 0)
		return p
	_add("walk_back", 1.0, true, _gait({"speed": SPEED["walk_back"], "cycle": 1.0, "duty": 0.6, "lift": 0.1,
		"bob": 0.018, "hips_yaw": 4.0, "hips_roll": 2.0, "track": 0.1, "upper": back, "heel": 4.0, "toe": 18.0,
		"dir": Vector3.BACK}))
	var run_upper: Callable = func(ph: float) -> Dictionary:
		var c: float = cos(TAU * (ph - 0.04))
		return {
			"LeftArm": Vector3(8.0 + 42.0 * c, 0, -8), "RightArm": Vector3(8.0 - 42.0 * c, 0, 8),
			"LeftForeArm": Vector3(88.0 + 12.0 * c, -10, 0), "RightForeArm": Vector3(88.0 - 12.0 * c, 10, 0),
			"LeftHand": Vector3(-10, 0, 0), "RightHand": Vector3(-10, 0, 0),
			"Spine": Vector3(-7, 0, 0), "Spine1": Vector3(-3, 0, 0), "Spine2": Vector3(-2, -10.0 * cos(TAU * ph), 0),
			"Neck": Vector3(6, 0, 0), "Head": Vector3(4, 4.0 * cos(TAU * ph), 0),
			"LeftShoulder": Vector3(0, 0, -2.0 * c), "RightShoulder": Vector3(0, 0, -2.0 * c),
		}
	_add("run", 0.72, true, _gait({"speed": SPEED["run"], "cycle": 0.72, "duty": 0.36, "lift": 0.2,
		"bob": 0.035, "height": -0.035, "hips_yaw": 9.0, "hips_roll": 4.0, "track": 0.085, "upper": run_upper,
		"lean": -6.0, "heel": 6.0, "toe": 34.0}))
	var flee_upper: Callable = func(ph: float) -> Dictionary:
		var s: float = sin(TAU * ph * 2.0)
		return {
			"LeftArm": Vector3(150, -25, -12 + 4.0 * s), "RightArm": Vector3(150, 25, 12 - 4.0 * s),
			"LeftForeArm": Vector3(105, 0, 0), "RightForeArm": Vector3(105, 0, 0),
			"LeftHand": Vector3(10, 0, 0), "RightHand": Vector3(10, 0, 0),
			"Spine": Vector3(-14, 0, 0), "Spine1": Vector3(-6, 0, 0), "Spine2": Vector3(-6, -6.0 * cos(TAU * ph), 0),
			"Neck": Vector3(-12, 0, 0), "Head": Vector3(-10, 0, 3.0 * s),
			"LeftShoulder": Vector3(0, 0, -12), "RightShoulder": Vector3(0, 0, 12),
		}
	_add("flee", 0.66, true, _gait({"speed": SPEED["flee"], "cycle": 0.66, "duty": 0.36, "lift": 0.2,
		"bob": 0.04, "height": -0.05, "hips_yaw": 10.0, "hips_roll": 5.0, "track": 0.09, "upper": flee_upper,
		"lean": -9.0, "heel": 6.0, "toe": 34.0}))
	for side: int in [-1, 1]:
		var strafe_upper: Callable = func(ph: float) -> Dictionary:
			var s: float = sin(TAU * ph * 2.0)
			return {
				"LeftArm": Vector3(6, 0, -6.0 - 3.0 * s), "RightArm": Vector3(6, 0, 6.0 + 3.0 * s),
				"LeftForeArm": Vector3(22, 0, 0), "RightForeArm": Vector3(22, 0, 0),
				"Spine2": Vector3(0, 0, side * 2.0 * s), "Head": Vector3(0, 0, -side * 2.0 * s), "Spine": Vector3(-2, 0, 0),
			}
		var nm: String = "strafe_right" if side > 0 else "strafe_left"
		_add(nm, 0.74, true, _gait({"speed": SPEED[nm], "cycle": 0.74, "duty": 0.58, "lift": 0.09,
			"bob": 0.018, "hips_roll": 3.0, "track": 0.14, "upper": strafe_upper, "dir": Vector3(side, 0, 0),
			"height": -0.02}))


# --- Idles ------------------------------------------------------------------------------

## A looping idle from a base pose: breathing, weight shift from foot to foot (feet stay
## planted: legs re-solved per key), plus [param extra] Callable(phase) -> pose offsets.
## "reachL"/"reachR" entries ([wrist, pole, hand euler]) in the base or the extra place
## a hand by arm IK after the spine is posed (extra wins).
static func _idle(clip_name: String, length: float, base: Dictionary, extra: Callable, shift: float = 0.025,
		feet: Array = [], crouch: float = 0.0, hips_lean: float = 0.0, n: int = 12) -> void:
	var keys: Array = []
	for i: int in n:
		var ph: float = float(i) / n
		var breath: float = sin(TAU * ph * 2.0)
		var w: float = sin(TAU * ph)
		var ex: Dictionary = extra.call(ph)
		var reaches: Dictionary = {}
		for src: Dictionary in [base, ex]:
			for k: String in ["reachL", "reachR"]:
				if src.has(k):
					reaches[k] = src[k]
		var pose: Dictionary = _sum(_strip_reach(base), {
			"Spine2": Vector3(1.6 * breath, 0, -1.5 * w), "Neck": Vector3(-0.8 * breath, 0, 0),
			"LeftShoulder": Vector3(0, 0, -1.2 * breath), "RightShoulder": Vector3(0, 0, 1.2 * breath),
			"Spine": Vector3(0, 0, 2.0 * w),
		})
		pose = _sum(pose, _strip_reach(ex))
		pose = _stand(pose, Vector3(shift * w, -0.012 - crouch + 0.006 * absf(w), 0), Vector3(hips_lean, 0, -2.5 * w), feet)
		for k: String in reaches:
			var r: Array = reaches[k]
			_reach(pose, "Left" if k == "reachL" else "Right", r[0], r[1], r[2] if r.size() > 2 else Vector3.ZERO)
		keys.append([ph * length, pose])
	_add(clip_name, length, true, keys)


static func _strip_reach(pose: Dictionary) -> Dictionary:
	var out: Dictionary = pose.duplicate()
	out.erase("reachL")
	out.erase("reachR")
	return out


static func _build_idles() -> void:
	var relaxed: Dictionary = {
		"LeftArm": Vector3(4, 0, -6), "RightArm": Vector3(4, 0, 6), "LeftForeArm": Vector3(14, 0, 0),
		"RightForeArm": Vector3(14, 0, 0), "LeftHand": Vector3(-4, 0, 0), "RightHand": Vector3(-4, 0, 0),
	}
	_idle("idle", 4.2, relaxed, func(ph: float) -> Dictionary:
		return {"Head": Vector3(0, 10.0 * sin(TAU * ph + 1.0), 0)})
	# On the phone: left hand at the ear, head tilted into it, weight on the right leg,
	# the weapon hand hanging; a slow nod while he listens.
	_idle("idle_phone", 5.0, {
		"reachL": [Vector3(-0.15, 1.64, -0.05), Vector3(-0.7, -1.0, 0.1), Vector3(-10, 70, 10)],
		"LeftShoulder": Vector3(0, 0, -4),
		"RightArm": Vector3(6, 0, 7), "RightForeArm": Vector3(12, 0, 0),
		"Head": Vector3(-4, 10, 12), "Neck": Vector3(-4, 0, 4), "Spine2": Vector3(0, 6, 0),
	}, func(ph: float) -> Dictionary:
		return {"Head": Vector3(5.0 * maxf(sin(TAU * ph * 3.0), 0.0), 0, 0),
			"RightArm": Vector3(3.0 * sin(TAU * ph), 0, 0)}, 0.035, [Vector3(0.03, 0, -0.06), Vector3(0, 0, 0.04), 14.0, -6.0])
	# Warming his hands at a fire: leaning in, hands held out low together, rubbing.
	_idle("idle_warm", 3.0, {
		"Spine": Vector3(-8, 0, 0), "Spine1": Vector3(-6, 0, 0), "Spine2": Vector3(-4, 0, 0), "Head": Vector3(-10, 0, 0),
	}, func(ph: float) -> Dictionary:
		var rub: float = sin(TAU * ph * 6.0) * maxf(sin(TAU * ph), 0.0)
		return {
			"reachL": [Vector3(-0.07, 1.06 + 0.02 * rub, -0.42), Vector3(-1, -1, 0.4), Vector3(0, -40, 0)],
			"reachR": [Vector3(0.07, 1.06 - 0.02 * rub, -0.42), Vector3(1, -1, 0.4), Vector3(0, 40, 0)],
		}, 0.015, [Vector3(-0.02, 0, -0.05), Vector3(0.02, 0, 0.06), 10.0, -12.0], 0.03, 0.0, 24)
	# On guard: weapon held low across the body in both hands, head scanning.
	_idle("idle_guard", 6.0, {
		"reachR": [Vector3(0.1, 0.98, -0.22), Vector3(1, -0.6, 0.6), Vector3(0, 0, -20)],
		"reachL": [Vector3(0.0, 1.0, -0.25), Vector3(-1, -0.6, 0.5), Vector3(0, 0, 20)],
		"Spine2": Vector3(0, -4, 0),
	}, func(ph: float) -> Dictionary:
		return {"Head": Vector3(0, 28.0 * sin(TAU * ph), 0), "Neck": Vector3(0, 8.0 * sin(TAU * ph), 0)},
		0.02, [Vector3(-0.04, 0, -0.08), Vector3(0.04, 0, 0.07), 18.0, -14.0], 0.02)
	# Talking: weight shifts, both hands gesturing on their own rhythm, nods.
	_idle("talk", 4.0, relaxed, func(ph: float) -> Dictionary:
		var a: float = maxf(sin(TAU * ph * 2.0), 0.0)
		var b: float = maxf(sin(TAU * ph * 3.0 + 1.3), 0.0)
		return {
			"reachR": [Vector3(0.2 + 0.06 * a, 1.06 + 0.14 * a, -0.26 - 0.1 * a), Vector3(1, -1, 0.3), Vector3(-30.0 * a, 0, -20.0 * a)],
			"reachL": [Vector3(-0.22 - 0.04 * b, 1.0 + 0.12 * b, -0.18 - 0.1 * b), Vector3(-1, -1, 0.3), Vector3(-25.0 * b, 0, 15.0 * b)],
			"Head": Vector3(5.0 * sin(TAU * ph * 4.0), 12.0 * sin(TAU * ph), 4.0 * sin(TAU * ph * 2.0)),
			"Spine2": Vector3(0, 6.0 * sin(TAU * ph), 0),
		}, 0.02, [], 0.0, 0.0, 16)
	# Hands up (surrender; an upper-body layer: the seated target raises them).
	var up: Dictionary = {"Head": Vector3(8, 0, 0), "LeftShoulder": Vector3(0, 0, -10), "RightShoulder": Vector3(0, 0, 10)}
	_reach(up, "Left", Vector3(-0.36, 1.78, -0.1), Vector3(-1, -1, 0.2), Vector3(-20, 0, 0))
	_reach(up, "Right", Vector3(0.36, 1.78, -0.1), Vector3(1, -1, 0.2), Vector3(-20, 0, 0))
	_add("hands_up", 1.0, true, [[0.0, up]])
	# Reaching forward (Rena, at the crash).
	var reach: Dictionary = {"Spine2": Vector3(-8, 0, 0), "Head": Vector3(6, 0, 0)}
	_reach(reach, "Left", Vector3(-0.14, 1.36, -0.5), Vector3(-1, -1, 0), Vector3(-20, 0, 0))
	_reach(reach, "Right", Vector3(0.16, 1.3, -0.48), Vector3(1, -1, 0), Vector3(-20, 0, 0))
	_add("reach", 1.0, true, [[0.0, reach]])


# --- Combat -----------------------------------------------------------------------------

static func _build_combat() -> void:
	# Two-handed pistol stance, gun on the eye line (pitch added in code: NeonRig.set_aim).
	var aim: Dictionary = {
		"RightShoulder": Vector3(0, -6, 4), "LeftShoulder": Vector3(0, 12, 0),
		"Spine2": Vector3(-3, 8, 0), "Spine1": Vector3(0, 4, 0), "Neck": Vector3(-2, -6, 0), "Head": Vector3(-4, -6, 3),
	}
	var stance_feet: Array = [Vector3(-0.04, 0, -0.12), Vector3(0.05, 0, 0.1), 16.0, -20.0]
	var keys: Array = []
	for i: int in 4:
		var ph: float = i / 4.0
		var b: float = sin(TAU * ph)
		var pose: Dictionary = _stand(_sum(aim, {"Spine2": Vector3(0.8 * b, 0, 0)}), Vector3(0.01, -0.035, 0), Vector3(0, 6, 0), stance_feet)
		_reach(pose, "Right", Vector3(0.07, 1.47 + 0.004 * b, -0.5), Vector3(1, -0.4, 0), Vector3(0, 0, 14))
		var grip: Vector3 = _wrist(pose, "Right") + Vector3(-0.045, -0.035, 0.05)
		_reach(pose, "Left", grip, Vector3(-1, -1, 0.2), Vector3(0, -30, -20))
		keys.append([ph * 3.0, pose])
	_add("aim_pistol", 3.0, true, keys)
	# Recoil: additive (offsets from rest), the gun kicks up and the shoulders take it.
	_add("fire", 0.26, false, [
		[0.0, {"RightArm": Vector3.ZERO, "RightForeArm": Vector3.ZERO, "LeftArm": Vector3.ZERO, "Spine2": Vector3.ZERO,
			"Head": Vector3.ZERO, "RightHand": Vector3.ZERO}],
		[0.035, {"RightArm": Vector3(14, 0, 0), "RightForeArm": Vector3(10, 0, 0), "LeftArm": Vector3(9, 0, 0),
			"Spine2": Vector3(4, 0, 0), "Head": Vector3(3, 0, 0), "RightHand": Vector3(12, 0, 0)}],
		[0.26, {"RightArm": Vector3.ZERO, "RightForeArm": Vector3.ZERO, "LeftArm": Vector3.ZERO, "Spine2": Vector3.ZERO,
			"Head": Vector3.ZERO, "RightHand": Vector3.ZERO}],
	], Animation.INTERPOLATION_LINEAR, false)
	# Hit reacts: additive jolts. front = struck from the front (snaps back).
	var zero: Dictionary = {"Spine": Vector3.ZERO, "Spine2": Vector3.ZERO, "Head": Vector3.ZERO, "Neck": Vector3.ZERO,
		"LeftArm": Vector3.ZERO, "RightArm": Vector3.ZERO, "LeftForeArm": Vector3.ZERO, "RightForeArm": Vector3.ZERO,
		"Hips": Vector3.ZERO}
	_add("hit_front", 0.45, false, [[0.0, zero],
		[0.06, {"Spine": Vector3(12, 6, 0), "Spine2": Vector3(14, 8, 4), "Head": Vector3(22, -10, 6), "Neck": Vector3(8, 0, 0),
			"LeftArm": Vector3(-14, 0, -18), "RightArm": Vector3(-10, 0, 16), "LeftForeArm": Vector3(18, 0, 0),
			"RightForeArm": Vector3(14, 0, 0), "Hips": Vector3(4, 0, 0)}],
		[0.2, {"Spine": Vector3(4, 2, 0), "Spine2": Vector3(5, 3, 1), "Head": Vector3(6, -3, 2), "LeftArm": Vector3(-4, 0, -6),
			"RightArm": Vector3(-3, 0, 5)}],
		[0.45, zero]], Animation.INTERPOLATION_LINEAR, false)
	_add("hit_back", 0.45, false, [[0.0, zero],
		[0.06, {"Spine": Vector3(-14, -5, 0), "Spine2": Vector3(-12, -6, -3), "Head": Vector3(-16, 8, -4), "Neck": Vector3(-6, 0, 0),
			"LeftArm": Vector3(22, 0, -14), "RightArm": Vector3(18, 0, 14), "LeftForeArm": Vector3(16, 0, 0),
			"RightForeArm": Vector3(16, 0, 0), "Hips": Vector3(-5, 0, 0)}],
		[0.2, {"Spine": Vector3(-5, -2, 0), "Spine2": Vector3(-4, -2, -1), "Head": Vector3(-5, 3, 0)}],
		[0.45, zero]], Animation.INTERPOLATION_LINEAR, false)
	# Pipe: overhead wind-up (normalised to 1 s; played at 1/telegraph speed) and the swing.
	var ready: Dictionary = {
		"RightArm": Vector3(40, 10, 10), "RightForeArm": Vector3(55, 0, 0), "RightHand": Vector3(-10, 0, 0),
		"LeftArm": Vector3(30, -16, -8), "LeftForeArm": Vector3(70, 0, 0), "LeftHand": Vector3(-10, 0, 0),
		"Spine": Vector3(-6, 0, 0), "Spine2": Vector3(-4, 0, 0), "Head": Vector3(4, 0, 0),
	}
	var ready_feet: Array = [Vector3(-0.04, 0, -0.14), Vector3(0.05, 0, 0.12), 14.0, -22.0]
	var windup: Dictionary = {
		"RightArm": Vector3(168, -10, 24), "RightForeArm": Vector3(105, 0, 0), "RightHand": Vector3(-30, 0, 0),
		"RightShoulder": Vector3(0, 0, 16),
		"LeftArm": Vector3(58, -20, -10), "LeftForeArm": Vector3(40, 0, 0), "LeftHand": Vector3(-20, 0, 0),
		"Spine": Vector3(6, -10, 0), "Spine1": Vector3(4, -10, 0), "Spine2": Vector3(6, -16, 4), "Head": Vector3(-6, 22, 0),
	}
	_add("melee_ready", 2.0, true, [[0.0, _stand(ready, Vector3(0, -0.05, 0), Vector3(-4, 6, 0), ready_feet)],
		[1.0, _stand(_sum(ready, {"RightArm": Vector3(4, 0, 0), "Spine2": Vector3(2, 0, 0)}), Vector3(0, -0.06, 0),
			Vector3(-4, 6, 0), ready_feet)]])
	_add("melee_windup", 1.0, false, [
		[0.0, _stand(ready, Vector3(0, -0.05, 0), Vector3(-4, 6, 0), ready_feet)],
		[0.75, _stand(windup, Vector3(0.0, -0.03, 0.03), Vector3(4, -12, 0), ready_feet)],
		[1.0, _stand(_sum(windup, {"RightArm": Vector3(8, 0, 0), "Spine2": Vector3(3, -4, 0)}), Vector3(0.0, -0.03, 0.04),
			Vector3(5, -14, 0), ready_feet)],
	])
	var strike: Dictionary = {
		"RightArm": Vector3(62, 18, -10), "RightForeArm": Vector3(8, 0, 0), "RightHand": Vector3(20, 0, 0),
		"LeftArm": Vector3(10, -10, -20), "LeftForeArm": Vector3(40, 0, 0),
		"Spine": Vector3(-16, 12, 0), "Spine1": Vector3(-8, 10, 0), "Spine2": Vector3(-10, 18, -4), "Head": Vector3(10, -16, 0),
	}
	var follow: Dictionary = {
		"RightArm": Vector3(18, 32, -24), "RightForeArm": Vector3(20, 0, 0), "RightHand": Vector3(10, 0, 0),
		"LeftArm": Vector3(-6, -6, -24), "LeftForeArm": Vector3(36, 0, 0),
		"Spine": Vector3(-20, 16, 0), "Spine1": Vector3(-8, 12, 0), "Spine2": Vector3(-8, 22, -6), "Head": Vector3(12, -18, 0),
	}
	_add("melee_swing", 0.55, false, [
		[0.0, _stand(_sum(windup, {"RightArm": Vector3(8, 0, 0)}), Vector3(0, -0.03, 0.04), Vector3(5, -14, 0), ready_feet)],
		[0.07, _stand(strike, Vector3(0, -0.08, -0.08), Vector3(-10, 14, 0), ready_feet)],
		[0.18, _stand(follow, Vector3(0, -0.1, -0.1), Vector3(-14, 20, 0), ready_feet)],
		[0.55, _stand(ready, Vector3(0, -0.05, 0), Vector3(-4, 6, 0), ready_feet)],
	])
	# Knife: low pull-back, then a gutting thrust.
	var knife_back: Dictionary = {
		"RightArm": Vector3(-28, 10, 16), "RightForeArm": Vector3(105, 0, 0), "RightHand": Vector3(-20, 0, 0),
		"LeftArm": Vector3(52, -22, -6), "LeftForeArm": Vector3(58, 0, 0), "LeftHand": Vector3(-25, 0, 0),
		"Spine": Vector3(-4, -14, 0), "Spine1": Vector3(-2, -10, 0), "Spine2": Vector3(-2, -14, 0), "Head": Vector3(4, 22, 0),
	}
	var thrust: Dictionary = {
		"RightArm": Vector3(82, 16, -4), "RightForeArm": Vector3(6, 0, 0), "RightHand": Vector3(-8, 0, 0),
		"LeftArm": Vector3(8, -6, -20), "LeftForeArm": Vector3(70, 0, 0),
		"Spine": Vector3(-14, 14, 0), "Spine1": Vector3(-6, 10, 0), "Spine2": Vector3(-8, 16, 0), "Head": Vector3(10, -18, 0),
	}
	_add("knife_windup", 1.0, false, [
		[0.0, _stand(ready, Vector3(0, -0.05, 0), Vector3(-4, 6, 0), ready_feet)],
		[0.8, _stand(knife_back, Vector3(0, -0.07, 0.03), Vector3(-6, -10, 0), ready_feet)],
		[1.0, _stand(_sum(knife_back, {"RightArm": Vector3(-6, 0, 0)}), Vector3(0, -0.08, 0.04), Vector3(-6, -12, 0), ready_feet)],
	])
	_add("knife_stab", 0.5, false, [
		[0.0, _stand(knife_back, Vector3(0, -0.08, 0.04), Vector3(-6, -12, 0), ready_feet)],
		[0.08, _stand(thrust, Vector3(0, -0.1, -0.12), Vector3(-12, 14, 0), ready_feet)],
		[0.2, _stand(thrust, Vector3(0, -0.1, -0.12), Vector3(-12, 14, 0), ready_feet)],
		[0.5, _stand(ready, Vector3(0, -0.05, 0), Vector3(-4, 6, 0), ready_feet)],
	])
	# Run through by the claw: lifted onto the blade, arms flung out, head thrown back,
	# legs hanging, trembling (linear keys).
	var imp: Dictionary = {
		"pos": Vector3(0, 0.07, 0.02), "Hips": Vector3(6, 0, 0),
		"Spine": Vector3(12, 0, 0), "Spine1": Vector3(8, 0, 0), "Spine2": Vector3(12, 0, 0), "Neck": Vector3(16, 0, 0),
		"Head": Vector3(30, 0, 0),
		"LeftShoulder": Vector3(0, 0, -14), "RightShoulder": Vector3(0, 0, 14),
		"LeftArm": Vector3(40, 0, -68), "RightArm": Vector3(40, 0, 68),
		"LeftForeArm": Vector3(24, 0, 0), "RightForeArm": Vector3(24, 0, 0),
		"LeftHand": Vector3(-28, 0, 0), "RightHand": Vector3(-28, 0, 0),
		"LeftUpLeg": Vector3(10, 0, -3), "RightUpLeg": Vector3(4, 0, 3), "LeftLeg": Vector3(-18, 0, 0),
		"RightLeg": Vector3(-10, 0, 0), "LeftFoot": Vector3(-34, 0, 0), "RightFoot": Vector3(-30, 0, 0),
	}
	var trem: Array = []
	var shakes: Array[Vector3] = [Vector3(2.5, 1.5, -2), Vector3(-2, -2, 2.5), Vector3(1.5, 2.5, 1), Vector3(-2.5, -1, -1.5),
		Vector3(2, -2.5, 2), Vector3(-1.5, 2, -2.5)]
	for i: int in shakes.size():
		var s: Vector3 = shakes[i]
		trem.append([i * 0.06, _sum(imp, {"Head": s, "LeftArm": Vector3(s.y, 0, s.x), "RightArm": Vector3(s.z, 0, s.y),
			"LeftForeArm": Vector3(s.x * 2.0, 0, 0), "RightForeArm": Vector3(s.z * 2.0, 0, 0), "Spine2": s * 0.4,
			"LeftLeg": Vector3(s.y * 1.5, 0, 0), "RightLeg": Vector3(s.x * 1.5, 0, 0)})])
	_add("impaled", shakes.size() * 0.06, true, trem, Animation.INTERPOLATION_LINEAR)


# --- Seated -----------------------------------------------------------------------------

static func _build_seated() -> void:
	# Car seat / chair. Hips height is set by NeonRig.root_offset (pose_sit's pelvis_y).
	var sit: Dictionary = {
		"pos": Vector3.ZERO, "Hips": Vector3(-4, 0, 0), "Spine": Vector3(4, 0, 0), "Spine2": Vector3(2, 0, 0),
		"Head": Vector3(-4, 0, 0),
		"LeftUpLeg": Vector3(90, 0, -5), "RightUpLeg": Vector3(90, 0, 5), "LeftLeg": Vector3(-92, 0, 0),
		"RightLeg": Vector3(-88, 0, 0), "LeftFoot": Vector3(4, 0, 0), "RightFoot": Vector3(2, 0, 0),
	}
	var keys: Array = []
	for i: int in 8:
		var ph: float = i / 8.0
		var pose: Dictionary = _sum(sit, {"Spine2": Vector3(1.5 * sin(TAU * ph * 2.0), 0, 0),
			"Head": Vector3(0, 14.0 * sin(TAU * ph), 2.0 * sin(TAU * ph * 2.0))})
		_reach(pose, "Left", Vector3(-0.17, 1.03, -0.3), Vector3(-1, -0.2, 0.7), Vector3(-30, 0, 0))
		_reach(pose, "Right", Vector3(0.17, 1.03, -0.3), Vector3(1, -0.2, 0.7), Vector3(-30, 0, 0))
		keys.append([ph * 5.0, pose])
	_add("sit", 5.0, true, keys)
	# Desk (the target): forearms forward on the desk top, head down to the papers.
	var desk: Array = []
	for i: int in 2:
		var pose: Dictionary = _sum(sit, {"Spine": Vector3(-8, 0, 0), "Spine2": Vector3(-4 + i, 0, 0),
			"Head": Vector3(-10 - 3 * i, 6 * i, 0)})
		_reach(pose, "Left", Vector3(-0.16, 1.2, -0.44), Vector3(-1, -0.6, 0.5), Vector3(-10, 0, 0))
		_reach(pose, "Right", Vector3(0.16 + 0.02 * i, 1.2, -0.44 - 0.03 * i), Vector3(1, -0.6, 0.5), Vector3(-10, 0, 0))
		desk.append([2.0 * i, pose])
	_add("sit_desk", 4.0, true, desk)
	# On a swing / holding on (Rena): hands up on the chains, legs kicking.
	var swing_keys: Array = []
	for i: int in 8:
		var ph: float = i / 8.0
		var k: float = sin(TAU * ph)
		var pose: Dictionary = _sum(sit, {
			"LeftUpLeg": Vector3(8.0 * k, 0, 0), "RightUpLeg": Vector3(-8.0 * k, 0, 0),
			"LeftLeg": Vector3(28.0 * k, 0, 0), "RightLeg": Vector3(-28.0 * k, 0, 0), "Head": Vector3(6, 0, 0)})
		_reach(pose, "Left", Vector3(-0.24, 1.6, -0.06), Vector3(-1, -0.5, 0.3), Vector3(0, 0, 0))
		_reach(pose, "Right", Vector3(0.24, 1.6, -0.06), Vector3(1, -0.5, 0.3), Vector3(0, 0, 0))
		swing_keys.append([ph * 1.4, pose])
	_add("sit_swing", 1.4, true, swing_keys)
	# Motorcycle (the chase bike, VehicleCrew): hips 8 cm over RiderSeat, a racing tuck,
	# knees on the tank, feet back on the pegs, hands on the clip-ons, head up.
	var ride: Dictionary = {
		"pos": Vector3.ZERO, "Hips": Vector3(-22, 0, 0),
		"Spine": Vector3(-16, 0, 0), "Spine1": Vector3(-12, 0, 0), "Spine2": Vector3(-10, 0, 0), "Neck": Vector3(22, 0, 0),
		"Head": Vector3(30, 0, 0),
	}
	ride.merge(_legs(Vector3.ZERO, ride["Hips"], BIKE_PEGS * Vector3(-1, 1, 1), BIKE_PEGS, -25.0, -25.0, 6.0, -6.0), true)
	var ride_keys: Array = []
	for i: int in 6:
		var ph: float = i / 6.0
		var pose: Dictionary = _sum(ride, {"Spine2": Vector3(1.0 * sin(TAU * ph * 2.0), 0, 1.5 * sin(TAU * ph)),
			"Head": Vector3(0, 0, -1.5 * sin(TAU * ph)), "pos": Vector3(0, 0.006 * sin(TAU * ph * 2.0), 0)})
		_reach(pose, "Left", BIKE_BARS * Vector3(-1, 1, 1), Vector3(-1, -0.4, 0.5), Vector3(-25, 0, 0))
		_reach(pose, "Right", BIKE_BARS, Vector3(1, -0.4, 0.5), Vector3(-25, 0, 0))
		ride_keys.append([ph * 1.2, pose])
	_add("ride", 1.2, true, ride_keys)
	# One hand off the bars, sat up and turned: the pistol arm points straight out to the
	# chest's right. NeonRig.set_twist turns the torso (and so the arm) onto the target.
	var aim_side: Dictionary = _sum(ride, {
		"Hips": Vector3(10, 0, 0), "Spine": Vector3(10, -8, 0), "Spine1": Vector3(6, -8, 0), "Spine2": Vector3(6, -10, 0),
		"Neck": Vector3(-20, -30, 0), "Head": Vector3(-24, -40, 0), "RightShoulder": Vector3(0, 0, 8),
	})
	var shoulder: Vector3 = _frame(aim_side, "RightShoulder") * (OFFSETS["RightArm"] as Vector3)
	var chest: Basis = _frame(aim_side, "Spine2").basis
	_reach(aim_side, "Right", shoulder + (chest * Vector3(1, 0.05, 0.05)).normalized() * 0.52, Vector3(0, -1, 0.3), Vector3(0, 0, 8))
	_reach(aim_side, "Left", BIKE_BARS * Vector3(-1, 1, 1), Vector3(-1, -0.4, 0.5), Vector3(-25, 0, 0))
	_add("ride_aim", 1.0, true, [[0.0, aim_side], [0.5, _sum(aim_side, {"Spine2": Vector3(0.6, 0, 0)})]])
	# The truck cab (VehicleCrew): driving, hands on the wheel, leaning in.
	var drive: Dictionary = _sum(sit, {"Spine": Vector3(-10, 0, 0), "Spine2": Vector3(-6, 0, 0), "Head": Vector3(8, 0, 0)})
	_reach(drive, "Left", TRUCK_WHEEL + Vector3(-0.17, 0, 0), Vector3(-1, -1, 0.3), Vector3(-30, 0, 0))
	_reach(drive, "Right", TRUCK_WHEEL + Vector3(0.17, 0, 0), Vector3(1, -1, 0.3), Vector3(-30, 0, 0))
	_add("drive", 2.0, true, [[0.0, drive], [1.0, _sum(drive, {"Spine2": Vector3(0, 0, 1.5), "Head": Vector3(0, 6, 0)})]])
	# Passenger braced on the dash with one hand, leaning forward, watching the road.
	var brace: Dictionary = _sum(sit, {"Spine": Vector3(-10, -4, 0), "Spine2": Vector3(-6, -8, 0), "Head": Vector3(6, -20, 0)})
	_reach(brace, "Right", TRUCK_DASH, Vector3(1, -1, 0.3), Vector3(-40, 0, 0))
	_reach(brace, "Left", Vector3(-0.17, 1.02, -0.32), Vector3(-1, -0.3, 0.6), Vector3(-30, 0, 0))
	_add("sit_brace", 2.0, true, [[0.0, brace], [1.0, _sum(brace, {"Head": Vector3(0, -8, 0)})]])


# --- Mixamo drop-in ---------------------------------------------------------------------

## Bone -> the child joint that gives its direction (for rest-pose alignment).
const AIM_CHILD: Dictionary = {
	"Hips": "Spine", "Spine": "Spine1", "Spine1": "Spine2", "Spine2": "Neck", "Neck": "Head",
	"LeftShoulder": "LeftArm", "LeftArm": "LeftForeArm", "LeftForeArm": "LeftHand",
	"RightShoulder": "RightArm", "RightArm": "RightForeArm", "RightForeArm": "RightHand",
	"LeftUpLeg": "LeftLeg", "LeftLeg": "LeftFoot", "LeftFoot": "LeftToeBase",
	"RightUpLeg": "RightLeg", "RightLeg": "RightFoot", "RightFoot": "RightToeBase",
}


## Converts a clip made for another skeleton with Mixamo bone names (an imported Mixamo
## FBX/GLB: bones "mixamorig_Hips"..., any rest pose, T-pose included, any bone rolls)
## into a clip for the NeonMannequin rig, sampled at [param fps]. Per bone, the source's
## rotation from its rest pose (in world space) is applied to our bone after turning our
## rest direction onto the source's; hips motion is scaled by leg length. Add the result
## with [code]RigClips.library().add_animation(name, anim)[/code].
static func retarget(src: Animation, src_skel: Skeleton3D, fps: float = 30.0) -> Animation:
	var ours: Array = NeonMannequin.rig_rest()  # [[name, parent, local, global]]
	var ours_index: Dictionary = {}
	for i: int in ours.size():
		ours_index[ours[i][0]] = i
	# Source tracks by bone short name.
	var rot_tracks: Dictionary = {}
	var hips_pos_track: int = -1
	for t: int in src.get_track_count():
		var bone: String = String(src.track_get_path(t).get_concatenated_subnames())
		var short: String = bone.trim_prefix("mixamorig_").trim_prefix("mixamorig:")
		if src.track_get_type(t) == Animation.TYPE_ROTATION_3D:
			rot_tracks[short] = t
		elif src.track_get_type(t) == Animation.TYPE_POSITION_3D and short == "Hips":
			hips_pos_track = t
	var src_index: Dictionary = {}
	for b: int in src_skel.get_bone_count():
		src_index[src_skel.get_bone_name(b).trim_prefix("mixamorig_").trim_prefix("mixamorig:")] = b
	# Rest alignment per bone: our rest direction -> the source's rest direction (world).
	var align: Dictionary = {}
	for i: int in ours.size():
		var nm: String = ours[i][0]
		var parent: int = ours[i][1]
		var c: Basis = align.get(ours[parent][0], Basis()) if parent >= 0 else Basis()
		if AIM_CHILD.has(nm) and ours_index.has(AIM_CHILD[nm]) and src_index.has(nm) and src_index.has(AIM_CHILD[nm]):
			var our_dir: Vector3 = (ours[ours_index[AIM_CHILD[nm]]][3] as Vector3) - (ours[i][3] as Vector3)
			var s0: Vector3 = src_skel.get_bone_global_rest(src_index[nm]).origin
			var s1: Vector3 = src_skel.get_bone_global_rest(src_index[AIM_CHILD[nm]]).origin
			c = _arc(our_dir.normalized(), (s1 - s0).normalized())
		align[nm] = c
	var src_hip_h: float = maxf(src_skel.get_bone_global_rest(src_index.get("Hips", 0)).origin.y, 0.01)
	var hips_scale: float = HIPS.y / src_hip_h
	var src_hips_rest: Vector3 = src_skel.get_bone_rest(src_index.get("Hips", 0)).origin
	var out: Animation = Animation.new()
	out.length = src.length
	out.loop_mode = src.loop_mode
	var out_tracks: Dictionary = {}
	for i: int in ours.size():
		var t: int = out.add_track(Animation.TYPE_ROTATION_3D)
		out.track_set_path(t, NodePath(TRACK_PREFIX + String(ours[i][0])))
		out_tracks[ours[i][0]] = t
	var pos_track: int = out.add_track(Animation.TYPE_POSITION_3D)
	out.track_set_path(pos_track, NodePath(TRACK_PREFIX + "Hips"))
	var frames: int = maxi(1, ceili(src.length * fps))
	for f: int in frames + 1:
		var time: float = minf(f / fps, src.length)
		# Source global rotations at this time (parents come first in a Skeleton3D).
		var src_global: Array[Basis] = []
		src_global.resize(src_skel.get_bone_count())
		for b: int in src_skel.get_bone_count():
			var short: String = src_skel.get_bone_name(b).trim_prefix("mixamorig_").trim_prefix("mixamorig:")
			var local: Basis = src_skel.get_bone_rest(b).basis.orthonormalized()
			if rot_tracks.has(short):
				local = Basis(src.rotation_track_interpolate(rot_tracks[short], time))
			var p: int = src_skel.get_bone_parent(b)
			src_global[b] = (src_global[p] * local) if p >= 0 else local
		var our_global: Array[Basis] = []
		our_global.resize(ours.size())
		for i: int in ours.size():
			var nm: String = ours[i][0]
			var parent: int = ours[i][1]
			var g: Basis = our_global[parent] if parent >= 0 else Basis()
			if src_index.has(nm):
				var sb: int = src_index[nm]
				var delta: Basis = src_global[sb] * src_skel.get_bone_global_rest(sb).basis.orthonormalized().inverse()
				g = delta * (align[nm] as Basis)
			our_global[i] = g.orthonormalized()
			var local_out: Basis = (our_global[parent].inverse() * our_global[i]) if parent >= 0 else our_global[i]
			out.rotation_track_insert_key(out_tracks[nm], time, local_out.get_rotation_quaternion())
		var hp: Vector3 = HIPS
		if hips_pos_track >= 0:
			hp += (src.position_track_interpolate(hips_pos_track, time) - src_hips_rest) * hips_scale
		out.position_track_insert_key(pos_track, time, hp)
	return out


## Shortest rotation taking unit vector [param a] onto [param b].
static func _arc(a: Vector3, b: Vector3) -> Basis:
	var axis: Vector3 = a.cross(b)
	var d: float = clampf(a.dot(b), -1.0, 1.0)
	if axis.length() < 1e-6:
		if d > 0.0:
			return Basis()
		var ortho: Vector3 = a.cross(Vector3.RIGHT if absf(a.x) < 0.9 else Vector3.UP).normalized()
		return Basis(ortho, PI)
	return Basis(axis.normalized(), acos(d))
