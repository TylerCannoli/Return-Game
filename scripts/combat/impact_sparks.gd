class_name ImpactSparks
extends CPUParticles3D
## One-shot burst of tiny glowing shards at a surface hit. World time.

func setup(point: Vector3, normal: Vector3, color: Color) -> void:
	global_position = point + normal * 0.02
	direction = normal
	set_instance_shader_parameter("line_color", color * 2.0)
	emitting = true
	finished.connect(queue_free)
