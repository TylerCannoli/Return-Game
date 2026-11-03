class_name SpeakerMusic
extends Node3D
## Club music out of street speakers (spec 22): the prism_club track (club_loop if
## missing) as a positional loop on the World bus; pitch follows Engine.time_scale like
## the PRISM club. Publishes the `beat` shader global and pulses its children (speaker
## props) on the beat. [method stop] cuts it (the record stops when it kicks off).

@export var volume_db: float = -2.0
@export var unit_size: float = 10.0
@export var max_distance: float = 60.0
@export var bpm: float = 124.0
@export var pulse_amount: float = 0.06

var beat: float = 0.0
var _t: float = 0.0
var _player: AudioStreamPlayer3D
var _stopped: bool = false


func _ready() -> void:
	add_to_group("dynamic")
	_player = AudioStreamPlayer3D.new()
	_player.stream = ClubController.club_stream()
	_player.bus = &"World"
	_player.volume_db = volume_db
	_player.unit_size = unit_size
	_player.max_distance = max_distance
	add_child(_player)
	if DisplayServer.get_name() != "headless" and _player.stream != null:
		_player.play()


func stop() -> void:
	if _stopped:
		return
	_stopped = true
	if _player.playing:
		var tw: Tween = create_tween()
		tw.tween_property(_player, "pitch_scale", 0.2, 0.6)
		tw.parallel().tween_property(_player, "volume_db", -50.0, 0.8)
		tw.tween_callback(_player.stop)


func is_playing() -> bool:
	return not _stopped


func _process(delta: float) -> void:
	if _stopped:
		return
	_t += delta
	beat = _t * bpm / 60.0
	_player.pitch_scale = clampf(Engine.time_scale, 0.05, 4.0)
	var pulse: float = pow(1.0 - fposmod(beat, 1.0), 4.0)
	for c: Node in get_children():
		if c is Node3D and c != _player:
			(c as Node3D).scale = Vector3.ONE * (1.0 + pulse_amount * pulse)
