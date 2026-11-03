class_name Arsenal
extends Node3D
## Rhett's loadout under the player Camera3D: holds the guns (child Weapon nodes,
## filtered by Player.loadout), switches between them (1/2/3, mouse wheel) with a
## quick lower/raise, and runs the forearm-blade melee (V), grenade throws (G) and
## the camera shake. Timing in player time; the shake decays in real time.
## In group "arsenal" (the HUD and explosions find it there). See docs/specs/19-arsenal.md.

const BLADE_MODEL: String = "res://assets/models/weapons/blade.glb"
const VM_LINE: Material = preload("res://assets/materials/viewmodel_line.tres")
const VM_FACE: Material = preload("res://assets/materials/viewmodel_face.tres")
const HITBOX_MASK: int = 1 << 3
const WORLD_MASK: int = 1
const TRAIL_SEGMENTS: int = 22
const TRAIL_RADII: Array[float] = [0.62, 0.74, 0.86]

## Weapons to keep when there is no Player owner (tests); the Player's `loadout` wins.
@export var loadout: Array[String] = ["pistol", "rifle", "shotgun"]
## Grenades when there is no Player owner (tests); otherwise Player.grenades is used.
@export var grenades: int = 3

@export_group("Switch")
@export var switch_lower_time: float = 0.12
@export var switch_raise_time: float = 0.28

@export_group("Melee")
@export var melee_damage: float = 110.0
@export var melee_reach: float = 2.8
@export var melee_body_allowance: float = 0.35
@export var melee_arc_deg: float = 115.0
@export var melee_vertical_deg: float = 60.0
@export var melee_cooldown: float = 0.75
@export var melee_knockback: float = 5.0
@export var melee_windup: float = 0.07
@export var melee_strike_at: float = 0.09
@export var melee_sweep_end: float = 0.22
@export var melee_time: float = 0.42
@export var lunge_range: float = 6.0
@export var lunge_cone_deg: float = 25.0
@export var lunge_min: float = 1.6
@export var lunge_stop: float = 1.3
@export var lunge_max: float = 4.5
@export var lunge_time: float = 0.12
@export var hand_color: Color = Color(0.45, 0.85, 1.0)
@export var sleeve_color: Color = Color(0.55, 0.48, 0.78)
@export var blade_color: Color = Color(0.75, 1.0, 1.0)
## Shoulder pivot of the blade arm (camera space).
@export var blade_pivot: Vector3 = Vector3(-0.15, -0.34, 0.08)

@export_group("Grenade")
@export var throw_speed: float = 15.0
@export var throw_up: float = 3.5
@export var throw_cooldown: float = 0.6
@export var throw_time: float = 0.35

var weapons: Array[Weapon] = []
var _current: int = 0
var _pending: int = -1
var _switch_t: float = 0.0
var _raising: bool = false
var _melee_t: float = -1.0
var _melee_cd: float = 0.0
var _melee_struck: bool = false
var _lunge_left: float = 0.0
var _lunge_vel: Vector3 = Vector3.ZERO
var _throw_t: float = -1.0
var _throw_cd: float = 0.0
var _shake: float = 0.0
var _last_usec: int = 0
var _blade_root: Node3D
var _blade_holder: Node3D
var _blade_rest: Transform3D
var _trail: Array[MeshInstance3D] = []
var _trail_lit: PackedFloat32Array = PackedFloat32Array()

@onready var _camera: Camera3D = _find_camera()


func _ready() -> void:
	add_to_group("arsenal")
	var body: Node = _owner_body()
	if body != null and body.get("loadout") != null:
		loadout.assign(body.get("loadout"))
	var by_name: Dictionary = {}
	for c: Node in get_children():
		if c is Weapon:
			by_name[String(c.name).to_lower()] = c
	for n: String in loadout:
		if by_name.has(n):
			weapons.append(by_name[n])
			by_name.erase(n)
	for w: Variant in by_name.values():
		(w as Node).queue_free()
	for i: int in weapons.size():
		_set_active(weapons[i], i == 0)
	_build_blade()
	_last_usec = Time.get_ticks_usec()
	if current_weapon() != null:
		current_weapon().announce.call_deferred()  # after the children's own announcements


func _process(delta: float) -> void:
	tick(delta * Surge.player_time_scale())
	var now: int = Time.get_ticks_usec()
	var real_dt: float = minf((now - _last_usec) / 1_000_000.0, 0.1)
	_last_usec = now
	_update_shake(real_dt)


func _physics_process(delta: float) -> void:
	if _lunge_left <= 0.0:
		return
	var pdt: float = minf(delta * Surge.player_time_scale(), _lunge_left)
	_lunge_left -= pdt
	var body: CharacterBody3D = _owner_body() as CharacterBody3D
	if body != null and body.move_and_collide(_lunge_vel * pdt) != null:
		_lunge_left = 0.0


func _unhandled_input(event: InputEvent) -> void:
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED or _owner_dead():
		return
	for i: int in 3:
		if event.is_action_pressed("weapon_%d" % (i + 1)):
			select(i)
	if event.is_action_pressed("weapon_next"):
		cycle(1)
	elif event.is_action_pressed("weapon_prev"):
		cycle(-1)
	elif event.is_action_pressed("melee"):
		start_melee()
	elif event.is_action_pressed("grenade"):
		throw_grenade()


# ------------------------------------------------------------------ public

func current_weapon() -> Weapon:
	return weapons[_current] if _current < weapons.size() else null


func current_index() -> int:
	return _current


func is_switching() -> bool:
	return _pending >= 0 or _raising


func grenade_count() -> int:
	var body: Node = _owner_body()
	if body != null and body.get("grenades") != null:
		return int(body.get("grenades"))
	return grenades


## 1 when the melee is ready, rising from 0 over the cooldown.
func melee_ready_fraction() -> float:
	return 1.0 - clampf(_melee_cd / melee_cooldown, 0.0, 1.0)


func is_meleeing() -> bool:
	return _melee_t >= 0.0


## Switches to loadout slot [param index] (lower, then a quick draw).
func select(index: int) -> void:
	if index < 0 or index >= weapons.size():
		return
	if index == _current and _pending < 0:
		return
	if _pending >= 0:
		_pending = index  # retarget while lowering
		return
	_pending = index
	_switch_t = 0.0
	_raising = false
	Sfx.play("weapon_switch", -8.0, 0.05)


func cycle(step: int) -> void:
	if weapons.size() < 2:
		return
	var base: int = _pending if _pending >= 0 else _current
	select(posmod(base + step, weapons.size()))


## Starts a blade strike (returns false while on cooldown).
func start_melee() -> bool:
	if _melee_cd > 0.0 or _melee_t >= 0.0:
		return false
	_melee_t = 0.0
	_melee_cd = melee_cooldown
	_melee_struck = false
	_trail_lit.fill(-1.0)
	Sfx.play("melee_swing", -3.0, 0.06)
	_try_lunge()
	return true


## Throws a grenade if any are left. Returns the grenade (or null).
func throw_grenade() -> Grenade:
	if _throw_cd > 0.0 or _throw_t >= 0.0 or grenade_count() <= 0 or _camera == null:
		return null
	_set_grenades(grenade_count() - 1)
	_throw_t = 0.0
	_throw_cd = throw_cooldown
	Sfx.play("grenade_throw", -5.0, 0.06)
	return _release_grenade()


## Shake the camera from a blast at [param pos] (strength falls off with distance).
func add_shake_at(pos: Vector3, strength: float = 1.0) -> void:
	var cam: Vector3 = _camera.global_position if _camera != null else global_position
	var s: float = strength * clampf(1.0 - cam.distance_to(pos) / 20.0, 0.0, 1.0)
	_shake = maxf(_shake, s)


func shake_amount() -> float:
	return _shake


# ------------------------------------------------------------------ ticking

## Advances switching, melee and throw by [param pdt] seconds of player time.
func tick(pdt: float) -> void:
	_melee_cd = maxf(_melee_cd - pdt, 0.0)
	_throw_cd = maxf(_throw_cd - pdt, 0.0)
	var w: Weapon = current_weapon()
	var lower: float = 0.0
	var blocked: bool = false
	# Switching.
	if _pending >= 0:
		_switch_t += pdt
		lower = clampf(_switch_t / switch_lower_time, 0.0, 1.0)
		blocked = true
		if _switch_t >= switch_lower_time:
			if w != null:
				w.lower = 0.0
				_set_active(w, false)
			_current = _pending
			_pending = -1
			_switch_t = 0.0
			_raising = true
			w = current_weapon()
			if w != null:
				_set_active(w, true)
				w.play_draw(switch_raise_time)
				w.announce()
			lower = 0.0
	elif _raising:
		_switch_t += pdt
		blocked = _switch_t < switch_raise_time * 0.7
		if _switch_t >= switch_raise_time:
			_raising = false
	# Melee.
	var left_hidden: bool = false
	if _melee_t >= 0.0:
		_melee_t += pdt
		blocked = true
		left_hidden = true
		lower = maxf(lower, 0.55 * _bump01(_melee_t / melee_time))
		if not _melee_struck and _melee_t >= melee_strike_at:
			_melee_struck = true
			melee_strike()
		if _melee_t >= melee_time:
			_melee_t = -1.0
	_pose_blade()
	# Grenade throw.
	if _throw_t >= 0.0:
		_throw_t += pdt
		blocked = true
		left_hidden = left_hidden or _throw_t < throw_time * 0.8
		lower = maxf(lower, 0.45 * _bump01(_throw_t / throw_time))
		if _throw_t >= throw_time:
			_throw_t = -1.0
	if w != null:
		w.lower = lower
		w.blocked = blocked
		w.left_hand_hidden = left_hidden


# ------------------------------------------------------------------ melee

## Resolves the blade hit now: every Hitbox receiver whose nearest hitbox is within
## reach and inside the arc (and visible) gets its armour in the arc broken and
## take_hit(melee_damage, ...). Returns the number of receivers struck.
func melee_strike() -> int:
	if _camera == null:
		return 0
	var origin: Vector3 = _camera.global_position
	var basis: Basis = _camera.global_basis
	var fwd: Vector3 = -basis.z
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	var shape: SphereShape3D = SphereShape3D.new()
	shape.radius = melee_reach + melee_body_allowance + 0.3
	var q: PhysicsShapeQueryParameters3D = PhysicsShapeQueryParameters3D.new()
	q.shape = shape
	q.transform = Transform3D(Basis.IDENTITY, origin)
	q.collide_with_areas = true
	q.collide_with_bodies = false
	q.collision_mask = HITBOX_MASK
	var groups: Dictionary = {}
	for res: Dictionary in space.intersect_shape(q, 128):
		var hb: Hitbox = res.collider as Hitbox
		if hb == null or hb._receiver == null or hb._receiver == _owner_body():
			continue
		if not _in_arc(hb, origin, basis):
			continue
		if not space.intersect_ray(PhysicsRayQueryParameters3D.create(origin, Explosion.hitbox_center(hb), WORLD_MASK)).is_empty():
			continue
		if not groups.has(hb._receiver):
			groups[hb._receiver] = []
		(groups[hb._receiver] as Array).append(hb)
	var struck: int = 0
	var any_kill: bool = false
	for receiver: Variant in groups:
		if not is_instance_valid(receiver):
			continue
		var r: Node = receiver
		if r.has_method("is_dead") and r.call("is_dead"):
			continue
		var point: Vector3 = Explosion.hitbox_center(groups[receiver][0])
		for hb: Hitbox in groups[receiver]:
			if hb is ArmorPiece and not (hb as ArmorPiece).is_broken():
				hb.hit(9999.0, Explosion.hitbox_center(hb), fwd)
			elif not (hb is ArmorPiece) and not hb.is_head:
				point = Explosion.hitbox_center(hb)
		if not is_instance_valid(receiver) or not r.has_method("take_hit"):
			continue
		var killed: bool = bool(r.call("take_hit", melee_damage, point, fwd, false))
		struck += 1
		any_kill = any_kill or killed
		if not killed and r is CharacterBody3D:
			var flat: Vector3 = Vector3(fwd.x, 0.0, fwd.z).normalized()
			(r as CharacterBody3D).velocity += flat * melee_knockback
	if struck > 0:
		GameEvents.hit_confirmed.emit(any_kill, false)
		Sfx.play("melee_hit", -1.0, 0.05)
		add_shake_at(origin, 0.25)
	return struck


func _in_arc(hb: Hitbox, origin: Vector3, basis: Basis) -> bool:
	var v: Vector3 = Explosion.hitbox_center(hb) - origin
	if v.length() > melee_reach + melee_body_allowance:
		return false
	var lv: Vector3 = basis.inverse() * v
	if -lv.z < -0.1:
		return false  # behind
	var yaw: float = rad_to_deg(atan2(lv.x, -lv.z))
	var pitch: float = rad_to_deg(atan2(lv.y, Vector2(lv.x, lv.z).length()))
	return absf(yaw) <= melee_arc_deg * 0.5 and absf(pitch) <= melee_vertical_deg


## Lunge toward the nearest receiver inside the lunge cone, if it is out of reach.
func _try_lunge() -> void:
	var body: CharacterBody3D = _owner_body() as CharacterBody3D
	if body == null or _camera == null:
		return
	var origin: Vector3 = _camera.global_position
	var fwd: Vector3 = -_camera.global_basis.z
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	var shape: SphereShape3D = SphereShape3D.new()
	shape.radius = lunge_range
	var q: PhysicsShapeQueryParameters3D = PhysicsShapeQueryParameters3D.new()
	q.shape = shape
	q.transform = Transform3D(Basis.IDENTITY, origin)
	q.collide_with_areas = true
	q.collide_with_bodies = false
	q.collision_mask = HITBOX_MASK
	var best: float = INF
	var best_point: Vector3 = Vector3.ZERO
	for res: Dictionary in space.intersect_shape(q, 64):
		var hb: Hitbox = res.collider as Hitbox
		if hb == null or hb._receiver == null:
			continue
		var r: Node = hb._receiver
		if r.has_method("is_dead") and r.call("is_dead"):
			continue
		var c: Vector3 = Explosion.hitbox_center(hb)
		var v: Vector3 = c - origin
		var d: float = v.length()
		if d < best and rad_to_deg(fwd.angle_to(v)) <= lunge_cone_deg \
				and space.intersect_ray(PhysicsRayQueryParameters3D.create(origin, c, WORLD_MASK)).is_empty():
			best = d
			best_point = c
	if best == INF or best < lunge_min:
		return
	var flat: Vector3 = best_point - body.global_position
	flat.y = 0.0
	var dist: float = minf(flat.length() - lunge_stop, lunge_max)
	if dist <= 0.1:
		return
	_lunge_vel = flat.normalized() * dist / lunge_time
	_lunge_left = lunge_time


# ------------------------------------------------------------------ grenades

func _release_grenade() -> Grenade:
	var basis: Basis = _camera.global_basis
	var fwd: Vector3 = -basis.z
	var origin: Vector3 = _camera.global_position
	var pos: Vector3 = origin + fwd * 0.45 + basis.x * 0.12 - basis.y * 0.08
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	if not space.intersect_ray(PhysicsRayQueryParameters3D.create(origin, pos + fwd * 0.1, WORLD_MASK)).is_empty():
		pos = origin
	var vel: Vector3 = fwd * throw_speed + Vector3.UP * throw_up
	var body: CharacterBody3D = _owner_body() as CharacterBody3D
	if body != null:
		vel += body.velocity
	var scene: Node = get_tree().current_scene
	return Grenade.throw(scene if scene != null else get_tree().root, pos, vel)


func _set_grenades(n: int) -> void:
	var body: Node = _owner_body()
	if body != null and body.get("grenades") != null:
		body.set("grenades", n)
	else:
		grenades = n


# ------------------------------------------------------------------ shake

func _update_shake(real_dt: float) -> void:
	_shake = maxf(_shake * exp(-5.0 * real_dt) - real_dt * 0.05, 0.0)
	var n: Vector2 = Vector2(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0)) * _shake
	var w: Weapon = current_weapon()
	if w != null:
		w.extra_pitch = n.y * deg_to_rad(2.2)
		w.extra_yaw = n.x * deg_to_rad(1.8)
	if _camera != null:
		_camera.h_offset = n.x * 0.035
		_camera.v_offset = n.y * 0.035


# ------------------------------------------------------------------ blade viewmodel

func _build_blade() -> void:
	_blade_root = Node3D.new()
	_blade_root.name = "BladeArm"
	_blade_root.position = blade_pivot
	_blade_root.visible = false
	add_child(_blade_root)
	var model: Node3D = Node3D.new()
	model.name = "Model"
	# Elbow at the pivot, forearm and blade pointing down -Z.
	model.position = Vector3(0.02, 0.05, -0.34)
	_blade_root.add_child(model)
	if not ResourceLoader.exists(BLADE_MODEL):
		return
	var src: Node = (load(BLADE_MODEL) as PackedScene).instantiate()
	for n: Node in src.find_children("*", "MeshInstance3D", true, false):
		var mi: MeshInstance3D = n
		var part: String = String(mi.name)
		var holder: Node3D = Node3D.new()
		holder.name = part
		holder.transform = mi.transform
		model.add_child(holder)
		if part.begins_with("Glow"):
			var glow: MeshInstance3D = MeshInstance3D.new()
			glow.mesh = mi.mesh
			glow.material_override = VM_LINE
			glow.set_instance_shader_parameter("line_color", hand_color * 1.4)
			holder.add_child(glow)
			continue
		var col: Color = hand_color
		if part.begins_with("Sleeve"):
			col = sleeve_color
		elif part.begins_with("Blade"):
			col = blade_color * 2.2
			_blade_holder = holder
			_blade_rest = holder.transform
		holder.add_child(NeonParts.create(mi.mesh, col, 0.0012, VM_FACE, VM_LINE, 30.0))
	src.free()
	# Slash trail: short segments along the blade's sweep, lit as it passes.
	_trail_lit.resize(TRAIL_SEGMENTS)
	_trail_lit.fill(-1.0)
	for i: int in TRAIL_SEGMENTS:
		var edges: PackedVector3Array = PackedVector3Array()
		var a: Transform3D = _blade_pose(_sweep_u_to_t(float(i) / TRAIL_SEGMENTS))
		var b: Transform3D = _blade_pose(_sweep_u_to_t(float(i + 1) / TRAIL_SEGMENTS))
		for r: float in TRAIL_RADII:
			edges.append(_tip(a, r))
			edges.append(_tip(b, r))
		var mi: MeshInstance3D = MeshInstance3D.new()
		mi.mesh = EdgeLineBuilder.build_line_mesh(edges, 0.0022)
		mi.material_override = VM_LINE
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.visible = false
		add_child(mi)
		_trail.append(mi)


func _sweep_u_to_t(u: float) -> float:
	return lerpf(melee_windup, melee_sweep_end, u)


## Point [param r] metres along the blade (from the elbow) for arm pose [param xf].
func _tip(xf: Transform3D, r: float) -> Vector3:
	return xf * Vector3(0.02, 0.09, -r - 0.05)


## Arm pivot transform (camera space) at melee time [param t].
func _blade_pose(t: float) -> Transform3D:
	var hidden_a: Vector3 = Vector3(-60.0, 70.0, 40.0)
	var start: Vector3 = Vector3(20.0, 66.0, 8.0)
	var finish: Vector3 = Vector3(2.0, -66.0, -12.0)
	var hidden_b: Vector3 = Vector3(-55.0, -95.0, -30.0)
	var e: Vector3
	if t < melee_windup:
		e = hidden_a.lerp(start, Weapon._smooth(t / melee_windup))
	elif t < melee_sweep_end:
		var u: float = (t - melee_windup) / (melee_sweep_end - melee_windup)
		e = start.lerp(finish, Weapon._smooth(u))
	else:
		e = finish.lerp(hidden_b, Weapon._smooth(clampf((t - melee_sweep_end) / (melee_time - melee_sweep_end), 0.0, 1.0)))
	var b: Basis = Basis.from_euler(Vector3(deg_to_rad(e.x), deg_to_rad(e.y), deg_to_rad(e.z)), EULER_ORDER_YXZ)
	return Transform3D(b, blade_pivot)


func _pose_blade() -> void:
	if _blade_root == null:
		return
	var active: bool = _melee_t >= 0.0
	_blade_root.visible = active
	if active:
		_blade_root.transform = _blade_pose(_melee_t)
		if _blade_holder != null:
			var ext: float = Weapon._smooth(clampf((_melee_t - 0.01) / 0.06, 0.0, 1.0))
			ext *= 1.0 - Weapon._smooth(clampf((_melee_t - (melee_time - 0.1)) / 0.1, 0.0, 1.0))
			_blade_holder.transform = _blade_rest * Transform3D(Basis.from_scale(Vector3(1.0, maxf(ext, 0.02), 1.0)), Vector3.ZERO)
	# Trail: a segment lights when the blade passes it, then fades.
	var u_now: float = -1.0
	if active and _melee_t >= melee_windup:
		u_now = clampf((_melee_t - melee_windup) / (melee_sweep_end - melee_windup), 0.0, 1.0)
	for i: int in _trail.size():
		if u_now >= 0.0 and _trail_lit[i] < 0.0 and Weapon._smooth(u_now) * TRAIL_SEGMENTS >= float(i):
			_trail_lit[i] = _melee_t
		var mi: MeshInstance3D = _trail[i]
		if _trail_lit[i] < 0.0 or not active:
			mi.visible = false
			continue
		var f: float = exp(-(_melee_t - _trail_lit[i]) / 0.07)
		mi.visible = f > 0.02
		mi.set_instance_shader_parameter("line_color", blade_color * 1.3 * f)


# ------------------------------------------------------------------ helpers

func _set_active(w: Weapon, on: bool) -> void:
	if not on:
		w.cancel_reload()
		w.blocked = false
		w.left_hand_hidden = false
		w.extra_pitch = 0.0
		w.extra_yaw = 0.0
	w.visible = on
	w.process_mode = Node.PROCESS_MODE_INHERIT if on else Node.PROCESS_MODE_DISABLED


static func _bump01(x: float) -> float:
	return sin(clampf(x, 0.0, 1.0) * PI)


func _owner_body() -> CollisionObject3D:
	var n: Node = get_parent()
	while n != null:
		if n is CharacterBody3D:
			return n
		n = n.get_parent()
	return null


func _owner_dead() -> bool:
	var b: Node = _owner_body()
	return b != null and b.has_method("is_dead") and bool(b.call("is_dead"))


func _find_camera() -> Camera3D:
	var n: Node = get_parent()
	while n != null:
		if n is Camera3D:
			return n
		n = n.get_parent()
	return null
