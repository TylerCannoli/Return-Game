extends Node
## Fog for a level 120 m up (spec 23c): thin outside on the bridge and the roof, so the
## Plaza and the city read far below (with a height haze over the streets), and a dense
## violet haze inside PRISM, so the lasers, the strobe and the moving heads have air to
## light. SSR is on only outside (performance). Works on a duplicate of the
## scene's Environment (the shared one is untouched).

@export var outside_density: float = 0.0032
@export var inside_density: float = 0.022
@export var back_density: float = 0.03
@export var haze_height: float = 45.0
@export var haze_density: float = 0.012
@export var inside_color: Color = Color(0.16, 0.04, 0.26)
## Crowd bodies are hidden past this (the haze covers it; CrowdPerson's own default is 30 m).
@export var crowd_range: float = 21.0

var _env: Environment
var _out_color: Color
var _k: float = 0.0  # 0 outside .. 1 inside
var _back: float = 0.0
var _last_usec: int = 0
var _first: bool = true


func _ready() -> void:
	_setup.call_deferred()


func _setup() -> void:
	var scene: Node = _scene()
	if scene == null:
		return
	var found: Array[Node] = scene.find_children("*", "WorldEnvironment", true, false)
	if found.is_empty() or (found[0] as WorldEnvironment).environment == null:
		return
	var we: WorldEnvironment = found[0]
	_env = we.environment.duplicate() as Environment
	we.environment = _env
	_out_color = _env.fog_light_color
	_trim_crowd(scene)
	_env.fog_height = haze_height
	_apply()


## The club's crowd is dense and seen across a 46 m hall: draw bodies to [member crowd_range].
func _trim_crowd(scene: Node) -> void:
	for c: Node in scene.find_children("*", "Node3D", true, false):
		if not c is CrowdPerson:
			continue
		for g: Node in c.find_children("*", "GeometryInstance3D", true, false):
			var gi: GeometryInstance3D = g
			if gi.visibility_range_end > 0.0:
				gi.visibility_range_end = minf(gi.visibility_range_end, crowd_range)
				gi.visibility_range_end_margin = 3.0


func _process(_delta: float) -> void:
	if _env == null:
		return
	var now: int = Time.get_ticks_usec()
	var dt: float = minf((now - _last_usec) / 1_000_000.0, 0.1) if _last_usec > 0 else 0.0
	_last_usec = now
	var p: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	if p == null:
		return
	var a: ClubSound.Area = ClubSound.area_of(p.global_position)
	var inside: bool = a == ClubSound.Area.CLUB or a == ClubSound.Area.BACK or a == ClubSound.Area.STAIRS
	var k0: float = _k
	var b0: float = _back
	_k = move_toward(_k, 1.0 if inside else 0.0, dt * 1.5)
	# SSR only outside (the bridge, the roof): inside PRISM the hazy, emissive hall gains little
	# from it and its views over the whole hall are the level's most expensive (~1.1 ms at 1080p).
	var ssr: bool = not inside
	if ssr != _env.ssr_enabled:
		_env.ssr_enabled = ssr
	_back = move_toward(_back, 1.0 if a != ClubSound.Area.CLUB else 0.0, dt * 1.5)
	if k0 != _k or b0 != _back or _first:
		_first = false
		_apply()


func _apply() -> void:
	var dense: float = lerpf(inside_density, back_density, _back)
	_env.fog_density = lerpf(outside_density, dense, _k)
	_env.fog_height_density = haze_density * (1.0 - _k)
	_env.fog_light_color = _out_color.lerp(inside_color, _k)


## The running scene (the tree root's last child when current_scene isn't set, e.g. dev tools).
func _scene() -> Node:
	var cs: Node = get_tree().current_scene
	return cs if cs != null else get_tree().root.get_child(get_tree().root.get_child_count() - 1)
