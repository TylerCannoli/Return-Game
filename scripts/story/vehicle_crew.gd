class_name VehicleCrew
extends RefCounted
## People in the chase vehicles (spec 10): Silva elites riding the motorcycles and
## the armoured truck's crew (a driver and Garett Silva, DECISIONS #28).
## Rigid-pivot posing on NeonMannequin pivots, worked out in the vehicle's own space
## so it runs before the vehicle enters the tree. Everything that poses a person
## lives here, so the skeleton/animation system can replace it in one place.

## Silva elites (the prologue's ENEMY_ELITE gold).
const ELITE: Color = Color(1.0, 0.8, 0.25)
const DRIVER: Color = Color(1.0, 0.36, 0.22)
## Garett: pale ivory-red, suited (collar, tie, shades). The sculpted face comes later.
const GARETT: Color = Color(1.0, 0.86, 0.78)
const THIGH: float = 0.45
const SHIN: float = 0.5
const ARM: float = 0.6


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
	p["Gun"] = _pistol(p, color)
	(p["Gun"] as Node3D).visible = false
	pose_riding(p, bike)
	return p


## Tucked racing crouch: hands on the clip-ons, knees on the tank, feet on the pegs.
static func pose_riding(p: Dictionary, bike: Node3D) -> void:
	(p["Pelvis"] as Node3D).position.y = 0.08
	(p["Pelvis"] as Node3D).rotation = Vector3(deg_to_rad(-20.0), 0, 0)
	(p["Chest"] as Node3D).rotation = Vector3(deg_to_rad(-38.0), 0, 0)
	(p["Head"] as Node3D).rotation = Vector3(deg_to_rad(48.0), 0, 0)
	for s: int in [-1, 1]:
		var side: String = "L" if s < 0 else "R"
		_leg(p, side, bike, Vector3(s * 0.17, 0.44, 0.12), Vector3(0, 0.6, -1))
		_aim(p["Shoulder" + side], Vector3(s * 0.3, 0.95, -0.55), bike)
	(p["Gun"] as Node3D).visible = false


## One arm off the bars, the torso twisted: aims the pistol at a world point.
## Call every frame while aiming (the bike must be in the tree).
static func pose_aiming(p: Dictionary, bike: Node3D, world_target: Vector3) -> void:
	var local: Vector3 = bike.global_transform.affine_inverse() * world_target
	var yaw: float = atan2(-local.x, -local.z)
	(p["Chest"] as Node3D).rotation = Vector3(deg_to_rad(-14.0), clampf(yaw * 0.45, -1.3, 1.3), 0)
	(p["Head"] as Node3D).rotation = Vector3(deg_to_rad(10.0), clampf(yaw * 0.4, -1.1, 1.1), 0)
	_aim(p["ShoulderR"], local, bike)
	_aim(p["ShoulderL"], Vector3(-0.3, 0.95, -0.55), bike)
	(p["Gun"] as Node3D).visible = true


## Seats the truck crew at the cab's DriverSeat / PassengerSeat empties.
## Returns {"driver": pivots, "garett": pivots}.
static func seat_truck_crew(truck: VehicleProp) -> Dictionary:
	var out: Dictionary = {}
	var specs: Array = [["driver", "DriverSeat", DRIVER, ["Cap", "Shades", "Collar"]],
		["garett", "PassengerSeat", GARETT, ["Collar", "Tie", "Shades"]]]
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
		NeonMannequin.pose_sit(p, 0.08)
		(p["Chest"] as Node3D).rotation.x = deg_to_rad(-8.0)
		p["Root"] = root
		out[spec[0]] = p
	if out.has("driver"):
		var d: Dictionary = out["driver"]
		var wheel: Vector3 = Vector3(-0.62, 2.18, -4.45)
		(d["Chest"] as Node3D).rotation.x = deg_to_rad(-16.0)
		_aim(d["ShoulderL"], wheel + Vector3(-0.17, 0.02, 0), truck)
		_aim(d["ShoulderR"], wheel + Vector3(0.17, 0.02, 0), truck)
	if out.has("garett"):
		var g: Dictionary = out["garett"]
		# Leaning forward, one hand on the dash, watching the road (the car).
		(g["Chest"] as Node3D).rotation = Vector3(deg_to_rad(-12.0), deg_to_rad(-10.0), 0)
		(g["Head"] as Node3D).rotation.y = deg_to_rad(-20.0)
		_aim(g["ShoulderR"], Vector3(0.75, 2.05, -4.75), truck)
		(g["ShoulderL"] as Node3D).rotation = Vector3(deg_to_rad(40.0), 0, deg_to_rad(-8.0))
	return out


# --- Rigid-pivot helpers ------------------------------------------------------------------

## The node's transform relative to [param root] (works outside the tree).
static func _xf(node: Node, root: Node) -> Transform3D:
	var t: Transform3D = Transform3D.IDENTITY
	var n: Node = node
	while n != null and n != root:
		t = (n as Node3D).transform * t
		n = n.get_parent()
	return t


## Turns [param pivot] so its limb (local -Y) points at [param target] (root space), keeping
## its X axis close to [param lateral] (root space) so knees and elbows bend the right way.
static func _aim(pivot: Node3D, target: Vector3, root: Node3D, lateral: Vector3 = Vector3.RIGHT) -> void:
	var parent_xf: Transform3D = _xf(pivot.get_parent(), root)
	var origin: Vector3 = parent_xf * pivot.position
	var to: Vector3 = target - origin
	if to.length() < 0.001:
		return
	var inv: Basis = parent_xf.basis.inverse()
	var y: Vector3 = (inv * -to).normalized()
	var x: Vector3 = (inv * lateral).normalized()
	x = (x - y * x.dot(y))
	if x.length() < 0.01:
		x = Vector3.FORWARD.cross(y)
	x = x.normalized()
	var z: Vector3 = x.cross(y).normalized()
	pivot.basis = Basis(x, y, z)


## Two-bone leg: hip -> knee -> foot at [param foot] (root space), knee toward [param pole].
static func _leg(p: Dictionary, side: String, root: Node3D, foot: Vector3, pole: Vector3) -> void:
	var hip: Node3D = p["Hip" + side]
	var h: Vector3 = _xf(hip.get_parent(), root) * hip.position
	var to: Vector3 = foot - h
	var d: float = clampf(to.length(), 0.05, THIGH + SHIN - 0.01)
	var dir: Vector3 = to.normalized()
	var a: float = (THIGH * THIGH - SHIN * SHIN + d * d) / (2.0 * d)
	var k: float = sqrt(maxf(THIGH * THIGH - a * a, 0.0))
	var pl: Vector3 = (pole - dir * pole.dot(dir)).normalized()
	var knee: Vector3 = h + dir * a + pl * k
	_aim(hip, knee, root)
	_aim(p["Knee" + side], h + dir * d, root)


static func _pistol(p: Dictionary, color: Color) -> Node3D:
	var b: BoxMesh = BoxMesh.new()
	b.size = Vector3(0.05, 0.24, 0.1)
	var gun: Node3D = NeonParts.create(b, color.lerp(Color.WHITE, 0.3), 0.008)
	gun.name = "Pistol"
	gun.position = Vector3(0, -0.66, -0.03)
	(p["ShoulderR"] as Node3D).add_child(gun)
	return gun
