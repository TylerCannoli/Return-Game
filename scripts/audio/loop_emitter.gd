class_name LoopEmitter
extends Node3D
## A positional looping sound (neon buzz, water lapping, train rumble), placed
## by the level generators. World bus, so Surge slows and muffles it.
## With [member motion_gain], the volume follows how fast the emitter moves
## (a train that rumbles only while it travels). See docs/specs/18-sound-design.md.

@export var sound: String = "buzz_neon"
@export var volume_db: float = -12.0
@export var unit_size: float = 2.0
@export var max_distance: float = 0.0
## Volume follows the emitter's speed (world time), silent when still.
@export var motion_gain: bool = false
## Speed (m/s) at which a motion-gained emitter is at full volume.
@export var full_speed: float = 10.0

var _player: AudioStreamPlayer3D
var _last_pos: Vector3
var _level: float = 0.0


func _ready() -> void:
	_player = Sfx.play_loop_3d(sound, self, -60.0 if motion_gain else volume_db, unit_size, max_distance)
	_last_pos = global_position
	set_process(_player != null)


func _process(delta: float) -> void:
	var surge_pitch: float = lerpf(1.0, 0.55, Surge.blend)  # same as Sfx.play_at
	if not motion_gain or delta <= 0.0:
		_player.pitch_scale = surge_pitch
		return
	var speed: float = global_position.distance_to(_last_pos) / delta
	_last_pos = global_position
	_level = lerpf(_level, motion_level(speed, full_speed), 1.0 - exp(-delta * 4.0))
	_player.volume_db = volume_db + linear_to_db(maxf(_level, 0.001))
	_player.pitch_scale = surge_pitch * lerpf(0.85, 1.05, _level)


## 0..1 loudness for a speed (m/s).
static func motion_level(speed: float, full: float) -> float:
	return clampf(speed / maxf(full, 0.01), 0.0, 1.0)
