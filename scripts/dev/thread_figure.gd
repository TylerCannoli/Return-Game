class_name ThreadFigure
extends Node3D
## Style test B (dev only, not used in the game): a body made of hundreds of tangled
## glowing threads, like a scribbled ball of light wire shaped as a person.
##
## Builds our rigged NeonMannequin, poses it (T-pose or a relaxed idle), reads the posed
## body's faces (as the shatter does), samples the surface, then grows strands as curvy
## random walks over it: each step turns by a wandering curvature (with short loop bursts),
## steers along or around the limb, and is projected back onto the surface plus a small
## lift. Some strands at the hands, feet, head and shoulders tear loose as free wisps.
## The strands become camera-facing ribbons in ONE mesh and one draw call
## (shaders/thread_figure.gdshader: additive, min pixel width, light crawling along the
## strands in world_time). The mannequin is freed afterwards; the result is static.

enum Pose { T_POSE, IDLE }

const SHADER: Shader = preload("res://shaders/thread_figure.gdshader")
const PALETTES: Dictionary = {
	# [colour (sRGB), weight]
	"cool": [
		[Color(0.65, 0.93, 1.0), 0.3], [Color(0.88, 1.0, 1.0), 0.12], [Color(0.25, 0.8, 1.0), 0.18],
		[Color(0.25, 1.0, 0.7), 0.12], [Color(0.6, 0.4, 1.0), 0.16], [Color(1.0, 0.4, 0.9), 0.12],
	],
	"hot": [
		[Color(1.0, 0.2, 0.7), 0.26], [Color(1.0, 0.45, 0.1), 0.3], [Color(1.0, 0.82, 0.6), 0.1],
		[Color(1.0, 0.3, 0.35), 0.12], [Color(1.0, 0.72, 0.2), 0.12], [Color(0.7, 0.3, 1.0), 0.1],
	],
}
## Bones whose strands may tear off into wisps (and how likely).
const WISP_BONES: Dictionary = {
	"LeftHand": 0.5, "RightHand": 0.5, "LeftForeArm": 0.08, "RightForeArm": 0.08,
	"LeftArm": 0.1, "RightArm": 0.1, "LeftShoulder": 0.1, "RightShoulder": 0.1,
	"Head": 0.08, "LeftFoot": 0.25, "RightFoot": 0.25, "LeftToeBase": 0.25, "RightToeBase": 0.25,
}

@export var pose: Pose = Pose.T_POSE
@export var palette: String = "cool"
@export var strand_count: int = 650
@export var random_seed: int = 7
## Step between control points (m); the ribbon is subdivided 3x between them.
@export var step: float = 0.025
@export var energy: float = 2.0

## Stats of the last build: strands, points, vertices, triangles, build ms.
var stats: Dictionary = {}

var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
# Surface samples: position, face normal, limb axis, bone index.
var _sp: PackedVector3Array = PackedVector3Array()
var _sn: PackedVector3Array = PackedVector3Array()
var _sa: PackedVector3Array = PackedVector3Array()
var _sb: PackedInt32Array = PackedInt32Array()
var _grid: Dictionary = {}  # Vector3i -> PackedInt32Array of sample indices
var _fill: Dictionary = {}  # Vector3i -> strand points already laid in that cell
var _bone_names: PackedStringArray = PackedStringArray()
const CELL: float = 0.035
## Strand points a cell takes before strands stop there (keeps small parts such as the
## hands and head from filling up into solid blobs of light).
@export var cell_cap: int = 20


func _ready() -> void:
	var t0: int = Time.get_ticks_msec()
	_rng.seed = random_seed
	_sample_body()
	var strands: Array = []
	for i: int in strand_count:
		var s: Array = _grow_strand()
		if (s[0] as PackedVector3Array).size() >= 4:
			strands.append(s)
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = "Threads"
	mi.mesh = _build_mesh(strands)
	var mat: ShaderMaterial = ShaderMaterial.new()
	mat.shader = SHADER
	mat.set_shader_parameter("energy", energy)
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 0.3
	add_child(mi)
	stats["build_ms"] = Time.get_ticks_msec() - t0
	print("ThreadFigure %s: %s" % [name, stats])


# --- Body surface ---------------------------------------------------------------------

func _sample_body() -> void:
	var holder: Node3D = Node3D.new()
	add_child(holder)
	var piv: Dictionary = NeonMannequin.build(holder, Color.WHITE)
	var rig: NeonRig = NeonMannequin.rig_of(piv)
	var sk: Skeleton3D = piv["Skeleton"]
	if pose == Pose.T_POSE:
		# Rest has the arms hanging; swing them out level, palms down.
		(piv["ShoulderL"] as Node3D).rotation = Vector3(0, 0, deg_to_rad(-88.0))
		(piv["ShoulderR"] as Node3D).rotation = Vector3(0, 0, deg_to_rad(88.0))
		(piv["ClavicleL"] as Node3D).rotation = Vector3(0, 0, deg_to_rad(-4.0))
		(piv["ClavicleR"] as Node3D).rotation = Vector3(0, 0, deg_to_rad(4.0))
		(piv["HipL"] as Node3D).rotation = Vector3(0, 0, deg_to_rad(-3.0))
		(piv["HipR"] as Node3D).rotation = Vector3(0, 0, deg_to_rad(3.0))
		rig._process(0.0)  # manual mode: copies the pivots onto the bones
	else:
		rig.set_base(&"idle", 0.0)
		rig.step(1.1)
	var to_local: Transform3D = global_transform.affine_inverse() * sk.global_transform
	# Limb axis per bone (posed, in this node's space).
	var axes: PackedVector3Array = PackedVector3Array()
	for b: int in sk.get_bone_count():
		_bone_names.append(sk.get_bone_name(b).trim_prefix("mixamorig_"))
		var child: int = -1
		var best: float = INF
		for c: int in sk.get_bone_children(b):
			var off: float = absf(sk.get_bone_rest(c).origin.x)
			if off < best:
				best = off
				child = c
		var local_dir: Vector3 = sk.get_bone_rest(child).origin if child >= 0 else sk.get_bone_rest(b).origin
		var d: Vector3 = to_local.basis * (sk.get_bone_global_pose(b).basis * local_dir)
		axes.append(d.normalized() if d.length() > 1e-4 else Vector3.UP)
	# Triangles per bone, like NeonRig.append_shatter_triangles.
	var tris: PackedVector3Array = PackedVector3Array()
	var tri_bone: PackedInt32Array = PackedInt32Array()
	var areas: PackedFloat32Array = PackedFloat32Array()
	var total: float = 0.0
	for e: Array in rig._shatter:
		var b: int = e[0]
		var xf: Transform3D = to_local * sk.get_bone_global_pose(b) * Transform3D(Basis(), -(e[2] as Vector3))
		var faces: PackedVector3Array = e[1]
		for i: int in range(0, faces.size(), 3):
			var a: Vector3 = xf * faces[i]
			var bb: Vector3 = xf * faces[i + 1]
			var c: Vector3 = xf * faces[i + 2]
			var area: float = (bb - a).cross(c - a).length() * 0.5
			if area < 1e-7:
				continue
			# Drop end caps at the joints (hidden inside the next part; strands pile up
			# there and glow as blobs), except at the extremities.
			var leaf: bool = sk.get_bone_children(b).is_empty()
			if not leaf and absf((bb - a).cross(c - a).normalized().dot(axes[b])) > 0.7:
				continue
			tris.append_array([a, bb, c])
			tri_bone.append(b)
			total += area
			areas.append(total)
	holder.free()
	stats["body_triangles"] = tri_bone.size()
	# Area-weighted samples (~1 cm apart).
	var n: int = int(total / 0.00009)
	for k: int in n:
		var t: int = areas.bsearch(_rng.randf() * total)
		t = mini(t, tri_bone.size() - 1)
		var a: Vector3 = tris[t * 3]
		var bb: Vector3 = tris[t * 3 + 1]
		var c: Vector3 = tris[t * 3 + 2]
		var r1: float = sqrt(_rng.randf())
		var r2: float = _rng.randf()
		var p: Vector3 = a * (1.0 - r1) + bb * (r1 * (1.0 - r2)) + c * (r1 * r2)
		_sp.append(p)
		_sn.append((bb - a).cross(c - a).normalized())
		_sa.append(axes[tri_bone[t]])
		_sb.append(tri_bone[t])
		var key: Vector3i = Vector3i((p / CELL).floor())
		var list: PackedInt32Array = _grid.get(key, PackedInt32Array())
		list.append(k)
		_grid[key] = list
	stats["surface_samples"] = n


func _nearest(p: Vector3) -> int:
	var key: Vector3i = Vector3i((p / CELL).floor())
	var best: int = -1
	var best_d: float = INF
	for x: int in range(-1, 2):
		for y: int in range(-1, 2):
			for z: int in range(-1, 2):
				var list: PackedInt32Array = _grid.get(key + Vector3i(x, y, z), PackedInt32Array())
				for i: int in list:
					var d: float = p.distance_squared_to(_sp[i])
					if d < best_d:
						best_d = d
						best = i
	return best


# --- Strands --------------------------------------------------------------------------

## Returns [points, surface normals (zero where the strand flies loose)].
func _grow_strand() -> Array:
	var start: int = _rng.randi() % _sp.size()
	var n: Vector3 = _sn[start]
	var lift: float = _rng.randf_range(0.002, 0.016) + (0.02 if _rng.randf() < 0.12 else 0.0)
	var pos: Vector3 = _sp[start] + n * lift
	var axis: Vector3 = _sa[start]
	# Most strands run along the limb, some wrap around it, some wander.
	var mode: float = _rng.randf()
	var along: bool = mode < 0.55
	var steer: float = 0.0 if mode > 0.85 else _rng.randf_range(0.08, 0.22)
	var dir: Vector3 = (axis if along else n.cross(axis))
	dir = dir.rotated(n, _rng.randfn(0.0, 0.5)) if dir.length() > 0.01 else n.cross(Vector3.UP)
	if _rng.randf() < 0.5:
		dir = -dir
	dir = (dir - n * dir.dot(n)).normalized()
	var steps: int = _rng.randi_range(30, 110)
	var bone_name: String = _bone_names[_sb[start]]
	var wisp_at: int = -1
	if _rng.randf() < float(WISP_BONES.get(bone_name, 0.015)):
		wisp_at = _rng.randi_range(4, maxi(5, steps / 2))
	var k: float = _rng.randfn(0.0, 0.15)
	var loop_left: int = 0
	var loose: bool = false
	var free_axis: Vector3 = Vector3.ZERO
	var wild: float = _rng.randf_range(0.6, 1.4)  # how chaotic this strand is
	var pts: PackedVector3Array = PackedVector3Array([pos])
	var nrm: PackedVector3Array = PackedVector3Array([n])
	var free_steps: int = 0
	for i: int in steps + 40:
		if not loose and i >= steps:
			break
		if loose:
			free_steps += 1
			if free_steps > 34 or (i >= steps and free_steps > 14):
				break
			# Loose wisp: drift outward, curling around a slowly turning axis.
			free_axis = free_axis.rotated(dir, _rng.randfn(0.0, 0.25)).normalized()
			dir = dir.rotated(free_axis, k * 1.3).normalized()
			k = clampf(k + _rng.randfn(0.0, 0.08), -0.45, 0.45)
			pos += dir * step * 1.1
			pts.append(pos)
			nrm.append(Vector3.ZERO)
			continue
		# Wandering curvature with occasional tight loops.
		if loop_left > 0:
			loop_left -= 1
		elif _rng.randf() < 0.03 * wild:
			# A loop: radius ~ step / k, 4-9 cm.
			loop_left = _rng.randi_range(10, 20)
			k = (0.42 if _rng.randf() < 0.5 else -0.42) * _rng.randf_range(0.65, 1.3)
		else:
			k = clampf(k * 0.93 + _rng.randfn(0.0, 0.06 * wild), -0.3, 0.3)
		dir = dir.rotated(n, k)
		if steer > 0.0 and loop_left == 0:
			var target: Vector3 = axis if along else n.cross(axis).normalized()
			if target.dot(dir) < 0.0:
				target = -target
			dir = dir.lerp(target, steer).normalized()
		pos += dir * step
		var s: int = _nearest(pos)
		if s < 0 or pos.distance_to(_sp[s]) > 0.08:
			break  # walked off the body
		var cell: Vector3i = Vector3i((pos / CELL).floor())
		var filled: int = _fill.get(cell, 0)
		if filled >= cell_cap and i > 6:
			break
		_fill[cell] = filled + 1
		n = _sn[s]
		axis = _sa[s]
		var l: float = lift + 0.004 * sin(i * 0.7 + float(start))
		pos -= n * (n.dot(pos - _sp[s]) - l)
		dir = (dir - n * dir.dot(n)).normalized()
		pts.append(pos)
		nrm.append(n)
		if i == wisp_at:
			loose = true
			dir = (dir + n * _rng.randf_range(0.6, 1.4)).normalized()
			dir.y = maxf(dir.y, -0.15)  # don't dive into the floor
			dir = dir.normalized()
			free_axis = dir.cross(n).normalized()
			if free_axis.length() < 0.5:
				free_axis = Vector3.UP
			k = _rng.randfn(0.0, 0.2)
	return [pts, nrm]


## Catmull-Rom through the control points, 3 sub-steps each.
static func _smooth(c: PackedVector3Array, cn: PackedVector3Array, out_n: PackedVector3Array) -> PackedVector3Array:
	var out: PackedVector3Array = PackedVector3Array()
	var m: int = c.size()
	for i: int in m - 1:
		var p0: Vector3 = c[maxi(i - 1, 0)]
		var p1: Vector3 = c[i]
		var p2: Vector3 = c[i + 1]
		var p3: Vector3 = c[mini(i + 2, m - 1)]
		for j: int in 3:
			var t: float = j / 3.0
			out_n.append(cn[i].lerp(cn[i + 1], t))
			out.append(0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t * t
				+ (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t * t * t))
	out.append(c[m - 1])
	out_n.append(cn[m - 1])
	return out


func _pick_colour() -> Color:
	var pal: Array = PALETTES.get(palette, PALETTES["cool"])
	var r: float = _rng.randf()
	for e: Array in pal:
		r -= float(e[1])
		if r <= 0.0:
			return e[0]
	return (pal[0] as Array)[0]


# --- Mesh -----------------------------------------------------------------------------

func _build_mesh(strands: Array) -> ArrayMesh:
	var verts: PackedVector3Array = PackedVector3Array()
	var cols: PackedColorArray = PackedColorArray()
	var c0: PackedFloat32Array = PackedFloat32Array()
	var c1: PackedFloat32Array = PackedFloat32Array()
	var idx: PackedInt32Array = PackedInt32Array()
	var points: int = 0
	var c2: PackedFloat32Array = PackedFloat32Array()
	for raw: Array in strands:
		var nrm: PackedVector3Array = PackedVector3Array()
		var pts: PackedVector3Array = _smooth(raw[0], raw[1], nrm)
		var col: Color = _pick_colour()
		col = Color.from_hsv(col.h + _rng.randfn(0.0, 0.015), col.s * _rng.randf_range(0.8, 1.1),
			col.v).srgb_to_linear()
		var bright: float = _rng.randf_range(0.35, 1.0) ** 1.6 * 1.5 + 0.15
		var sd: float = _rng.randf()
		var m: int = pts.size()
		var arc: float = 0.0
		var length: float = 0.0
		for i: int in m - 1:
			length += pts[i].distance_to(pts[i + 1])
		for i: int in m:
			if i > 0:
				arc += pts[i].distance_to(pts[i - 1])
			var tg: Vector3 = (pts[mini(i + 1, m - 1)] - pts[maxi(i - 1, 0)]).normalized()
			var base: int = verts.size()
			for side: float in [-1.0, 1.0]:
				verts.append(pts[i])
				cols.append(col)
				c0.append_array([tg.x, tg.y, tg.z, side])
				c1.append_array([arc, sd, arc / maxf(length, 0.001), bright])
				c2.append_array([nrm[i].x, nrm[i].y, nrm[i].z, 0.0])
			if i < m - 1:
				idx.append_array([base, base + 1, base + 2, base + 1, base + 3, base + 2])
		points += m
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_CUSTOM0] = c0
	arrays[Mesh.ARRAY_CUSTOM1] = c1
	arrays[Mesh.ARRAY_CUSTOM2] = c2
	arrays[Mesh.ARRAY_INDEX] = idx
	var flags: int = (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) \
		| (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT) \
		| (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM2_SHIFT)
	var mesh: ArrayMesh = ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, flags)
	stats["strands"] = strands.size()
	stats["points"] = points
	stats["vertices"] = verts.size()
	stats["triangles"] = idx.size() / 3
	stats["vram_kb"] = (verts.size() * (12 + 4 + 16 + 16 + 16) + idx.size() * 4) / 1024
	return mesh
