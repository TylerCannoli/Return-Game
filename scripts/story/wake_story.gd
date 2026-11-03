extends StoryScript
## Beat 4: waking up. The car is upside down, the world is grey and blurred,
## and the back seat is empty. Only her yellow is left. Ends on the title card,
## then the Alley (spec 21). See docs/specs/10-inciting-incident.md.

const NEXT_SCENE: String = "res://scenes/levels/alley.tscn"
const HER_YELLOW: Color = Color(1.0, 0.9, 0.5)
const CAR_COLOR: Color = Color(0.5, 0.89, 0.77)
const GROUND_Y: float = 0.02  ## Trail bits sit just above the road (y = 0).

@onready var _car: NeonCar = %CrashedCar
var _trail: Array[Vector3] = []
var _siren: AudioStreamPlayer3D


func run() -> void:
	var player: Player = player_node() as Player
	player.armed = false
	Surge.enabled = false
	player.move_locked = true
	player.lie = 1.0
	Story.set_black(1.0)
	Story.set_grade(0.92, 0.7, 0.02, 3.0)
	_build_site()
	stop_music(0.5)
	ambience("amb_wreck", 4.0)
	Sfx.play("ringing", -8.0, 0.0)
	await wait(2.5)
	# Eyes opening... and closing... and opening.
	await Story.fade_to(0.55, 1.4)
	await Story.fade_to(0.95, 0.9)
	await Story.fade_to(0.35, 1.8)
	await say("RHETT", "...kiddo?")
	await interact(player.global_position, 6.0, "Get up")
	var rise: Tween = create_tween().set_ignore_time_scale(true)
	rise.tween_property(player, "lie", 0.0, 2.0)
	music("aftermath", 4.0)
	Story.fade_to(0.12, 2.0)
	Story.set_grade(0.86, 0.45, 0.012, 1.6)
	await rise.finished
	player.move_locked = false
	player.stagger = 1.0

	var peek: Vector3 = _car.global_transform * Vector3(1.7, 0.0, 0.85)
	peek.y = 0.0
	objective("Check the car", peek + Vector3.UP * 1.2)
	await interact(peek, 2.2, "Look inside")
	clear_objective()
	player.move_locked = true
	var seat: Vector3 = _car.global_transform * Vector3(0.42, 0.75, 0.85)
	var look: Vector3 = seat - player.global_position
	player.rotation.y = atan2(-look.x, -look.z)
	(player.find_child("Head", true, false) as Node3D).rotation.x = deg_to_rad(-28.0)
	Story.set_grade(0.88, 0.35, 0.006, 0.5)
	await wait(1.6)
	await say("RHETT", "No.")
	await say("RHETT", "No, no, no...")
	await wait(0.8)
	await say("RHETT", "KIDDO!", 2.2)
	player.move_locked = false
	player.stagger = 0.75

	objective("Find her", _trail[_trail.size() - 1] + Vector3.UP)
	await reach(_trail[2], 2.5)
	clear_objective()
	await fade_out(2.5)
	Story.set_grade(0.0, 0.0, 0.0, 0.0)
	Sfx.stop_loop(_siren, 1.0)
	_siren = null
	ambience("", 2.0)
	Story.title("RHETT TURN HER", "", 6.5)
	await wait(7.0)
	await go_to(NEXT_SCENE, 0.1)


func _build_site() -> void:
	# The cut seat belt in the back seat: the only colour left on screen.
	var belt: BoxMesh = BoxMesh.new()
	belt.size = Vector3(0.05, 0.55, 0.03)
	var b: Node3D = NeonParts.create(belt, HER_YELLOW * 1.4, 0.008, NeonParts.LINE_MATERIAL)
	b.position = Vector3(0.75, 1.05, 0.95)
	b.rotation.z = 0.4
	_car.body.add_child(b)
	# A trail of her yellow leading away down the cross street's south arm, where the
	# truck stopped (they carried her to it). Everything sits on the ground (y = 0), not
	# at the wreck's origin height (~1.5 m: the car lies on its roof).
	var start: Vector3 = _car.global_position
	start.y = 0.0
	for i: int in 7:
		var p: Vector3 = start + Vector3(1.2 + sin(i * 1.7) * 0.8, GROUND_Y, 3.0 + i * 4.5)
		_trail.append(p)
		var bit: BoxMesh = BoxMesh.new()
		bit.size = Vector3(0.12, 0.03, 0.2)
		var n: Node3D = NeonParts.create(bit, HER_YELLOW * (1.2 - i * 0.12), 0.006, NeonParts.LINE_MATERIAL)
		n.position = p
		n.rotation.y = randf() * TAU
		add_child(n)
	# Debris: body panels and glass, strewn back toward the impact.
	var back: Vector3 = (ChaseDirector.IMPACT_POS - start)
	back.y = 0.0
	back = back.normalized()
	for i: int in 28:
		var d: BoxMesh = BoxMesh.new()
		var glass: bool = i % 3 == 0
		d.size = Vector3(randf_range(0.05, 0.25), 0.02, randf_range(0.05, 0.25)) if glass else Vector3(randf_range(0.2, 0.9), randf_range(0.03, 0.15), randf_range(0.2, 0.7))
		var n2: Node3D = NeonParts.create(d, Color(0.9, 0.95, 1.0) if glass else CAR_COLOR, 0.006)
		var along: float = randf_range(-3.0, 13.0)
		var side: Vector3 = back.cross(Vector3.UP) * randf_range(-4.0, 4.0)
		n2.position = start + back * along + side + Vector3(0, d.size.y * 0.5 + 0.005, 0)
		n2.rotation = Vector3(0, randf() * TAU, randf_range(-0.2, 0.2))
		add_child(n2)
	# Skid marks back toward the impact.
	for k: int in 2:
		var skid: BoxMesh = BoxMesh.new()
		skid.size = Vector3(0.25, 0.01, 12.0)
		var s: Node3D = NeonParts.create(skid, Color(0.3, 0.3, 0.35), 0.004)
		s.position = start + back * 6.5 + back.cross(Vector3.UP) * (k * 1.4 - 0.7) + Vector3(0, 0.012, 0)
		s.rotation.y = atan2(-back.x, -back.z)
		add_child(s)
	# Sirens, far away.
	var siren_at: Node3D = Node3D.new()
	add_child(siren_at)
	siren_at.global_position = start + Vector3(90, 3, -60)
	_siren = Sfx.play_loop_3d("siren_loop", siren_at, -6.0, 30.0)
