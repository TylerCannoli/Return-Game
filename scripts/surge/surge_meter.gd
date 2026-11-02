class_name SurgeMeter
extends RefCounted
## Pure Surge meter logic: value, activation, drain, refill, lockout.
## No engine calls; all times are real seconds. See docs/specs/03-surge.md.

var drain_duration: float = 4.0  ## Seconds to drain a full meter.
var min_to_activate: float = 0.15
var refill_per_kill: float = 0.25
var empty_cooldown: float = 0.5
var passive_regen_per_sec: float = 0.0

var value: float = 1.0
var is_active: bool = false
var is_locked_out: bool = false

var _cooldown_left: float = 0.0
var _just_emptied: bool = false


## Advances the meter by [param real_delta] with the surge key [param held].
## Returns true if the active state changed this step.
func update(real_delta: float, held: bool) -> bool:
	var was_active: bool = is_active
	_just_emptied = false

	if is_locked_out:
		_cooldown_left = maxf(_cooldown_left - real_delta, 0.0)
		if not held and _cooldown_left <= 0.0:
			is_locked_out = false

	if is_active:
		if not held:
			is_active = false
		else:
			value = maxf(value - real_delta / drain_duration, 0.0)
			if value <= 0.0:
				is_active = false
				is_locked_out = true
				_cooldown_left = empty_cooldown
				_just_emptied = true
	elif held and not is_locked_out and value >= min_to_activate:
		is_active = true

	if not is_active and passive_regen_per_sec > 0.0:
		value = minf(value + passive_regen_per_sec * real_delta, 1.0)

	return was_active != is_active


## True only on the update() step where the meter hit zero.
func just_emptied() -> bool:
	return _just_emptied


func add_kill() -> void:
	value = minf(value + refill_per_kill, 1.0)


func refill() -> void:
	value = 1.0


func reset() -> void:
	value = 1.0
	is_active = false
	is_locked_out = false
	_cooldown_left = 0.0
	_just_emptied = false
