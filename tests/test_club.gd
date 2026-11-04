extends GdUnitTestSuite
## The sky bridge / PRISM / roof systems (docs/specs/23c-club.md): the jump assist window
## and its arc, the light show's beat lock and strobe, the sound areas and the wind loop,
## the helicopter's lift-off path and door.

const LANE: float = 3.2
const SPEED: float = 5.6
const ANGLE: float = 40.0
const CATCH: float = 3.6
const DROP: float = 8.0
## The door in the lip's space: 7 m out, a little below and to the side.
const DOOR: Vector3 = Vector3(0.4, -0.8, -7.0)


func _eval(p: Vector3, v: Vector3, on_floor: bool = false) -> JumpAssist.Verdict:
	return JumpAssist.evaluate(p, v, on_floor, DOOR, LANE, SPEED, ANGLE, CATCH, DROP)


# --- Jump assist window ------------------------------------------------------------------

func test_sprint_jump_off_the_lip_is_assisted() -> void:
	assert_int(_eval(Vector3(0.0, 0.4, -0.3), Vector3(0.0, 4.0, -8.5))).is_equal(JumpAssist.Verdict.ASSIST)


func test_jump_just_before_the_lip_counts() -> void:
	assert_int(_eval(Vector3(0.5, 0.3, 0.9), Vector3(0.3, 4.5, -8.0))).is_equal(JumpAssist.Verdict.ASSIST)


func test_walking_jump_is_not_assisted() -> void:
	assert_int(_eval(Vector3(0.0, 0.4, -0.3), Vector3(0.0, 4.0, -4.8))).is_equal(JumpAssist.Verdict.NONE)


func test_running_on_the_ramp_is_not_a_leap() -> void:
	assert_int(_eval(Vector3(0.0, 0.0, 0.5), Vector3(0.0, 0.0, -8.5), true)).is_equal(JumpAssist.Verdict.NONE)


func test_jumping_sideways_is_not_assisted() -> void:
	assert_int(_eval(Vector3(0.0, 0.4, -0.3), Vector3(-6.0, 4.0, -6.0))).is_equal(JumpAssist.Verdict.NONE)


func test_outside_the_lane_is_not_assisted() -> void:
	assert_int(_eval(Vector3(4.5, 0.4, -0.3), Vector3(0.0, 4.0, -8.5))).is_equal(JumpAssist.Verdict.NONE)


func test_far_back_on_the_roof_is_ignored() -> void:
	assert_int(_eval(Vector3(0.0, 0.5, 6.0), Vector3(0.0, 4.0, -8.5))).is_equal(JumpAssist.Verdict.NONE)


func test_near_miss_close_to_the_door_is_caught() -> void:
	# Slow and a bit wide, but within the catch radius of the door: caught.
	assert_int(_eval(Vector3(1.8, -1.0, -4.2), Vector3(2.0, -3.0, -3.0))).is_equal(JumpAssist.Verdict.ASSIST)


func test_falling_past_the_lip_is_a_miss() -> void:
	assert_int(_eval(Vector3(0.5, -8.5, -3.0), Vector3(0.0, -12.0, -2.0))).is_equal(JumpAssist.Verdict.MISS)


func test_being_far_below_inside_the_building_is_not_a_miss() -> void:
	# The stairwell bottom is 17 m below the lip but behind it: none of the jump's business.
	assert_int(_eval(Vector3(-5.0, -17.0, 10.0), Vector3.ZERO, true)).is_equal(JumpAssist.Verdict.NONE)


func test_arc_starts_and_ends_on_its_points_and_rises_above_both() -> void:
	var a: Vector3 = Vector3(96.0, 129.0, 2.0)
	var b: Vector3 = Vector3(103.6, 128.6, 1.6)
	assert_vector(JumpAssist.arc_point(a, b, 1.6, 0.0)).is_equal_approx(a, Vector3.ONE * 0.001)
	assert_vector(JumpAssist.arc_point(a, b, 1.6, 1.0)).is_equal_approx(b, Vector3.ONE * 0.001)
	var top: Vector3 = JumpAssist.arc_point(a, b, 1.6, 0.5)
	assert_float(top.y).is_equal_approx(maxf(a.y, b.y) + 1.6, 0.001)
	var prev: float = a.x
	for i: int in range(1, 11):
		var p: Vector3 = JumpAssist.arc_point(a, b, 1.6, i / 10.0)
		assert_float(p.x).is_greater(prev)
		prev = p.x


# --- The light show and the sound --------------------------------------------------------

func test_beat_lock_pulls_the_phase_and_ignores_whole_beats() -> void:
	var b: float = ClubBeat.lock_beat(10.2, 17.4, 0.1, 2.5)  # target phase .4, we're at .2
	assert_float(b).is_equal_approx(10.25, 0.001)
	assert_float(ClubBeat.lock_beat(3.9, 8.1, 1.0, 10.0)).is_equal_approx(4.1, 0.001)  # across the wrap


func test_strobe_flashes_at_the_start_of_every_n_beats() -> void:
	assert_bool(ClubBeat.strobe_on(4.03, 2, 0.07)).is_true()
	assert_bool(ClubBeat.strobe_on(5.03, 2, 0.07)).is_false()
	assert_bool(ClubBeat.strobe_on(4.5, 2, 0.07)).is_false()
	assert_bool(ClubBeat.strobe_on(8.02, 4, 0.07)).is_true()
	assert_bool(ClubBeat.strobe_on(6.02, 4, 0.07)).is_false()


func test_sound_areas() -> void:
	assert_int(ClubSound.area_of(Vector3(-10.0, 120.0, 0.0))).is_equal(ClubSound.Area.BRIDGE)
	assert_int(ClubSound.area_of(Vector3(48.0, 120.0, 0.0))).is_equal(ClubSound.Area.CLUB)
	assert_int(ClubSound.area_of(Vector3(66.0, 112.0, 0.0))).is_equal(ClubSound.Area.CLUB)
	assert_int(ClubSound.area_of(Vector3(60.0, 112.0, -22.0))).is_equal(ClubSound.Area.BACK)
	assert_int(ClubSound.area_of(Vector3(90.0, 118.0, -12.0))).is_equal(ClubSound.Area.STAIRS)
	assert_int(ClubSound.area_of(Vector3(70.0, 128.0, 0.0))).is_equal(ClubSound.Area.ROOF)
	assert_int(ClubSound.area_of(Vector3(100.0, 128.0, 0.0))).is_equal(ClubSound.Area.AIR)


func test_wind_loop_is_seamless_and_not_clipping() -> void:
	var rate: int = 8000
	var s: PackedFloat32Array = ClubSound.wind_samples(rate * 2, rate, 5)
	assert_int(s.size()).is_equal(rate * 2)
	var peak: float = 0.0
	var step: float = 0.0
	for i: int in s.size():
		peak = maxf(peak, absf(s[i]))
		if i > 0:
			step = maxf(step, absf(s[i] - s[i - 1]))
	assert_float(peak).is_less_equal(0.71)
	assert_float(peak).is_greater(0.3)
	# The wrap from the last sample to the first is no bigger a step than the signal's own.
	assert_float(absf(s[0] - s[s.size() - 1])).is_less_equal(step * 1.5 + 0.01)


# --- The helicopter ------------------------------------------------------------------------

func test_lift_path_rises_first_then_reaches_the_hover_point() -> void:
	var from: Vector3 = Vector3(76.0, 130.0, 2.0)
	var to: Vector3 = Vector3(104.0, 129.5, 2.0)
	assert_vector(ClubHelicopter.lift_path(from, to, 0.0)).is_equal_approx(from, Vector3.ONE * 0.001)
	assert_vector(ClubHelicopter.lift_path(from, to, 1.0)).is_equal_approx(to, Vector3.ONE * 0.001)
	var up: Vector3 = ClubHelicopter.lift_path(from, to, 0.4)
	assert_float(up.x).is_equal_approx(from.x, 0.001)  # straight up off the pad first
	assert_float(up.y).is_greater(from.y + 3.0)


func test_helicopter_door_faces_the_roof_and_hover_now_moves_it() -> void:
	var h: ClubHelicopter = auto_free(ClubHelicopter.new())
	h.hover_offset = Vector3(28.0, -0.5, 0.0)
	add_child(h)
	h.global_position = Vector3(76.0, 128.4, 2.0)
	assert_int(h.state).is_equal(ClubHelicopter.State.PARKED)
	h.hover_now()
	assert_bool(h.is_hovering()).is_true()
	var cabin: Vector3 = h.heli.global_position
	assert_vector(cabin).is_equal_approx(h.hover_point(), Vector3.ONE * 0.01)
	# The door (and the landing spot) are on the roof side (-X) of the cabin, near its floor.
	assert_float(h.door_point().x).is_less(cabin.x)
	assert_float(h.door_point().y).is_less(cabin.y - 0.8)
	assert_float(h.door_centre().x).is_less(cabin.x)
	h.fly_away()
	assert_int(h.state).is_equal(ClubHelicopter.State.AWAY)
