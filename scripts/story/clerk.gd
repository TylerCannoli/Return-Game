class_name Clerk
extends Node3D
## The lobby receptionist in the prologue opening (spec 09): stands behind the grand desk
## in a suit and headset, talks (the "talk" clip) while the story has him speak, slaps
## the panic button under the ledge ("reach"), then ducks and runs for the staff door
## along [member escape_path] with his hands up, and is gone. World time.

signal pressed

@export var color: Color = Color(0.82, 0.9, 1.0)
@export var suit_color: Color = Color(0.55, 0.7, 1.0)
@export var tie_color: Color = Color(1.0, 0.82, 0.4)
## Run path (world points) after the alarm; he despawns at the last one.
@export var escape_path: PackedVector3Array = PackedVector3Array()
@export var run_speed: float = 4.6

var _pivots: Dictionary
var _rig: NeonRig
var _talking: bool = false
var _running: bool = false
var _path_i: int = 0
var _hands: float = 0.0
var _t: float = 0.0
var _fear: float = 0.0


func _ready() -> void:
	add_to_group("dynamic")
	_pivots = NeonMannequin.build(self, color)
	for piece: String in ["Collar", "Tie", "Headphones"]:
		Outfit.attach(_pivots, piece, tie_color if piece == "Tie" else suit_color, 0.75)
	_rig = NeonMannequin.rig_of(_pivots)
	if _rig != null:
		_rig.set_base(&"idle", 0.0)


## Gestures while speaking (true) or idles (false).
func talk(on: bool) -> void:
	_talking = on
	if _rig != null and not _running:
		_rig.set_base(&"talk" if on else &"idle", 0.3)


## Freezes in shock (head up, a small step back).
func shock() -> void:
	_fear = 1.0
	talk(false)


## Reaches under the ledge and hits the button: emits [signal pressed] on contact (after
## [param seconds]). Awaitable.
func press_alarm(seconds: float = 0.35) -> void:
	if _rig != null:
		_rig.play_action(&"reach", 0.12)
	await get_tree().create_timer(seconds, false).timeout
	Sfx.play_at("alarm_button", global_position + Vector3.UP * 1.0, 0.0, 0.0)
	pressed.emit()
	await get_tree().create_timer(0.25, false).timeout
	if _rig != null:
		_rig.stop_action(0.15)


## Ducks and runs for it along [member escape_path] (then frees itself).
func flee() -> void:
	_running = true
	_path_i = 0
	if _rig != null:
		_rig.run_clip = &"flee"
		_rig.walk_clip = &"flee"
		_rig.set_base(&"idle", 0.1)
	if escape_path.is_empty():
		queue_free()


func is_gone() -> bool:
	return is_queued_for_deletion()


func _process(delta: float) -> void:
	_t += delta
	if _rig == null:
		return
	if _fear > 0.0 and not _running:
		(_pivots["Visual"] as Node3D).rotation.z = sin(_t * 21.0) * deg_to_rad(0.7)
	if not _running:
		return
	_hands = move_toward(_hands, 1.0, delta * 3.0)
	_rig.set_upper(&"hands_up", _hands * 0.85)
	if _path_i >= escape_path.size():
		queue_free()
		return
	var to: Vector3 = escape_path[_path_i] - global_position
	to.y = 0.0
	if to.length() < 0.4:
		_path_i += 1
		return
	var v: Vector3 = to.normalized() * run_speed
	global_position += v * delta
	rotation.y = lerp_angle(rotation.y, atan2(-v.x, -v.z), 1.0 - exp(-10.0 * delta))
	_rig.locomote(global_basis.inverse() * v)
