class_name CrowdClips
extends RefCounted
## Extra clips for crowds (spec 22), authored like RigClips (planted-feet legs IK, arm
## IK for the hands) and added to the shared RigClips library on first use:
## dance_a (knee bounce, fists pumping), dance_b (arms up, swaying), dance_c (side
## step with a torso twist).
## The dances are 4 beats at 124 BPM (the prism_club track), so dancers started
## together stay on the beat.

const BPM: float = 124.0
const NAMES: Array[String] = ["dance_a", "dance_b", "dance_c"]


static func ensure() -> void:
	var lib: AnimationLibrary = RigClips.library()
	if lib.has_animation(&"dance_a"):
		return
	var length: float = 4.0 * 60.0 / BPM
	_dance("dance_a", length, func(b: float) -> Dictionary:
		var down: float = 0.5 + 0.5 * cos(TAU * b)  # down on every beat
		var pump_r: float = maxf(cos(TAU * b * 0.5), 0.0)
		var pump_l: float = maxf(-cos(TAU * b * 0.5), 0.0)
		return {
			"pos": Vector3(0.035 * sin(PI * b * 0.5), -0.015 - 0.055 * down, 0.0),
			"hips": Vector3(4.0 * down, 6.0 * sin(PI * b * 0.5), -3.0 * sin(PI * b * 0.5)),
			"pose": {"Head": Vector3(-10.0 * down, 0, 0), "Spine2": Vector3(-5.0 * down, 0, 0), "Neck": Vector3(-4.0 * down, 0, 0)},
			"reachR": [Vector3(0.24, 1.2 + 0.42 * pump_r, -0.22 - 0.08 * pump_r), Vector3(1, -1, 0.2), Vector3(-30, 0, 0)],
			"reachL": [Vector3(-0.24, 1.2 + 0.42 * pump_l, -0.22 - 0.08 * pump_l), Vector3(-1, -1, 0.2), Vector3(-30, 0, 0)],
		})
	_dance("dance_b", length, func(b: float) -> Dictionary:
		var sway: float = sin(PI * b * 0.5)
		var down: float = 0.5 + 0.5 * cos(TAU * b)
		return {
			"pos": Vector3(0.06 * sway, -0.02 - 0.03 * down, 0.0),
			"hips": Vector3(0, 0, -6.0 * sway),
			"pose": {"Spine": Vector3(0, 0, 5.0 * sway), "Spine2": Vector3(-6, 0, 4.0 * sway), "Head": Vector3(-14, 0, 6.0 * sway)},
			"reachL": [Vector3(-0.22 + 0.12 * sway, 1.86, -0.08), Vector3(-1, 0, 0.3), Vector3(0, 0, 20.0 * sway)],
			"reachR": [Vector3(0.22 + 0.12 * sway, 1.86, -0.08), Vector3(1, 0, 0.3), Vector3(0, 0, 20.0 * sway)],
		})
	_dance("dance_c", length, func(b: float) -> Dictionary:
		var s: float = sin(PI * b * 0.5)  # one side per two beats
		var down: float = 0.5 + 0.5 * cos(TAU * b)
		var swing: float = sin(TAU * b * 0.5)
		return {
			"pos": Vector3(0.09 * s, -0.03 - 0.04 * down, 0.0),
			"hips": Vector3(0, 10.0 * s, -4.0 * s),
			"feet": [Vector3(-0.08, 0, 0.02), Vector3(0.08, 0, -0.02), 8.0, -8.0],
			"pose": {"Spine2": Vector3(0, -14.0 * s, 0), "Head": Vector3(-6.0 * down, 10.0 * s, 0)},
			"reachR": [Vector3(0.2 + 0.08 * swing, 1.12 + 0.08 * down, -0.28), Vector3(1, -1, 0), Vector3(-20, 0, 0)],
			"reachL": [Vector3(-0.2 + 0.08 * swing, 1.12 + 0.08 * down, -0.28), Vector3(-1, -1, 0), Vector3(-20, 0, 0)],
		})


## Samples [param fn] (beat 0..4 -> {pos, hips, pose, feet, reachL, reachR}) into a loop.
static func _dance(clip: String, length: float, fn: Callable, n: int = 16) -> void:
	var keys: Array = []
	for i: int in n:
		var ph: float = float(i) / n
		var d: Dictionary = fn.call(ph * 4.0)
		var pose: Dictionary = RigClips._stand(d.get("pose", {}), d.get("pos", Vector3.ZERO), d.get("hips", Vector3.ZERO),
			d.get("feet", []))
		for k: String in ["reachL", "reachR"]:
			if d.has(k):
				var r: Array = d[k]
				RigClips._reach(pose, "Left" if k == "reachL" else "Right", r[0], r[1], r[2])
		keys.append([ph * length, pose])
	RigClips._add(clip, length, true, keys)
