class_name Footsteps
extends RefCounted
## Footstep helpers: surface lookup, stride cadence, landing volume.
## See docs/specs/18-sound-design.md ("Footsteps").
##
## Surfaces: concrete (default), metal, tile, grass, wood. A surface comes from:
## 1. a floor rect: a node in group "floor_surface" with `surface` metadata (the
##    generators' floor planes, or bare Node3Ds with a `surface_size` Vector2),
##    when the feet are at its height (big ground colliders cover several floors);
## 2. else the floor collider's `surface` metadata (or an ancestor's, up to 3 levels);
## 3. else concrete.

const DEFAULT_SURFACE: String = "concrete"
const SURFACES: Array[String] = ["concrete", "metal", "tile", "grass", "wood"]
const WALK_STRIDE: float = 2.0
const SPRINT_STRIDE: float = 2.6
const CROUCH_STRIDE: float = 1.6
## Feet within this band above/below a floor rect count as standing on it.
const RECT_ABOVE: float = 0.35
const RECT_BELOW: float = 0.3

static var _rects_scene_id: int = 0
static var _rects: Array[Dictionary] = []


## `surface` metadata on the collider or one of its first 3 ancestors ("" if none).
static func surface_of(collider: Object) -> String:
	var n: Node = collider as Node
	for i: int in 4:
		if n == null:
			break
		if n.has_meta(&"surface"):
			return String(n.get_meta(&"surface"))
		n = n.get_parent()
	return ""


## Surface of the smallest floor rect under [param feet] ("" if none).
## Each rect: {"rect": Rect2 (x/z), "y": float, "surface": String}.
static func surface_from_rects(feet: Vector3, rects: Array[Dictionary]) -> String:
	var best: String = ""
	var best_area: float = INF
	for r: Dictionary in rects:
		var rect: Rect2 = r["rect"]
		var dy: float = feet.y - float(r["y"])
		if dy > RECT_ABOVE or dy < -RECT_BELOW:
			continue
		if not rect.has_point(Vector2(feet.x, feet.z)):
			continue
		var area: float = rect.get_area()
		if area < best_area:
			best_area = area
			best = r["surface"]
	return best


## Floor rect first, then the collider, then concrete.
static func resolve(collider: Object, feet: Vector3, rects: Array[Dictionary]) -> String:
	var s: String = surface_from_rects(feet, rects)
	if s == "":
		s = surface_of(collider)
	return s if SURFACES.has(s) else DEFAULT_SURFACE


## Floor rects of the current scene (cached per scene instance).
static func rects_for(tree: SceneTree) -> Array[Dictionary]:
	var scene: Node = tree.current_scene
	var id: int = scene.get_instance_id() if scene != null else 0
	if id != _rects_scene_id:
		_rects_scene_id = id
		_rects = collect_rects(tree.get_nodes_in_group(&"floor_surface"))
	return _rects


static func collect_rects(nodes: Array[Node]) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for n: Node in nodes:
		var n3: Node3D = n as Node3D
		if n3 == null or not n3.has_meta(&"surface"):
			continue
		var size: Vector2 = Vector2.ZERO
		if n3.has_meta(&"surface_size"):
			size = n3.get_meta(&"surface_size")
		elif n3 is MeshInstance3D and (n3 as MeshInstance3D).mesh is PlaneMesh:
			size = ((n3 as MeshInstance3D).mesh as PlaneMesh).size
		if size == Vector2.ZERO:
			continue
		var p: Vector3 = n3.global_position
		out.append({"rect": Rect2(p.x - size.x * 0.5, p.z - size.y * 0.5, size.x, size.y), "y": p.y,
				"surface": String(n3.get_meta(&"surface"))})
	return out


## The floor collider from a body's last move_and_slide (null if airborne).
static func floor_collider(body: CharacterBody3D) -> Object:
	for i: int in body.get_slide_collision_count():
		var c: KinematicCollision3D = body.get_slide_collision(i)
		if c.get_normal().dot(body.up_direction) > 0.7:
			return c.get_collider()
	return null


## Sound name for a surface ("step_concrete" …).
static func step_sound(surface: String) -> String:
	return "step_" + (surface if SURFACES.has(surface) else DEFAULT_SURFACE)


static func stride_length(sprinting: bool, crouching: bool) -> float:
	if crouching:
		return CROUCH_STRIDE
	return SPRINT_STRIDE if sprinting else WALK_STRIDE


static func step_volume_db(sprinting: bool, crouching: bool) -> float:
	if crouching:
		return -24.0
	return -11.0 if sprinting else -15.0


## Landing volume from the downward speed at touchdown (m/s); -INF = too soft to hear.
static func land_volume_db(fall_speed: float) -> float:
	if fall_speed < 2.5:
		return -INF
	return lerpf(-16.0, 0.0, clampf((fall_speed - 2.5) / 9.5, 0.0, 1.0))


## Footfalls between two walk phases (one per half cycle: the grunt's gait).
static func phase_steps(prev_phase: float, new_phase: float) -> int:
	return maxi(floori(new_phase / PI) - floori(prev_phase / PI), 0)


## Distance-based cadence: add the distance travelled on the floor; true when a step lands.
class Stride:
	extends RefCounted
	var distance: float = 0.0

	func advance(travelled: float, stride: float) -> bool:
		distance += travelled
		if distance >= stride:
			distance = fmod(distance, stride)
			return true
		return false

	func reset(to: float = 0.0) -> void:
		distance = to
