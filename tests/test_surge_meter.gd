extends GdUnitTestSuite
## Unit tests for SurgeMeter. See docs/specs/03-surge.md.

const STEP: float = 1.0 / 60.0

var meter: SurgeMeter


func before_test() -> void:
	meter = SurgeMeter.new()


func _run(seconds: float, held: bool) -> void:
	var steps: int = roundi(seconds / STEP)
	for i: int in steps:
		meter.update(STEP, held)


func test_starts_full_and_inactive() -> void:
	assert_float(meter.value).is_equal(1.0)
	assert_bool(meter.is_active).is_false()


func test_hold_activates() -> void:
	var changed: bool = meter.update(STEP, true)
	assert_bool(changed).is_true()
	assert_bool(meter.is_active).is_true()


func test_release_deactivates_and_keeps_remaining_meter() -> void:
	_run(1.0, true)
	meter.update(STEP, false)
	assert_bool(meter.is_active).is_false()
	assert_float(meter.value).is_equal_approx(0.75, 0.02)


func test_full_meter_drains_in_four_seconds() -> void:
	_run(3.9, true)
	assert_bool(meter.is_active).is_true()
	_run(0.15, true)
	assert_bool(meter.is_active).is_false()
	assert_float(meter.value).is_equal(0.0)


func test_cannot_activate_below_threshold() -> void:
	meter.value = 0.1
	meter.update(STEP, true)
	assert_bool(meter.is_active).is_false()


func test_empty_locks_out_until_release_and_cooldown() -> void:
	_run(4.1, true)
	assert_bool(meter.is_locked_out).is_true()
	meter.add_kill()  # enough meter to activate again
	_run(2.0, true)  # still holding: must stay off
	assert_bool(meter.is_active).is_false()
	meter.update(STEP, false)  # released, cooldown already passed
	assert_bool(meter.is_locked_out).is_false()
	meter.update(STEP, true)
	assert_bool(meter.is_active).is_true()


func test_release_before_cooldown_still_waits() -> void:
	_run(4.1, true)
	meter.add_kill()
	_run(0.2, false)  # released but only 0.2 s of 0.5 s cooldown
	assert_bool(meter.is_locked_out).is_true()
	_run(0.4, false)
	assert_bool(meter.is_locked_out).is_false()


func test_just_emptied_fires_once() -> void:
	var count: int = 0
	for i: int in roundi(5.0 / STEP):
		meter.update(STEP, true)
		if meter.just_emptied():
			count += 1
	assert_int(count).is_equal(1)


func test_kill_refills_and_clamps() -> void:
	meter.value = 0.5
	meter.add_kill()
	assert_float(meter.value).is_equal_approx(0.75, 0.0001)
	meter.add_kill()
	meter.add_kill()
	assert_float(meter.value).is_equal(1.0)


func test_kill_while_active_extends_surge() -> void:
	_run(3.0, true)
	meter.add_kill()
	_run(1.5, true)  # would have emptied at 4 s without the kill
	assert_bool(meter.is_active).is_true()


func test_no_passive_regen_by_default() -> void:
	meter.value = 0.5
	_run(2.0, false)
	assert_float(meter.value).is_equal(0.5)


func test_passive_regen_when_enabled() -> void:
	meter.value = 0.5
	meter.passive_regen_per_sec = 0.1
	_run(2.0, false)
	assert_float(meter.value).is_equal_approx(0.7, 0.01)
