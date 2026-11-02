class_name Pistol
extends Node3D
## Hitscan pistol with neon viewmodel. Child of the player Camera3D.
## Timing runs in player time (unaffected by Surge); VFX run in world time.
## See docs/specs/04-weapons.md.

const TRACER_SCENE: PackedScene = preload("res://scenes/combat/tracer.tscn")
const SPARKS_SCENE: PackedScene = preload("res://scenes/combat/impact_sparks.tscn")
const CASING_SCENE: PackedScene = preload("res://scenes/combat/casing.tscn")
const VM_LINE: Material = preload("res://assets/materials/viewmodel_line.tres")
const VM_FACE: Material = preload("res://assets/materials/viewmodel_face.tres")
const RAY_MASK: int = (1 << 0) | (1 << 3)  # world + hitboxes
const MODEL_SCENE: String = "res://assets/models/pistol/pistol.glb"

## Viewmodel line style (style test, docs/specs/11-art-style.md):
## BLUEPRINT = feature edges only; WIREFRAME = every edge; HYBRID = bright
## feature edges over a faint full wireframe; BOXES = the original placeholder.
enum ViewStyle { BLUEPRINT, WIREFRAME, HYBRID, BOXES }

@export_group("Stats")
@export var damage: float = 25.0
@export var fire_interval: float = 0.14
@export var mag_size: int = 12
@export var reload_time: float = 1.1
@export var max_range: float = 120.0

@export_group("Feel")
@export var view_style: ViewStyle = ViewStyle.BLUEPRINT
@export var model_color: Color = Color(0.88, 0.84, 1.0)
@export var hand_color: Color = Color(0.45, 0.85, 1.0)
@export var sleeve_color: Color = Color(0.55, 0.48, 0.78)
@export var tracer_color: Color = Color(1.0, 0.9, 1.0)
@export var spark_color: Color = Color(1.0, 0.85, 0.95)
@export var recoil_pitch_deg: float = 1.2
@export var recoil_recover_speed: float = 14.0
@export var kick_back: float = 0.045
@export var kick_up_deg: float = 7.0
@export var kick_recover_speed: float = 16.0
@export var flash_duration_real: float = 0.05

var _in_mag: int = 12
var _cooldown: float = 0.0
var _reload_left: float = 0.0
var _kick: float = 0.0  ## 0..1 viewmodel kick amount
var _camera_recoil: float = 0.0  ## radians currently applied to camera pitch
var _flash_until_usec: int = 0
var _model_rest: Transform3D

@onready var _camera: Camera3D = get_parent() as Camera3D
@onready var _model: Node3D = %Model
@onready var _muzzle: Marker3D = %Muzzle
@onready var _eject: Marker3D = %Eject
@onready var _flash: Node3D = %Flash


func _ready() -> void:
	_in_mag = mag_size
	_build_viewmodel()
	_model_rest = _model.transform
	_flash.visible = false
	GameEvents.ammo_changed.emit.call_deferred(_in_mag, mag_size)


func _process(delta: float) -> void:
	var pdt: float = delta * Surge.player_time_scale()
	var owner_body: Node = _find_owner_body()
	var alive: bool = owner_body == null or not owner_body.has_method("is_dead") or not owner_body.is_dead()
	var captured: bool = alive and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED

	_cooldown = maxf(_cooldown - pdt, 0.0)
	if _reload_left > 0.0:
		_reload_left -= pdt
		if _reload_left <= 0.0:
			_in_mag = mag_size
			GameEvents.ammo_changed.emit(_in_mag, mag_size)

	if captured and Input.is_action_just_pressed("reload"):
		_start_reload()
	if captured and Input.is_action_just_pressed("fire"):
		if _in_mag <= 0:
			Sfx.play("dry_fire", -6.0)
			_start_reload()
		elif _cooldown <= 0.0 and _reload_left <= 0.0:
			_fire()

	_update_feel(pdt)


func is_reloading() -> bool:
	return _reload_left > 0.0


func _start_reload() -> void:
	if _reload_left > 0.0 or _in_mag == mag_size:
		return
	_reload_left = reload_time
	Sfx.play("reload", -4.0)


func _fire() -> void:
	_in_mag -= 1
	_cooldown = fire_interval
	Sfx.play("pistol", -3.0, 0.06)
	GameEvents.ammo_changed.emit(_in_mag, mag_size)

	var from: Vector3 = _camera.global_position
	var dir: Vector3 = -_camera.global_basis.z
	var to: Vector3 = from + dir * max_range
	var query: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(from, to, RAY_MASK)
	query.collide_with_areas = true
	var body: CollisionObject3D = _find_owner_body()
	if body != null:
		query.exclude = [body.get_rid()]
	var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(query)

	var end_point: Vector3 = to
	if not hit.is_empty():
		end_point = hit.position
		var collider: Object = hit.collider
		if collider is Hitbox:
			var hb: Hitbox = collider
			var killed: bool = hb.hit(damage, end_point, dir)
			GameEvents.hit_confirmed.emit(killed, hb.is_head)
			if not killed:
				Sfx.play("hit", -8.0 if not hb.is_head else -4.0, 0.0)
		else:
			var sparks: ImpactSparks = SPARKS_SCENE.instantiate()
			_fx_parent().add_child(sparks)
			sparks.setup(end_point, hit.normal, spark_color)

	var tracer: Tracer = TRACER_SCENE.instantiate()
	_fx_parent().add_child(tracer)
	tracer.setup(_muzzle.global_position, end_point, tracer_color)

	_spawn_casing()
	_kick = 1.0
	_camera_recoil += deg_to_rad(recoil_pitch_deg)
	_flash_until_usec = Time.get_ticks_usec() + int(flash_duration_real * 1_000_000.0)
	_flash.rotation.z = randf() * TAU
	_flash.scale = Vector3.ONE * randf_range(0.8, 1.2)


func _spawn_casing() -> void:
	var casing: Casing = CASING_SCENE.instantiate()
	_fx_parent().add_child(casing)
	casing.global_position = _eject.global_position
	var right: Vector3 = _camera.global_basis.x
	var up: Vector3 = _camera.global_basis.y
	var back: Vector3 = _camera.global_basis.z
	casing.linear_velocity = right * randf_range(1.8, 2.6) + up * randf_range(1.5, 2.2) + back * 0.3
	casing.angular_velocity = Vector3(randf_range(-20, 20), randf_range(-20, 20), randf_range(-20, 20))


func _update_feel(pdt: float) -> void:
	# Camera recoil: applied as an offset on the camera's own pitch, recovering.
	var recovered: float = _camera_recoil * (1.0 - exp(-recoil_recover_speed * pdt))
	_camera_recoil -= recovered
	_camera.rotation.x = _camera_recoil

	# Viewmodel kick (back + up) and reload dip.
	_kick = maxf(_kick - kick_recover_speed * pdt * _kick - pdt * 2.0, 0.0)
	var t: Transform3D = _model_rest
	t.origin += Vector3(0.0, 0.0, kick_back * _kick)
	t.basis = t.basis * Basis(Vector3.RIGHT, deg_to_rad(kick_up_deg) * _kick)
	if _reload_left > 0.0:
		var p: float = 1.0 - _reload_left / reload_time
		var dip: float = sin(p * PI)
		t.origin += Vector3(0.0, -0.12 * dip, 0.0)
		t.basis = t.basis * Basis(Vector3.FORWARD, deg_to_rad(35.0) * dip)
	_model.transform = t

	_flash.visible = Time.get_ticks_usec() < _flash_until_usec


## Where spawned effects live: the current scene, or the root as a fallback.
func _fx_parent() -> Node:
	var scene: Node = get_tree().current_scene
	return scene if scene != null else get_tree().root


func _find_owner_body() -> CollisionObject3D:
	var n: Node = get_parent()
	while n != null:
		if n is CharacterBody3D:
			return n
		n = n.get_parent()
	return null


## Rebuilds the viewmodel in another style (style test / debug).
func rebuild_viewmodel(style: ViewStyle) -> void:
	view_style = style
	for c: Node in _model.get_children():
		if c != _muzzle and c != _eject:
			c.queue_free()
	_build_viewmodel()


func _build_viewmodel() -> void:
	if view_style != ViewStyle.BOXES and ResourceLoader.exists(MODEL_SCENE):
		_build_from_model()
		return
	_build_box_viewmodel()


func _build_from_model() -> void:
	var src: Node = (load(MODEL_SCENE) as PackedScene).instantiate()
	var colors: Dictionary = {"Gun": model_color, "Hand": hand_color, "Sleeve": sleeve_color}
	for n: Node in src.find_children("*", "MeshInstance3D", true, false):
		var mi: MeshInstance3D = n
		var col: Color = colors.get(String(mi.name), model_color)
		var holder: Node3D = Node3D.new()
		holder.name = String(mi.name)
		holder.transform = mi.transform
		_model.add_child(holder)
		var mesh: Mesh = mi.mesh
		match view_style:
			ViewStyle.BLUEPRINT:
				holder.add_child(NeonParts.create(mesh, col, 0.0011, VM_FACE, VM_LINE, 30.0))
			ViewStyle.WIREFRAME:
				holder.add_child(NeonParts.create(mesh, col, 0.0008, VM_FACE, VM_LINE, 0.0))
			ViewStyle.HYBRID:
				holder.add_child(NeonParts.create(mesh, col, 0.0011, VM_FACE, VM_LINE, 30.0))
				var faint: Node3D = NeonParts.create(mesh, col * 0.3, 0.0006, VM_FACE, VM_LINE, 0.0)
				faint.get_node("Faces").queue_free()
				holder.add_child(faint)
	for marker: String in ["Muzzle", "Eject"]:
		var e: Node3D = src.find_child(marker, true, false) as Node3D
		if e != null:
			(_muzzle if marker == "Muzzle" else _eject).position = e.position
	src.free()
	_add_flash()


func _build_box_viewmodel() -> void:
	# name, size, position, rotation (deg)
	var parts: Array = [
		["Slide", Vector3(0.034, 0.038, 0.2), Vector3(0, 0.02, -0.1), Vector3.ZERO],
		["Frame", Vector3(0.03, 0.024, 0.17), Vector3(0, -0.011, -0.09), Vector3.ZERO],
		["Grip", Vector3(0.03, 0.11, 0.046), Vector3(0, -0.068, -0.012), Vector3(14, 0, 0)],
		["Guard", Vector3(0.012, 0.03, 0.05), Vector3(0, -0.035, -0.065), Vector3.ZERO],
		["FrontSight", Vector3(0.007, 0.01, 0.01), Vector3(0, 0.044, -0.19), Vector3.ZERO],
		["RearSight", Vector3(0.026, 0.01, 0.012), Vector3(0, 0.044, -0.016), Vector3.ZERO],
		["Hand", Vector3(0.055, 0.075, 0.07), Vector3(0.004, -0.075, 0.0), Vector3(14, 0, 0)],
		["Forearm", Vector3(0.06, 0.06, 0.26), Vector3(0.025, -0.15, 0.12), Vector3(28, 8, 0)],
	]
	for p: Array in parts:
		var box: BoxMesh = BoxMesh.new()
		box.size = p[1]
		var part: Node3D = NeonParts.create(box, model_color, 0.0032, VM_FACE, VM_LINE)
		part.name = p[0]
		part.position = p[2]
		part.rotation_degrees = p[3]
		_model.add_child(part)
	_add_flash()


func _add_flash() -> void:
	for c: Node in _flash.get_children():
		c.queue_free()
	# Muzzle flash: crossed thin bars, billboarded by being a child of the camera-facing model.
	for i: int in 4:
		var bar: BoxMesh = BoxMesh.new()
		bar.size = Vector3(0.006, 0.08 if i % 2 == 0 else 0.045, 0.002)
		var mi: MeshInstance3D = MeshInstance3D.new()
		mi.mesh = bar
		mi.material_override = VM_LINE
		mi.rotation.z = i * PI / 4.0
		mi.set_instance_shader_parameter("line_color", Color(1.0, 0.95, 1.0) * 1.4)
		_flash.add_child(mi)
