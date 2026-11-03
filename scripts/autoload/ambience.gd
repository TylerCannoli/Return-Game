extends Node
## Ambience autoload: one looping bed at a time (`assets/audio/sfx/amb_*.wav`),
## crossfaded. See docs/specs/18-sound-design.md.
## The bed is the highest-priority active zone's (AreaZone.ambience), else the
## scene default (Main.ambience_bed / StoryScript.ambience()). Plays on the
## Ambience bus (Sfx low-passes it with Surge.blend) and pitches down slightly
## with Surge. Real time. Headless runs track state without playing.

const BUS: StringName = &"Ambience"
const SILENT_DB: float = -60.0
const SURGE_PITCH: float = 0.85
## Zone bed meaning "no bed here" (e.g. inside the club, where its music plays).
const NONE: String = "none"

## Overall bed level (dB).
@export var volume_db: float = -8.0

## The bed currently playing or fading in ("" = silence).
var current: String = ""
var default_bed: String = ""

var _player: AudioStreamPlayer
var _zones: Array[Dictionary] = []  # {id, bed, priority, order}
var _order: int = 0
var _headless: bool = DisplayServer.get_name() == "headless"


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS


func _exit_tree() -> void:
	if _player != null and is_instance_valid(_player):
		_player.stop()


func _process(_delta: float) -> void:
	var pitch: float = lerpf(1.0, SURGE_PITCH, Surge.blend)
	for c: Node in get_children():
		(c as AudioStreamPlayer).pitch_scale = pitch


## Crossfades straight to [param bed] ("" = silence) over [param fade] real seconds.
## Zones and the default still apply on their next change; most callers want
## set_default() instead.
func set_bed(bed: String, fade: float = 2.0) -> void:
	if bed == NONE:
		bed = ""
	if bed == current:
		return
	current = bed
	Sfx.stop_loop(_player, fade)
	_player = null
	if bed == "":
		return
	_player = Sfx.play_loop(bed, BUS, SILENT_DB if fade > 0.0 else volume_db, self)
	if _player != null and fade > 0.0 and not _headless:
		create_tween().set_ignore_time_scale(true).tween_property(_player, "volume_db", volume_db, fade)
	elif _player != null:
		_player.volume_db = volume_db


## The scene's bed when no zone applies. Clears zones left over from a previous scene.
func set_default(bed: String, fade: float = 2.0) -> void:
	default_bed = "" if bed == NONE else bed
	_zones = _zones.filter(func(z: Dictionary) -> bool: return is_instance_id_valid(z["id"]))
	set_bed(target_bed(), fade)


## A zone (by instance id) became active. Higher [param priority] wins; ties go to the latest.
func push_zone(id: int, bed: String, priority: float = 0.0, fade: float = 2.0) -> void:
	pop_zone(id, -1.0)
	_order += 1
	_zones.append({"id": id, "bed": bed, "priority": priority, "order": _order})
	set_bed(target_bed(), fade)


## A zone stopped applying. [param fade] < 0 = don't re-evaluate.
func pop_zone(id: int, fade: float = 2.0) -> void:
	for i: int in range(_zones.size() - 1, -1, -1):
		if _zones[i]["id"] == id:
			_zones.remove_at(i)
	if fade >= 0.0:
		set_bed(target_bed(), fade)


## What should be playing now: the best active zone's bed, else the default.
func target_bed() -> String:
	var best: Dictionary = {}
	for z: Dictionary in _zones:
		if best.is_empty() or z["priority"] > best["priority"] \
				or (z["priority"] == best["priority"] and z["order"] > best["order"]):
			best = z
	if best.is_empty():
		return default_bed
	return "" if best["bed"] == NONE else best["bed"]


func zone_count() -> int:
	return _zones.size()
