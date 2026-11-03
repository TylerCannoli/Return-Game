class_name ClubController
extends Node3D
## Runs the PRISM nightclub: music loop, the `beat` shader global, strobe,
## laser fans, speaker pulses and the mirror ball. Everything runs on world
## time, so Surge freezes the club; the music pitch follows Engine.time_scale
## and becomes a slow, muffled throb. See docs/specs/08-district.md.

## The club track (music/prism_club.ogg: 124 BPM, beat 1 at t = 0); club_loop.wav if missing.
const MUSIC_SLOT: String = "prism_club"
const FALLBACK_SOUND: String = "club_loop"

@export var bpm: float = 124.0
@export var strobe_every_beats: int = 4
@export var strobe_flash_beats: float = 0.08
@export var strobe_energy: float = 9.0
@export var laser_sweep_deg: float = 28.0
@export var music_volume_db: float = -4.0

var beat: float = 0.0
var _t: float = 0.0
var _music: AudioStreamPlayer3D

@onready var _strobe: OmniLight3D = $Strobe
@onready var _lasers: Node3D = $Lasers
@onready var _pulse: Node3D = $Pulse
@onready var _ball: Node3D = $MirrorBall


func _ready() -> void:
	_music = AudioStreamPlayer3D.new()
	_music.stream = club_stream()
	_music.bus = &"World"
	_music.volume_db = music_volume_db
	_music.unit_size = 14.0
	_music.max_distance = 70.0
	add_child(_music)
	_music.position = Vector3(0, 3, -6)
	# No audible output in headless runs; playing there only leaves the engine
	# holding the playback at quit (a shutdown-only leak warning).
	if DisplayServer.get_name() != "headless" and _music.stream != null:
		_music.play()


## The looping club track, or null if neither file exists.
static func club_stream() -> AudioStream:
	if Music.has_slot(MUSIC_SLOT):
		return Sfx.make_loop_stream(load(Music.slot_path(MUSIC_SLOT)) as AudioStream)
	return Sfx.loop_stream(FALLBACK_SOUND)


func _process(delta: float) -> void:
	_t += delta
	beat = _t * bpm / 60.0
	RenderingServer.global_shader_parameter_set(&"beat", beat)
	_music.pitch_scale = clampf(Engine.time_scale, 0.05, 4.0)

	var phase: float = fposmod(beat, float(strobe_every_beats))
	_strobe.light_energy = strobe_energy if phase < strobe_flash_beats else 0.0

	var pulse: float = pow(1.0 - fposmod(beat, 1.0), 4.0)
	for child: Node in _pulse.get_children():
		(child as Node3D).scale = Vector3.ONE * (1.0 + 0.18 * pulse)

	var i: int = 0
	for fan: Node in _lasers.get_children():
		var f: Node3D = fan as Node3D
		var dir: float = 1.0 if i % 2 == 0 else -1.0
		f.rotation.y = deg_to_rad(laser_sweep_deg) * sin(_t * 0.9 + i * 1.7) * dir
		f.rotation.x = deg_to_rad(38.0 + 10.0 * sin(_t * 0.55 + i))  # beams aim +Z and down
		i += 1

	_ball.rotation.y += delta * 0.6
