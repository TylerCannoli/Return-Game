class_name Rifle
extends Weapon
## Full-auto tactical rifle: hold to fire (~650 rpm), recoil that climbs with
## sustained fire, spread bloom, 30-round magazine, the bolt locks back on empty.
## See docs/specs/19-arsenal.md.


func _init() -> void:
	weapon_name = "RIFLE"
	model_scene = "res://assets/models/weapons/rifle.glb"
	fire_sound = "rifle"
	fire_volume_db = -4.0
	damage = 18.0
	fire_interval = 0.092
	mag_size = 30
	reload_time = 1.9
	max_range = 150.0
	auto = true
	spread_deg = 0.4
	bloom_per_shot = 0.22
	max_bloom_deg = 2.8
	bloom_recover = 9.0
	tracer_color = Color(0.75, 0.95, 1.0)
	spark_color = Color(0.8, 0.95, 1.0)
	casing_color = Color(0.55, 0.5, 0.42)
	recoil_pitch_deg = 0.42
	recoil_yaw_deg = 0.25
	recoil_climb = 1.6
	heat_per_shot = 0.1
	recoil_recover_speed = 12.0
	recoil_recover_firing = 2.5
	kick_back = 0.022
	kick_up_deg = 2.2
	kick_recover_speed = 30.0
	flash_scale = 1.15
	rest_angles_deg = Vector3(3.0, 12.0, 4.0)
	slide_part = "Bolt"
	slide_travel = 0.032
	slide_back_time = 0.018
	slide_return_time = 0.045
	draw_time = 0.5
	reload_cues = [[0.12, "rifle_mag_out", false], [0.62, "rifle_mag_in", false], [0.85, "rifle_bolt", true]]
	reload_tilt_offset = Vector3(-0.04, 0.05, 0.02)
	reload_tilt_deg = Vector3(10.0, 12.0, -32.0)
	pose_pivot = Vector3(0.0, -0.05, 0.0)


func _on_model_built() -> void:
	if _markers.has("MagHold") and _markers.has("PivotL"):
		mag_hold = (_markers["MagHold"] as Vector3) - (_markers["PivotL"] as Vector3)
