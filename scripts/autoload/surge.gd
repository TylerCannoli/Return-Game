extends Node
## Surge autoload: owns the meter, reads input, eases Engine.time_scale.
## Access globally as `Surge`. See docs/specs/03-surge.md.

signal surge_started
signal surge_ended
signal meter_emptied
signal meter_changed(value: float)

const MAX_REAL_DELTA: float = 0.1

@export var world_time_scale: float = 0.1
## Player speed in real time during full Surge (user, 2026-11-02: "the same
## speed as before or maybe a little slower, but still much faster than the
## enemies"). The world runs at world_time_scale (0.1), so this is ~9x the enemies.
@export var player_speed_multiplier: float = 0.9
## The dash is the exception: it keeps its full real-time speed in Surge.
@export var dash_speed_multiplier: float = 1.0
@export var ease_in: float = 0.08  ## Time constant (real s) into Surge.
@export var ease_out: float = 0.2  ## Time constant (real s) out of Surge.

## 0 = normal time, 1 = full Surge. Follows the actual time scale.
var blend: float = 0.0
var meter: SurgeMeter = SurgeMeter.new()
## False while the player is dead (no Surge input). reset() re-enables.
var enabled: bool = true

var _forced_until_usec: int = 0

var _last_ticks_usec: int = 0
var _last_value: float = -1.0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_last_ticks_usec = Time.get_ticks_usec()
	reset()


func _exit_tree() -> void:
	Engine.time_scale = 1.0


func _process(_delta: float) -> void:
	var now: int = Time.get_ticks_usec()
	var real_delta: float = minf((now - _last_ticks_usec) / 1_000_000.0, MAX_REAL_DELTA)
	_last_ticks_usec = now

	if get_tree().paused:
		return

	if OS.is_debug_build() and Input.is_action_just_pressed("debug_surge_refill"):
		meter.refill()

	var held: bool = enabled and Input.is_action_pressed("surge")
	if meter.update(real_delta, held):
		if meter.is_active:
			surge_started.emit()
		else:
			surge_ended.emit()
	if meter.just_emptied():
		meter_emptied.emit()
	if not is_equal_approx(meter.value, _last_value):
		_last_value = meter.value
		meter_changed.emit(meter.value)

	_update_time_scale(real_delta)


## Multiplier the player applies to the (scaled) physics delta to run on its
## own clock: player moves at normal speed × lerp(1, player_speed_multiplier, blend)
## in real time, regardless of the world's time scale.
func player_time_scale() -> float:
	var m: float = lerpf(1.0, player_speed_multiplier, blend)
	return m / maxf(Engine.time_scale, 0.001)


## Like player_time_scale(), for the dash (full speed through Surge).
func dash_time_scale() -> float:
	var m: float = lerpf(1.0, dash_speed_multiplier, blend)
	return m / maxf(Engine.time_scale, 0.001)


func is_active() -> bool:
	return meter.is_active or is_forced()


## Scripted slow motion for cinematic beats: ignores the meter and input.
func force(seconds: float) -> void:
	_forced_until_usec = Time.get_ticks_usec() + int(seconds * 1_000_000.0)
	surge_started.emit()


func is_forced() -> bool:
	return Time.get_ticks_usec() < _forced_until_usec


func add_kill() -> void:
	meter.add_kill()


func reset() -> void:
	enabled = true
	_forced_until_usec = 0
	meter.reset()
	blend = 0.0
	Engine.time_scale = 1.0


func _update_time_scale(real_delta: float) -> void:
	var slow: bool = meter.is_active or is_forced()
	var target: float = world_time_scale if slow else 1.0
	var tau: float = ease_in if slow else ease_out
	var k: float = lerpf(Engine.time_scale, target, 1.0 - exp(-real_delta / tau))
	if absf(k - target) < 0.001:
		k = target
	Engine.time_scale = k
	blend = clampf((1.0 - k) / (1.0 - world_time_scale), 0.0, 1.0)
