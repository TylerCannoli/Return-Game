class_name BeaconBlink
extends Node3D
## A security light bar on the Plaza (spec 23b): children "Red" and "Blue" NeonBoxes
## alternate in world time (Surge slows them), with a short double-flash per side.

@export var period: float = 0.9
@export var phase: float = 0.0

var _red: NeonBox
var _blue: NeonBox
var _t: float = 0.0
var _red_color: Color
var _blue_color: Color


func _ready() -> void:
	_red = get_node_or_null("Red") as NeonBox
	_blue = get_node_or_null("Blue") as NeonBox
	if _red != null:
		_red_color = _red.line_color
	if _blue != null:
		_blue_color = _blue.line_color
	_t = phase if phase > 0.0 else randf() * period


func _process(delta: float) -> void:
	_t = fmod(_t + delta, period)
	var k: float = _t / period
	if _red != null:
		_red.line_color = _red_color * (1.0 if lit(k, 0.0) else 0.08)
	if _blue != null:
		_blue.line_color = _blue_color * (1.0 if lit(k, 0.5) else 0.08)


## Two short flashes starting at [param start] (fractions of the period).
static func lit(k: float, start: float) -> bool:
	var d: float = fposmod(k - start, 1.0)
	return d < 0.1 or (d > 0.16 and d < 0.26)
