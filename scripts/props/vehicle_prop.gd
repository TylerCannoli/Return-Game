class_name VehicleProp
extends Node3D
## A non-driveable vehicle from assets/models/vehicles/ (spec 15): the chase's
## black SUV, motorcycles, helicopter and armoured truck. Wheels roll from the
## node's own motion; rotors spin at [member rotor_speed] (world time).

@export var model: String = "suv"
@export var line_color: Color = Color(0.22, 0.22, 0.27)
@export var thickness: float = 0.016
@export var rotor_speed: float = 0.0  ## rad/s for MainRotor (TailRotor spins 4.5x).

var parts: Node3D  ## The styled model (look up empties with part()).
var _wheels: Array[Node3D] = []
var _wheel_r: Array[float] = []
var _main_rotor: Node3D
var _tail_rotor: Node3D
var _last_pos: Vector3
var _built: bool = false


## Builds a prop right away (so the line meshes are ready before it's shown).
static func create(model_name: String, color: Color, line_thickness: float) -> VehicleProp:
	var v: VehicleProp = VehicleProp.new()
	v.name = model_name.capitalize().replace(" ", "")
	v.model = model_name
	v.line_color = color
	v.thickness = line_thickness
	v.build()
	return v


func _ready() -> void:
	build()
	_last_pos = global_position


func build() -> void:
	if _built:
		return
	_built = true
	parts = VehicleModel.build(model, {"body": line_color, "trim": line_color}, thickness, thickness * 0.5)
	if parts == null:
		parts = Node3D.new()
	add_child(parts)
	_wheels = VehicleModel.find_all(parts, "Wheel_")
	for w: Node3D in _wheels:
		_wheel_r.append(VehicleModel.wheel_radius(w))
	_main_rotor = part("MainRotor")
	_tail_rotor = part("TailRotor")


## A named node in the model (empty, rotor, light), or null.
func part(part_name: String) -> Node3D:
	return parts.find_child(part_name, true, false) as Node3D


## Adds forward-facing spot lights at the named empties (headlights).
func add_lamps(empties: Array[String], color: Color, energy: float, spot_range: float, angle_deg: float) -> void:
	for e: String in empties:
		var at: Node3D = part(e)
		if at == null:
			continue
		var s: SpotLight3D = SpotLight3D.new()
		s.light_color = color
		s.light_energy = energy
		s.spot_range = spot_range
		s.spot_angle = angle_deg
		s.spot_attenuation = 0.8
		s.shadow_enabled = false
		at.add_child(s)


func _process(delta: float) -> void:
	var moved: Vector3 = global_position - _last_pos
	_last_pos = global_position
	var forward: float = moved.dot(-global_basis.z)
	if absf(forward) > 1e-5 and absf(forward) < 20.0:
		for i: int in _wheels.size():
			_wheels[i].rotation.x = wrapf(_wheels[i].rotation.x - forward / _wheel_r[i], -PI, PI)
	if rotor_speed != 0.0:
		spin_rotors(delta * rotor_speed)


## Turns the main rotor by [param angle] (and the tail rotor 4.5x as fast).
func spin_rotors(angle: float) -> void:
	if _main_rotor != null:
		_main_rotor.rotation.y += angle
	if _tail_rotor != null:
		_tail_rotor.rotation.x += angle * 4.5
