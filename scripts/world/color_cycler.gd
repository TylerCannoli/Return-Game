class_name ColorCycler
extends Node3D
## Cycles the line_color of NeonBox children through [member colors]
## (Plaza sign tower). World time. Children must be in group "dynamic".

@export var colors: Array[Color] = [Color(1, 0.15, 0.85), Color(0.1, 0.8, 1)]
@export var seconds_per_color: float = 2.5
@export var phase_step: float = 0.0  ## Per-child phase offset, in colours.

var _t: float = 0.0


func _process(delta: float) -> void:
	if colors.is_empty():
		return
	_t += delta
	var i: int = 0
	for child: Node in get_children():
		if child is NeonBox:
			var f: float = _t / seconds_per_color + i * phase_step
			var a: int = int(floor(f)) % colors.size()
			var b: int = (a + 1) % colors.size()
			var w: float = smoothstep(0.7, 1.0, fposmod(f, 1.0))
			(child as NeonBox).line_color = colors[a].lerp(colors[b], w)
			i += 1
