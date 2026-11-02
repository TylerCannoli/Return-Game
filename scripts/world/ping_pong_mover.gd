class_name PingPongMover
extends Node3D
## Moves back and forth by [member travel] with eased motion and waits at both
## ends. World time (Surge slows it). Used for the Rail Yard train.

@export var travel: Vector3 = Vector3(78.0, 0.0, 0.0)
@export var duration: float = 7.0  ## Seconds for one leg.
@export var wait_at_end: float = 8.0
@export var wait_at_start: float = 22.0
@export var start_delay: float = 3.0

var _origin: Vector3
var _t: float = 0.0


func _ready() -> void:
	_origin = position
	_t = -start_delay


func _process(delta: float) -> void:
	_t += delta
	var cycle: float = duration * 2.0 + wait_at_end + wait_at_start
	var t: float = fposmod(_t, cycle) if _t > 0.0 else 0.0
	var k: float
	if t < duration:
		k = smoothstep(0.0, 1.0, t / duration)
	elif t < duration + wait_at_end:
		k = 1.0
	elif t < duration * 2.0 + wait_at_end:
		k = 1.0 - smoothstep(0.0, 1.0, (t - duration - wait_at_end) / duration)
	else:
		k = 0.0
	position = _origin + travel * k
