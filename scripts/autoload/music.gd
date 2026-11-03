extends Node
## Music autoload: one track per slot (`assets/audio/music/<slot>.ogg`), crossfades,
## and explore/combat layering. See docs/specs/18-sound-design.md.
## A missing file is skipped silently (the old track still fades out), so the
## game runs before the tracks exist. Real time; plays on the Music bus, which
## Sfx low-passes with Surge.blend. Playback is skipped in headless runs, but the
## state (slots, combat mix) is tracked the same way so tests can check it.

const MUSIC_DIR: String = "res://assets/audio/music"
const BUS: StringName = &"Music"
const SILENT_DB: float = -60.0
## Seconds after the last encounter_cleared before the combat layer fades out.
const COMBAT_HOLD: float = 2.0
## Seconds for the combat layer to fade in / out.
const COMBAT_FADE_IN: float = 1.2
const COMBAT_FADE_OUT: float = 3.0

## Overall music level (dB).
@export var volume_db: float = -6.0

## Slot requested by the last play()/play_layered() ("" when stopped).
var current_slot: String = ""
## Combat slot of the current layered pair ("" when not layered).
var combat_slot: String = ""
## 0 = explore layer only, 1 = combat layer only (equal-power crossfade).
var combat_mix: float = 0.0

var _main: AudioStreamPlayer
var _combat: AudioStreamPlayer
var _applied_mix: float = 0.0
var _active_encounters: int = 0
var _combat_off_at_usec: int = -1
var _last_usec: int = 0
var _headless: bool = DisplayServer.get_name() == "headless"


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_last_usec = Time.get_ticks_usec()
	GameEvents.encounter_started.connect(_on_encounter_started)
	GameEvents.encounter_cleared.connect(_on_encounter_cleared)


func _exit_tree() -> void:
	for p: AudioStreamPlayer in [_main, _combat]:
		if p != null and is_instance_valid(p):
			p.stop()


func _process(_delta: float) -> void:
	var now: int = Time.get_ticks_usec()
	var real_delta: float = minf((now - _last_usec) / 1_000_000.0, 0.1)
	_last_usec = now
	advance(real_delta, now)
	_tick_song()


## Steps the combat crossfade by [param real_delta] seconds at time [param now_usec].
## Called from _process; tests call it directly.
func advance(real_delta: float, now_usec: int) -> void:
	if _combat_off_at_usec > 0 and now_usec >= _combat_off_at_usec:
		_combat_off_at_usec = -1
	var target: float = combat_target()
	var rate: float = 1.0 / (COMBAT_FADE_IN if target > combat_mix else COMBAT_FADE_OUT)
	combat_mix = move_toward(combat_mix, target, rate * real_delta)
	_apply_mix()


## 1 while an encounter is running (or within COMBAT_HOLD of its end), else 0.
func combat_target() -> float:
	if combat_slot == "":
		return 0.0
	return 1.0 if _active_encounters > 0 or _combat_off_at_usec > 0 else 0.0


func is_combat() -> bool:
	return combat_target() > 0.5


static func slot_path(slot: String) -> String:
	return MUSIC_DIR.path_join("%s.ogg" % slot)


static func has_slot(slot: String) -> bool:
	return slot != "" and ResourceLoader.exists(slot_path(slot))


## Plays one track, crossfading from whatever is playing over [param fade] real
## seconds. Playing the slot that is already on is a no-op. Missing file: the
## old music fades out and nothing replaces it.
func play(slot: String, fade: float = 2.0) -> void:
	_song_start_usec = -1
	_reset_combat()
	if slot == current_slot and combat_slot == "" and _main != null:
		return
	_fade_out(_combat, fade)
	_combat = null
	combat_slot = ""
	_fade_out(_main, fade)
	_main = _start(slot, fade, 0.0)
	current_slot = slot


## Plays an explore/combat pair in sync. The combat layer is silent until
## GameEvents.encounter_started and fades back out after encounter_cleared.
## Calling it again with the same pair keeps the tracks going (death restart)
## and drops back to the explore layer.
func play_layered(explore_slot: String, combat_slot_name: String, fade: float = 2.0) -> void:
	_song_start_usec = -1
	_reset_combat()
	var was_mixed: bool = combat_mix > 0.0
	combat_mix = 0.0
	if explore_slot == current_slot and combat_slot_name == combat_slot and _main != null:
		if was_mixed:
			_applied_mix = -1.0
			_apply_mix()
		return
	_fade_out(_main, fade)
	_fade_out(_combat, fade)
	_main = _start(explore_slot, fade, 0.0)
	_combat = _start(combat_slot_name, 0.0, SILENT_DB)
	_applied_mix = 0.0
	current_slot = explore_slot
	combat_slot = combat_slot_name


## Fades the music out over [param fade] real seconds.
func stop(fade: float = 1.5) -> void:
	_song_start_usec = -1
	_reset_combat()
	combat_mix = 0.0
	_fade_out(_main, fade)
	_fade_out(_combat, fade)
	_main = null
	_combat = null
	current_slot = ""
	combat_slot = ""


## True if a track is actually loaded for the current slot (false when its file is missing).
func has_track() -> bool:
	return _main != null and _main.stream != null


func _on_encounter_started() -> void:
	_active_encounters += 1
	_combat_off_at_usec = -1


func _on_encounter_cleared() -> void:
	_active_encounters = maxi(_active_encounters - 1, 0)
	if _active_encounters == 0:
		_combat_off_at_usec = Time.get_ticks_usec() + int(COMBAT_HOLD * 1_000_000.0)


func _reset_combat() -> void:
	_active_encounters = 0
	_combat_off_at_usec = -1


func _start(slot: String, fade: float, offset_db: float) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.bus = BUS
	p.tree_exiting.connect(p.stop)
	if has_slot(slot):
		p.stream = Sfx.make_loop_stream(load(slot_path(slot)) as AudioStream)
	add_child(p)
	if p.stream == null:
		return p
	if fade > 0.0 and offset_db > SILENT_DB:
		p.volume_db = SILENT_DB
		_tween(p, volume_db + offset_db, fade)
	else:
		p.volume_db = volume_db + offset_db
	if not _headless:
		p.play()
	return p


func _fade_out(p: AudioStreamPlayer, fade: float) -> void:
	if p == null or not is_instance_valid(p):
		return
	if fade <= 0.0 or p.stream == null or _headless:
		p.stop()
		p.queue_free()
		return
	var tw: Tween = _tween(p, SILENT_DB, fade)
	tw.tween_callback(func() -> void:
		if is_instance_valid(p):
			p.stop()
			p.queue_free())


func _tween(p: AudioStreamPlayer, to_db: float, seconds: float) -> Tween:
	var tw: Tween = create_tween().set_ignore_time_scale(true)
	tw.tween_property(p, "volume_db", to_db, seconds)
	return tw


## Equal-power crossfade between the explore (_main) and combat layers.
func _apply_mix() -> void:
	if combat_slot == "" or _main == null or _combat == null:
		return
	if is_equal_approx(combat_mix, _applied_mix):
		return  # leave the volumes to any running fade-in
	_applied_mix = combat_mix
	var e: float = cos(combat_mix * PI * 0.5)
	var c: float = sin(combat_mix * PI * 0.5)
	if _main.stream != null and _combat.stream != null:
		_main.volume_db = volume_db + linear_to_db(maxf(e, 0.001))
	if _combat.stream != null:
		_combat.volume_db = volume_db + linear_to_db(maxf(c, 0.001))


# --- Song sync (the prologue's Terminal Breach, DECISIONS #29, spec 09) ----------------
# A one-off track started at an offset, whose position the story reads to land beats
# (the lobby cutscene ends exactly on the drop). Plays once (no loop flag); an optional
# jump [member _jump_from] -> [member _jump_to] seeks back at a quiet break so it can
# run under a longer mission without a gap.

var _song_start_usec: int = -1
var _song_offset: float = 0.0
var _jump_from: float = -1.0
var _jump_to: float = 0.0


## Plays [param slot] once from [param from_seconds] (fade-in over [param fade] real
## seconds; 0 = hard start). When the position reaches [param jump_from] (> 0) it seeks
## to [param jump_to]. Replaces whatever is playing.
func play_song(slot: String, from_seconds: float, fade: float = 0.0, jump_from: float = -1.0,
		jump_to: float = 0.0) -> void:
	_reset_combat()
	combat_mix = 0.0
	_fade_out(_combat, 0.3)
	_combat = null
	combat_slot = ""
	_fade_out(_main, maxf(fade, 0.3))
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.bus = BUS
	p.tree_exiting.connect(p.stop)
	if has_slot(slot):
		p.stream = load(slot_path(slot)) as AudioStream
	add_child(p)
	if fade > 0.0:
		p.volume_db = SILENT_DB
		_tween(p, volume_db, fade)
	else:
		p.volume_db = volume_db
	_main = p
	current_slot = slot
	_song_offset = from_seconds
	_song_start_usec = Time.get_ticks_usec()
	_jump_from = jump_from
	_jump_to = jump_to
	if p.stream != null and not _headless:
		p.play(from_seconds)


## True while a play_song() track is the current music.
func is_song(slot: String) -> bool:
	return _song_start_usec >= 0 and current_slot == slot and _main != null


## Seconds into the song that are being heard right now: the player's position plus the
## time since the last mix, minus the output latency (Godot's sync recipe), so it stays
## on the beat through frame hitches. Without audio (headless, missing file) a real-time
## clock from the start offset stands in. -1 when no song is on.
func song_position() -> float:
	if _song_start_usec < 0 or _main == null or not is_instance_valid(_main):
		return -1.0
	if _main.playing:
		return _main.get_playback_position() + AudioServer.get_time_since_last_mix() \
				- AudioServer.get_output_latency()
	return _song_offset + (Time.get_ticks_usec() - _song_start_usec) / 1_000_000.0


func _tick_song() -> void:
	if _jump_from <= 0.0 or _song_start_usec < 0 or _main == null or not is_instance_valid(_main):
		return
	if song_position() < _jump_from:
		return
	if _main.playing:
		_main.seek(_jump_to)
	# Keep the stand-in clock consistent with the jump.
	_song_offset -= _jump_from - _jump_to
