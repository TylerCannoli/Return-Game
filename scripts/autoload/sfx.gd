extends Node
## SFX playback with Surge-aware buses. See docs/specs/18-sound-design.md.
## Every WAV in [constant SFX_DIR] is discovered at startup. Numbered files
## (`name_1.wav` .. `name_N.wav`) are variants of `name`; play(name) picks one
## at random, never the same one twice in a row.
## Buses (created at runtime): World (pitch + low-pass with Surge), Player
## (crisp), Music and Ambience (low-pass with Surge).

const SFX_DIR: String = "res://assets/audio/sfx"
const POOL_SIZE: int = 16
const WORLD_BUS: StringName = &"World"
const PLAYER_BUS: StringName = &"Player"
const MUSIC_BUS: StringName = &"Music"
const AMBIENCE_BUS: StringName = &"Ambience"
const BUSES: Array[StringName] = [WORLD_BUS, PLAYER_BUS, MUSIC_BUS, AMBIENCE_BUS]
## A sound that isn't on disk yet plays this older one instead (placeholder era).
## Remove entries once the real files exist.
const FALLBACKS: Dictionary = {
	"mag_out": "reload",
	"headshot": "hit",
	"dash": "surge_out",
	"door": "reload",
	"swing_creak": "hit",
}
## Beds are big: loaded on first use, never preloaded.
const LAZY_PREFIXES: Array[String] = ["amb_"]
const SURGE_LOOP_DB: float = -6.0

var _files: Dictionary = {}  # name -> Array[String] (resource paths of its variants)
var _streams: Dictionary = {}  # path -> AudioStream (cache)
var _last_variant: Dictionary = {}  # name -> index played last
var _pool: Array[AudioStreamPlayer] = []
var _pool_next: int = 0
var _lowpass: AudioEffectLowPassFilter
var _music_lowpass: AudioEffectLowPassFilter
var _ambience_lowpass: AudioEffectLowPassFilter
var _active_3d: Array[AudioStreamPlayer3D] = []
var _surge_loop: AudioStreamPlayer
var _surge_loop_on: bool = false
## Headless runs (tests, validation) have no audible output: skip playback so
## the engine isn't left holding playbacks at quit.
var _headless: bool = DisplayServer.get_name() == "headless"


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_files = group_variants(_list_dir(SFX_DIR), SFX_DIR)
	if not _headless:
		for sound: String in _files:
			if not _is_lazy(sound):
				for path: String in _files[sound]:
					_stream_at(path)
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
	for bus_name: StringName in BUSES:
		var idx: int = AudioServer.get_bus_index(bus_name)
		if idx != -1:
			AudioServer.remove_bus(idx)
	_lowpass = null
	_music_lowpass = null
	_ambience_lowpass = null


func _process(_delta: float) -> void:
	if _lowpass == null:
		return
	# Muffle the world (and the music/beds) as Surge deepens.
	var b: float = Surge.blend
	_lowpass.cutoff_hz = lerpf(20000.0, 900.0, b)
	_music_lowpass.cutoff_hz = lerpf(20000.0, 1400.0, b)
	_ambience_lowpass.cutoff_hz = lerpf(20000.0, 1000.0, b)
	_update_surge_loop()


# --- Discovery and variants ------------------------------------------------------

## Groups file names (as DirAccess lists them: `x.wav`, or `x.wav.import` /
## `x.wav.remap` in exported builds) into name -> sorted variant paths.
## `name_1..N` become variants of `name`; when numbered variants exist, a plain
## `name.wav` is ignored (it's the older single-file placeholder).
static func group_variants(file_names: PackedStringArray, dir: String = SFX_DIR) -> Dictionary:
	var plain: Dictionary = {}  # name -> path
	var numbered: Dictionary = {}  # name -> {index: path}
	for f: String in file_names:
		var file: String = f
		for suffix: String in [".import", ".remap"]:
			if file.ends_with(suffix):
				file = file.trim_suffix(suffix)
		if not file.to_lower().ends_with(".wav"):
			continue
		var base: String = file.get_basename()
		var path: String = dir.path_join(file)
		var cut: int = base.rfind("_")
		if cut > 0 and base.substr(cut + 1).is_valid_int():
			var n: String = base.substr(0, cut)
			if not numbered.has(n):
				numbered[n] = {}
			(numbered[n] as Dictionary)[base.substr(cut + 1).to_int()] = path
		else:
			plain[base] = path
	var out: Dictionary = {}
	for n: String in plain:
		out[n] = [plain[n]]
	for n: String in numbered:
		var by_index: Dictionary = numbered[n]
		var keys: Array = by_index.keys()
		keys.sort()
		var paths: Array = []
		for k: Variant in keys:
			if not paths.has(by_index[k]):
				paths.append(by_index[k])
		out[n] = paths
	return out


## Random variant index in [0, count) that differs from [param last] when
## possible. [param roll] is uniform in [0, 1).
static func pick_index(count: int, last: int, roll: float) -> int:
	if count <= 1:
		return 0
	if last < 0 or last >= count:
		return clampi(int(roll * count), 0, count - 1)
	var i: int = clampi(int(roll * (count - 1)), 0, count - 2)
	return i + 1 if i >= last else i


## Variant paths per discovered sound (read-only view; for tests/tools).
func sound_files() -> Dictionary:
	return _files


## True if the sound (or its fallback) exists on disk.
func has_sound(sound: String) -> bool:
	return resolve_name(sound) != ""


## The name that will actually play: the sound itself, its fallback, or "".
func resolve_name(sound: String) -> String:
	if _files.has(sound):
		return sound
	var fb: String = FALLBACKS.get(sound, "")
	if fb != "" and _files.has(fb):
		return fb
	return ""


## A stream for [param sound], choosing a fresh variant. Null if missing.
func pick(sound: String) -> AudioStream:
	var n: String = resolve_name(sound)
	if n == "":
		return null
	var paths: Array = _files[n]
	var i: int = pick_index(paths.size(), _last_variant.get(n, -1), randf())
	_last_variant[n] = i
	return _stream_at(paths[i])


# --- One-shots ---------------------------------------------------------------------

## Non-positional sound on the Player bus (unaffected by Surge).
func play(sound: String, volume_db: float = 0.0, pitch_variation: float = 0.05) -> void:
	if _headless:
		return
	var stream: AudioStream = pick(sound)
	if stream == null:
		return
	var p: AudioStreamPlayer = _pool[_pool_next]
	_pool_next = (_pool_next + 1) % POOL_SIZE
	p.stream = stream
	p.volume_db = volume_db
	p.pitch_scale = 1.0 + randf_range(-pitch_variation, pitch_variation)
	p.play()


## Positional sound on the World bus (slowed + muffled by Surge).
func play_at(sound: String, position: Vector3, volume_db: float = 0.0, pitch_variation: float = 0.08,
		unit_size: float = 6.0) -> void:
	if _headless:
		return
	var stream: AudioStream = pick(sound)
	if stream == null:
		return
	# Parented to this autoload (not the scene) so playing sounds are stopped
	# cleanly on quit/reload instead of being freed mid-playback.
	var p: AudioStreamPlayer3D = AudioStreamPlayer3D.new()
	p.stream = stream
	p.bus = WORLD_BUS
	p.volume_db = volume_db
	p.unit_size = unit_size
	p.pitch_scale = lerpf(1.0, 0.55, Surge.blend) * (1.0 + randf_range(-pitch_variation, pitch_variation))
	add_child(p)
	p.global_position = position
	p.finished.connect(p.queue_free)
	_active_3d.append(p)
	p.tree_exiting.connect(func() -> void:
		p.stop()
		_active_3d.erase(p))
	p.play()


# --- Loops -------------------------------------------------------------------------

## A looping copy of [param stream] (WAV: forward loop over the whole file; OGG/MP3: loop on).
static func make_loop_stream(stream: AudioStream) -> AudioStream:
	if stream is AudioStreamWAV:
		var w: AudioStreamWAV = (stream as AudioStreamWAV).duplicate()
		w.loop_mode = AudioStreamWAV.LOOP_FORWARD
		w.loop_begin = 0
		w.loop_end = int(w.get_length() * w.mix_rate)
		return w
	if stream is AudioStreamOggVorbis:
		var o: AudioStreamOggVorbis = (stream as AudioStreamOggVorbis).duplicate()
		o.loop = true
		return o
	if stream is AudioStreamMP3:
		var m: AudioStreamMP3 = (stream as AudioStreamMP3).duplicate()
		m.loop = true
		return m
	return stream


## A looping stream for a discovered sound (first variant), or null if missing.
func loop_stream(sound: String) -> AudioStream:
	var n: String = resolve_name(sound)
	if n == "":
		return null
	return make_loop_stream(_stream_at((_files[n] as Array)[0]))


## Starts a non-positional loop. The player is a child of [param parent] (this
## autoload when null) and is returned so the caller can change pitch/volume or
## stop it. Returns null if the sound is missing. Not started in headless runs.
func play_loop(sound: String, bus: StringName = PLAYER_BUS, volume_db: float = 0.0,
		parent: Node = null) -> AudioStreamPlayer:
	var stream: AudioStream = loop_stream(sound)
	if stream == null:
		return null
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.stream = stream
	p.bus = bus
	p.volume_db = volume_db
	p.tree_exiting.connect(p.stop)
	(parent if parent != null else self).add_child(p)
	if not _headless:
		p.play()
	return p


## Starts a positional loop under [param parent] (moves with it). World bus by default.
func play_loop_3d(sound: String, parent: Node3D, volume_db: float = 0.0, unit_size: float = 6.0,
		max_distance: float = 0.0, bus: StringName = WORLD_BUS) -> AudioStreamPlayer3D:
	var stream: AudioStream = loop_stream(sound)
	if stream == null or parent == null:
		return null
	var p: AudioStreamPlayer3D = AudioStreamPlayer3D.new()
	p.stream = stream
	p.bus = bus
	p.volume_db = volume_db
	p.unit_size = unit_size
	p.max_distance = max_distance
	p.tree_exiting.connect(p.stop)
	parent.add_child(p)
	if not _headless:
		p.play()
	return p


## Stops a loop started by play_loop/play_loop_3d (fading over [param fade]
## real seconds) and frees it. Safe on null/freed players.
func stop_loop(player: Node, fade: float = 0.0) -> void:
	if player == null or not is_instance_valid(player):
		return
	if fade <= 0.0 or _headless:
		player.call(&"stop")
		player.queue_free()
		return
	var tw: Tween = create_tween().set_ignore_time_scale(true)
	tw.tween_property(player, "volume_db", -60.0, fade)
	tw.tween_callback(func() -> void:
		if is_instance_valid(player):
			player.call(&"stop")
			player.queue_free())


## True while the Surge heartbeat loop should be audible.
func surge_loop_wanted() -> bool:
	return Surge.is_active()


func _update_surge_loop() -> void:
	var want: bool = surge_loop_wanted()
	if want == _surge_loop_on:
		return
	_surge_loop_on = want
	if want:
		if _surge_loop != null and is_instance_valid(_surge_loop):
			stop_loop(_surge_loop)
		_surge_loop = play_loop("surge_loop", PLAYER_BUS, -40.0)
		if _surge_loop != null and not _headless:
			create_tween().set_ignore_time_scale(true).tween_property(_surge_loop, "volume_db", SURGE_LOOP_DB, 0.25)
	else:
		stop_loop(_surge_loop, 0.6)
		_surge_loop = null


# --- Internals -------------------------------------------------------------------------

static func _list_dir(dir: String) -> PackedStringArray:
	var out: PackedStringArray = []
	var d: DirAccess = DirAccess.open(dir)
	if d == null:
		return out
	d.list_dir_begin()
	var f: String = d.get_next()
	while f != "":
		if not d.current_is_dir():
			out.append(f)
		f = d.get_next()
	d.list_dir_end()
	return out


func _is_lazy(sound: String) -> bool:
	for prefix: String in LAZY_PREFIXES:
		if sound.begins_with(prefix):
			return true
	return false


func _stream_at(path: String) -> AudioStream:
	if _streams.has(path):
		return _streams[path]
	var s: AudioStream = null
	if ResourceLoader.exists(path):
		s = load(path) as AudioStream
	_streams[path] = s
	return s


func _setup_buses() -> void:
	for bus_name: StringName in BUSES:
		if AudioServer.get_bus_index(bus_name) == -1:
			AudioServer.add_bus()
			var idx: int = AudioServer.bus_count - 1
			AudioServer.set_bus_name(idx, bus_name)
			AudioServer.set_bus_send(idx, &"Master")
	_lowpass = _add_lowpass(WORLD_BUS)
	_music_lowpass = _add_lowpass(MUSIC_BUS)
	_ambience_lowpass = _add_lowpass(AMBIENCE_BUS)


func _add_lowpass(bus_name: StringName) -> AudioEffectLowPassFilter:
	var lp: AudioEffectLowPassFilter = AudioEffectLowPassFilter.new()
	lp.cutoff_hz = 20000.0
	AudioServer.add_bus_effect(AudioServer.get_bus_index(bus_name), lp)
	return lp
