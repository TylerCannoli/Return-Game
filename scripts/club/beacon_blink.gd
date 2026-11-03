extends Node3D
## Aviation obstruction beacons (spec 23c): every child blinks on a slow, steady cycle
## (world time). Children must be in group "dynamic".

@export var period: float = 1.6
@export var on_fraction: float = 0.35

var _t: float = 0.0


func _ready() -> void:
	add_to_group("dynamic")


func _process(delta: float) -> void:
	_t += delta
	var on: bool = fposmod(_t, period) < period * on_fraction
	for c: Node in get_children():
		if c is Node3D:
			(c as Node3D).visible = on
