class_name CredHud
extends CanvasLayer
## Cred readout (spec 22): top right, with the last change floating beside it.
## Add to scenes that use Progression (the market).

var _shown: float = -1.0
var _delta: int = 0
var _delta_usec: int = 0
var _last_usec: int = 0
var _view: Control


func _ready() -> void:
	layer = 5
	process_mode = Node.PROCESS_MODE_ALWAYS
	_view = Control.new()
	_view.set_anchors_preset(Control.PRESET_FULL_RECT)
	_view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_view.draw.connect(_draw_view)
	add_child(_view)
	Progression.cred_changed.connect(_on_cred_changed)
	_shown = Progression.cred
	_last_usec = Time.get_ticks_usec()


func _on_cred_changed(_cred: int, delta: int) -> void:
	_delta = delta
	_delta_usec = Time.get_ticks_usec()


func _process(_d: float) -> void:
	var now: int = Time.get_ticks_usec()
	var dt: float = minf((now - _last_usec) / 1_000_000.0, 0.1)
	_last_usec = now
	_shown = move_toward(_shown, Progression.cred, maxf(absf(Progression.cred - _shown) * 6.0, 30.0) * dt)
	_view.queue_redraw()


func _draw_view() -> void:
	var font: Font = ThemeDB.fallback_font
	var view: Vector2 = _view.size
	var gold: Color = Color(1.0, 0.82, 0.35)
	var right: float = view.x - 60.0
	var y: float = 64.0
	var c: Vector2 = Vector2(right - 150.0, y - 7.0)
	var pts: PackedVector2Array = PackedVector2Array([c + Vector2(0, -8), c + Vector2(6, 0), c + Vector2(0, 8), c + Vector2(-6, 0), c + Vector2(0, -8)])
	_view.draw_polyline(pts, gold, 2.0, true)
	_view.draw_string(font, Vector2(right - 136.0, y), "%d CRED" % roundi(_shown), HORIZONTAL_ALIGNMENT_RIGHT, 136.0, 20, gold)
	var age: float = (Time.get_ticks_usec() - _delta_usec) / 1_000_000.0
	if _delta != 0 and age < 2.0:
		var col: Color = Color(0.5, 1.0, 0.6) if _delta > 0 else Color(1.0, 0.45, 0.4)
		_view.draw_string(font, Vector2(right - 136.0, y + 24.0 + age * 6.0), "%+d" % _delta, HORIZONTAL_ALIGNMENT_RIGHT,
			136.0, 16, Color(col, clampf(2.0 - age, 0.0, 1.0)))
