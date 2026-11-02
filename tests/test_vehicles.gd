extends GdUnitTestSuite
## Blender vehicles load and keep the story's markers. See docs/specs/15-vehicles.md.

const CAR_SCENE: PackedScene = preload("res://scenes/props/car.tscn")
const MODELS: Array[String] = ["family_car", "family_car_wrecked", "suv", "motorcycle", "helicopter", "armored_truck"]


func _car(wrecked: bool) -> NeonCar:
	var car: NeonCar = CAR_SCENE.instantiate()
	car.wrecked = wrecked
	car.collide = false
	add_child(car)
	auto_free(car)
	return car


func test_every_model_loads_with_wheels_or_rotors() -> void:
	for m: String in MODELS:
		var root: Node3D = VehicleModel.build(m, {}, 0.01)
		assert_object(root).is_not_null()
		var wheels: Array[Node3D] = VehicleModel.find_all(root, "Wheel_")
		var rotors: Array[Node3D] = VehicleModel.find_all(root, "MainRotor")
		assert_bool(wheels.size() >= 2 or rotors.size() == 1).is_true()
		root.free()


func test_car_markers_keep_their_story_positions() -> void:
	var car: NeonCar = _car(false)
	assert_vector(car.driver_eye.position).is_equal_approx(Vector3(-0.42, 1.28, 0.0), Vector3.ONE * 0.01)
	assert_vector(car.back_seat.position).is_equal_approx(Vector3(0.42, 0.75, 0.85), Vector3.ONE * 0.01)
	assert_vector(car.door_point.position).is_equal_approx(Vector3(-1.5, 0.0, -0.1), Vector3.ONE * 0.01)


func test_car_has_four_wheels_and_glowing_dash() -> void:
	var car: NeonCar = _car(false)
	assert_int(VehicleModel.find_all(car.body, "Wheel_").size()).is_equal(4)
	assert_int(VehicleModel.find_all(car.body, "Glow_Gauges").size()).is_equal(1)
	assert_int(VehicleModel.find_all(car.body, "Glass_").size()).is_greater(0)


func test_wrecked_car_has_no_glass_and_a_missing_wheel() -> void:
	var car: NeonCar = _car(true)
	assert_int(VehicleModel.find_all(car.body, "Glass_").size()).is_equal(0)
	assert_int(VehicleModel.find_all(car.body, "Wheel_").size()).is_equal(3)


func test_glow_colours_come_from_names() -> void:
	assert_bool(VehicleModel.glow_color("Glow_Strip").r > 0.9).is_true()
	assert_bool(VehicleModel.glow_color("Glow_Gauges").b > 0.9).is_true()
