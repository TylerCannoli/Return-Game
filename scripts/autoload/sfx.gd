extends Node
## Placeholder SFX playback with Surge-aware World/Player buses.
## See docs/specs/07-placeholder-audio.md.

const SOUND_NAMES: Array[String] = [
	"pistol", "reload", "dry_fire", "hit", "kill", "enemy_shot",
	"telegraph", "hurt", "surge_in", "surge_out", "spawn", "clear",
	"crash", "thump", "ringing", "rev", "armor_hit", "armor_break",
]
const POOL_SIZE: int = 12
const WORLD_BUS: StringName = &"World"
const PLAYER_BUS: StringName = &"Player"

var _streams: Dictionary = {}  # name -> AudioStream
var _pool: Array[AudioStreamPlayer] = []
var _pool_next: int = 0
var _lowpass: AudioEffectLowPassFilter
var _active_3d: Array[AudioStreamPlayer3D] = []
## Headless runs (tests, validation) have no audible output: skip playback so
## the engine isn't left holding playbacks at quit.
var _headless: bool = DisplayServer.get_name() == "headless"


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for sound: String in SOUND_NAMES:
		var path: String = "res://assets/audio/sfx/%s.wav" % sound
		if ResourceLoader.exists(path):
			_streams[sound] = load(path)
	_setup_buses()
	for i: int in POOL_SIZE:
		var p: AudioStreamPlayer = AudioStreamPlayer.new()
		p.bus = PLAYER_BUS
		p.tree_exiting.connect(p.stop)  # release playback before freeing (no leak on quit)
		add_child(p)
		_pool.append(p)
	Surge.surge_started.connect(func() -> void: play("surge_in", -2.0, 0.0))
	Surge.surge_ended.connect(func() -> void: play("surge_out", -4.0, 0.0))
	GameEvents.encounter_cleared.connect(func() -> void: play("clear", -2.0, 0.0))


func _exit_tree() -> void:
	for p: AudioStreamPlayer3D in _active_3d:
		if is_instance_valid(p):
			p.stop()
	_active_3d.clear()
	for p: AudioStreamPlayer in _pool:
		p.stop()
	# Release runtime buses/effects so nothing is held by the AudioServer at exit.
	for bus_name: StringName in [WORLD_BUS, PLAYER_BUS]:
		var idx: int = AudioServer.get_bus_index(bus_name)
		if idx != -1:
			AudioServer.remove_bus(idx)
	_lowpass = null


func _process(_delta: float) -> void:
	if _lowpass == null:
		return
	# Muffle the world as Surge deepens.
	_lowpass.cutoff_hz = lerpf(20000.0, 900.0, Surge.blend)


## Non-positional sound on the Player bus (unaffected by Surge).
func play(sound: String, volume_db: float = 0.0, pitch_variation: float = 0.05) -> void:
	if not _streams.has(sound) or _headless:
		return
	var p: AudioStreamPlayer = _pool[_pool_next]
	_pool_next = (_pool_next + 1) % POOL_SIZE
	p.stream = _streams[sound]
	p.volume_db = volume_db
	p.pitch_scale = 1.0 + randf_range(-pitch_variation, pitch_variation)
	p.play()


## Positional sound on the World bus (slowed + muffled by Surge).
func play_at(sound: String, position: Vector3, volume_db: float = 0.0, pitch_variation: float = 0.08) -> void:
	if not _streams.has(sound) or _headless:
		return
	# Parented to this autoload (not the scene) so playing sounds are stopped
	# cleanly on quit/reload instead of being freed mid-playback.
	var p: AudioStreamPlayer3D = AudioStreamPlayer3D.new()
	p.stream = _streams[sound]
	p.bus = WORLD_BUS
	p.volume_db = volume_db
	p.unit_size = 6.0
	p.pitch_scale = lerpf(1.0, 0.55, Surge.blend) * (1.0 + randf_range(-pitch_variation, pitch_variation))
	add_child(p)
	p.global_position = position
	p.finished.connect(p.queue_free)
	_active_3d.append(p)
	p.tree_exiting.connect(func() -> void:
		p.stop()
		_active_3d.erase(p))
	p.play()


func _setup_buses() -> void:
	for bus_name: StringName in [WORLD_BUS, PLAYER_BUS]:
		if AudioServer.get_bus_index(bus_name) == -1:
			AudioServer.add_bus()
			var idx: int = AudioServer.bus_count - 1
			AudioServer.set_bus_name(idx, bus_name)
			AudioServer.set_bus_send(idx, &"Master")
	_lowpass = AudioEffectLowPassFilter.new()
	_lowpass.cutoff_hz = 20000.0
	AudioServer.add_bus_effect(AudioServer.get_bus_index(WORLD_BUS), _lowpass)
