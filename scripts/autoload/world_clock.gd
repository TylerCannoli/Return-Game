extends Node
## World time (scaled by Engine.time_scale, so Surge slows it), published as the
## `world_time` global shader uniform. Shaders must use this, never TIME, for
## anything that should freeze in Surge (water ripples, dance floor, lasers).

var time: float = 0.0


func _process(delta: float) -> void:
	time += delta
	RenderingServer.global_shader_parameter_set(&"world_time", time)


func reset() -> void:
	time = 0.0
