class_name VehicleCrew
extends RefCounted
## People in the chase vehicles (spec 10): Silva elites riding the motorcycles and
## the armoured truck's crew (a driver and Garett Silva, DECISIONS #28).
## Posed with the rig's clips (spec 20 task 2: RigClips "ride", "ride_aim", "drive",
## "sit_brace", authored to these vehicles' seats, bars and pegs). Works before the
## vehicle enters the tree; the clips play in world time once it does.

## Silva elites (the prologue's ENEMY_ELITE gold).
const ELITE: Color = Color(1.0, 0.8, 0.25)
const DRIVER: Color = Color(1.0, 0.36, 0.22)
## Garett: pale ivory-red, suited (collar, tie, shades). The sculpted face comes later.
const GARETT: Color = Color(1.0, 0.86, 0.78)
## Pelvis height over a seat empty (the clips' vehicle geometry assumes it).
const SEAT_PELVIS: float = 0.08


## Seats a heavy elite on a VehicleProp motorcycle (hides the GLB's placeholder rider).
## Returns the pivots (plus "Root", "Gun").
static func seat_rider(bike: VehicleProp, color: Color = ELITE) -> Dictionary:
	for n: String in ["Rider", "Glow_Visor"]:
		var placeholder: Node3D = bike.part(n)
		if placeholder != null:
			placeholder.visible = false
	var root: Node3D = Node3D.new()
	root.name = "Crew"
	var seat: Node3D = bike.part("RiderSeat")
	root.position = seat.position if seat != null else Vector3(0, 0.92, 0.28)
	bike.add_child(root)
	var p: Dictionary = NeonMannequin.build(root, color)
	p["Root"] = root
	for piece: String in ["Helmet", "ChestPlate", "BackPlate", "ShoulderPadL", "ShoulderPadR", "ThighPlateL",
			"ThighPlateR", "KneePlateL", "KneePlateR"]:
		Outfit.attach(p, piece, Outfit.tint_of(color), 0.0)
	var gun: Node3D = Grunt.make_weapon("gun", color.lerp(Color.WHITE, 0.3))
	gun.name = "Pistol"
	(p["HandR"] as Node3D).add_child(gun)
	p["Gun"] = gun
	NeonMannequin.rig_of(p).set_base(&"sit", 0.0)
	NeonMannequin.pose_sit(p, SEAT_PELVIS, &"ride")
	pose_riding(p, bike)
	return p


## Tucked racing crouch: hands on the clip-ons, knees on the tank, feet on the pegs.
static func pose_riding(p: Dictionary, _bike: Node3D) -> void:
	var rig: NeonRig = NeonMannequin.rig_of(p)
	if rig.current_action() != &"ride":
		rig.play_action(&"ride", 0.3)
	rig.set_twist(0.0)
	(p["Gun"] as Node3D).visible = false


## One arm off the bars, the torso twisted: aims the pistol at a world point.
## Call every frame while aiming (the bike must be in the tree).
static func pose_aiming(p: Dictionary, _bike: Node3D, world_target: Vector3) -> void:
	var rig: NeonRig = NeonMannequin.rig_of(p)
	if rig.current_action() != &"ride_aim":
		rig.play_action(&"ride_aim", 0.2)
	var local: Vector3 = (p["Root"] as Node3D).global_transform.affine_inverse() * world_target
	var yaw: float = atan2(-local.x, -local.z)  # 0 ahead, +PI/2 left, -PI/2 right
	# The clip's arm points to the right (-PI/2); twist the torso the rest of the way.
	rig.set_twist(clampf(wrapf(yaw + PI * 0.5, -PI, PI), -1.6, 1.0))
	(p["Gun"] as Node3D).visible = true


## Seats the truck crew at the cab's DriverSeat / PassengerSeat empties.
## Returns {"driver": pivots, "garett": pivots}.
static func seat_truck_crew(truck: VehicleProp) -> Dictionary:
	var out: Dictionary = {}
	var specs: Array = [["driver", "DriverSeat", DRIVER, ["Cap", "Shades", "Collar"], &"drive"],
		["garett", "PassengerSeat", GARETT, ["Collar", "Tie", "Shades"], &"sit_brace"]]
	for spec: Array in specs:
		var seat: Node3D = truck.part(spec[1])
		if seat == null:
			continue
		var root: Node3D = Node3D.new()
		root.name = String(spec[0]).capitalize()
		root.position = seat.position
		truck.add_child(root)
		var p: Dictionary = NeonMannequin.build(root, spec[2])
		for piece: String in spec[3]:
			Outfit.attach(p, piece, Outfit.accent_of(spec[2]), 0.6)
		NeonMannequin.rig_of(p).set_base(&"sit", 0.0)
		NeonMannequin.pose_sit(p, SEAT_PELVIS, spec[4])
		p["Root"] = root
		out[spec[0]] = p
	return out
