class_name ClubSound
extends Node
## The sky bridge / PRISM / roof sound (spec 23c). The club's track (prism_club, 124 BPM)
## plays from one player on a private "ClubMusic" bus (sent to Music, so Surge's music
## low-pass still applies), and is mixed by where Rhett is: muffled through the glass on
## the bridge (louder as he nears the sky door), full in the club, dull behind the walls
## of the back of house and the stairwell, faint under the wind on the roof. Its pitch
## follows Engine.time_scale like the old club's speakers (Surge turns it into a throb).
## Wind is a procedural loop (no asset): strong on the bridge and the roof, gone inside.
## [method song_beat] gives the beat the music is actually at (ClubBeat locks to it).

const SLOT: String = "prism_club"
const BPM: float = 124.0
const BUS: StringName = &"ClubMusic"
const WIND_SECONDS: float = 6.0
const WIND_RATE: int = 22050

## Where Rhett is, for the mix (see [method area_of]).
enum Area { BRIDGE, CLUB, BACK, STAIRS, ROOF, AIR }

## Per area: [music dB, low-pass Hz, wind dB].
const MIX: Dictionary = {
	Area.BRIDGE: [-16.0, 420.0, -13.0],
	Area.CLUB: [-1.0, 20000.0, -60.0],
	Area.BACK: [-9.0, 1100.0, -60.0],
	Area.STAIRS: [-13.0, 650.0, -40.0],
	Area.ROOF: [-21.0, 380.0, -9.0],
	Area.AIR: [-40.0, 300.0, -6.0],
}

## Set by the story when the leap starts: the music falls away under the rotor.
var leaping: bool = false
var area: Area = Area.BRIDGE
var _music: AudioStreamPlayer
var _wind: AudioStreamPlayer
var _lowpass: AudioEffectLowPassFilter
var _db: float = -40.0
var _wind_db: float = -60.0
var _headless: bool = DisplayServer.get_name() == "headless"
var _last_usec: int = 0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_setup_bus()
	_music = AudioStreamPlayer.new()
	_music.bus = BUS
	_music.volume_db = -40.0
	if Music.has_slot(SLOT):
		_music.stream = Sfx.make_loop_stream(load(Music.slot_path(SLOT)) as AudioStream)
	add_child(_music)
	_wind = AudioStreamPlayer.new()
	_wind.bus = &"Ambience"
	_wind.volume_db = -60.0
	add_child(_wind)
	if not _headless:
		_wind.stream = wind_stream(WIND_SECONDS, WIND_RATE, 23)
		if _music.stream != null:
			_music.play()
		_wind.play()


func _setup_bus() -> void:
	var idx: int = AudioServer.get_bus_index(BUS)
	if idx == -1:
		AudioServer.add_bus()
		idx = AudioServer.bus_count - 1
		AudioServer.set_bus_name(idx, BUS)
		AudioServer.set_bus_send(idx, &"Music")
		AudioServer.add_bus_effect(idx, AudioEffectLowPassFilter.new())
	_lowpass = AudioServer.get_bus_effect(idx, 0) as AudioEffectLowPassFilter


## The beat the music is at (beat 1 at t = 0), or -1 when nothing is playing.
func song_beat() -> float:
	if _music == null or not _music.playing:
		return -1.0
	var t: float = _music.get_playback_position() + AudioServer.get_time_since_last_mix() \
		- AudioServer.get_output_latency()
	return maxf(t, 0.0) * BPM / 60.0


## Which mix applies at [param p] (world position of the player's feet).
static func area_of(p: Vector3) -> Area:
	if p.y > 126.5:
		return Area.ROOF if p.x < 96.5 else Area.AIR
	if p.x < 36.0:
		return Area.BRIDGE
	if p.x > 88.4:
		return Area.STAIRS
	if p.y < 117.0 and p.z < -20.2:
		return Area.BACK
	return Area.CLUB


func _process(_delta: float) -> void:
	var now: int = Time.get_ticks_usec()
	var dt: float = minf((now - _last_usec) / 1_000_000.0, 0.1) if _last_usec > 0 else 0.0
	_last_usec = now
	var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	if player != null:
		area = area_of(player.global_position)
	var mix: Array = MIX[Area.AIR if leaping else area]
	var target_db: float = mix[0]
	if area == Area.BRIDGE and player != null and not leaping:
		# Louder as Rhett nears the sky door (x 36), barely there at the hotel end.
		target_db += lerpf(-14.0, 0.0, clampf((player.global_position.x + 38.0) / 74.0, 0.0, 1.0))
	_db = move_toward(_db, target_db, dt * 30.0)
	_wind_db = move_toward(_wind_db, mix[2], dt * 30.0)
	_music.volume_db = _db
	_wind.volume_db = _wind_db
	_music.pitch_scale = clampf(Engine.time_scale, 0.05, 4.0)
	if _lowpass != null:
		var hz: float = mix[1]
		_lowpass.cutoff_hz = exp(lerpf(log(_lowpass.cutoff_hz), log(hz), clampf(dt * 4.0, 0.0, 1.0)))


func _exit_tree() -> void:
	if _lowpass != null:
		_lowpass.cutoff_hz = 20000.0


## A seamless wind loop: low rumble plus a whistling band, gusting with slow swells that
## complete whole cycles over the loop. 16-bit mono.
static func wind_stream(seconds: float, rate: int, seed_value: int) -> AudioStreamWAV:
	var s: PackedFloat32Array = wind_samples(int(seconds * rate), rate, seed_value)
	var bytes: PackedByteArray = PackedByteArray()
	bytes.resize(s.size() * 2)
	for i: int in s.size():
		bytes.encode_s16(i * 2, int(clampf(s[i], -1.0, 1.0) * 32000.0))
	var w: AudioStreamWAV = AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = rate
	w.stereo = false
	w.data = bytes
	w.loop_mode = AudioStreamWAV.LOOP_FORWARD
	w.loop_begin = 0
	w.loop_end = s.size()
	return w


static func wind_samples(n: int, rate: int, seed_value: int) -> PackedFloat32Array:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = seed_value
	var out: PackedFloat32Array = PackedFloat32Array()
	var fade: int = int(rate * 0.4)
	out.resize(n + fade)
	var lo: float = 0.0
	var lo2: float = 0.0
	var bp_a: float = 0.0
	var bp_b: float = 0.0
	var total: int = n + fade
	for i: int in total:
		var w: float = rng.randf_range(-1.0, 1.0)
		lo += (w - lo) * 0.035
		lo2 += (lo - lo2) * 0.08
		var t: float = float(i % n) / float(n)
		# Two slow swells (whole cycles per loop) and a whistle band whose centre drifts.
		var gust: float = 0.55 + 0.3 * sin(TAU * 2.0 * t) + 0.15 * sin(TAU * 5.0 * t + 1.3)
		var f: float = (650.0 + 350.0 * sin(TAU * 3.0 * t)) / float(rate)
		var k: float = 2.0 * sin(PI * f)
		bp_b += k * bp_a
		bp_a += k * (w - bp_b - 0.08 * bp_a)
		out[i] = (lo2 * 3.2 + bp_a * 0.05 * gust) * gust
	# Crossfade the tail over the head so the loop has no seam.
	for i: int in fade:
		var a: float = float(i) / float(fade)
		out[i] = out[i] * a + out[n + i] * (1.0 - a)
	out.resize(n)
	var peak: float = 0.001
	for v: float in out:
		peak = maxf(peak, absf(v))
	for i: int in n:
		out[i] = out[i] / peak * 0.7
	return out
