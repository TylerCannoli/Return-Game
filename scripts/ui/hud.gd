class_name Hud
extends CanvasLayer
## HUD: crosshair, Surge meter bar, Surge screen effect. See docs/specs/03-surge.md.

@export var bar_size: Vector2 = Vector2(360.0, 6.0)
@export var bar_bottom_margin: float = 64.0
@export var bar_color: Color = Color(0.35, 0.85, 1.0)
@export var bar_active_color: Color = Color(0.9, 0.95, 1.0)
@export var bar_locked_color: Color = Color(1.0, 0.2, 0.75)

@onready var _screen_fx: ColorRect = %ScreenFX
@onready var _overlay: Control = %Overlay
@onready var _fx_material: ShaderMaterial = _screen_fx.material as ShaderMaterial


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_overlay.draw.connect(_draw_overlay)


func _process(_delta: float) -> void:
	var blend: float = Surge.blend
	_screen_fx.visible = blend > 0.001
	_fx_material.set_shader_parameter("intensity", blend)
	_overlay.queue_redraw()


func _draw_overlay() -> void:
	var view: Vector2 = _overlay.size
	var centre: Vector2 = view * 0.5

	# Crosshair: dot + four short ticks.
	var ch: Color = Color(1, 1, 1, 0.85)
	_overlay.draw_circle(centre, 2.0, ch)
	for dir: Vector2 in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
		_overlay.draw_line(centre + dir * 7.0, centre + dir * 13.0, ch, 2.0, true)

	# Surge meter.
	var meter: SurgeMeter = Surge.meter
	var origin: Vector2 = Vector2(centre.x - bar_size.x * 0.5, view.y - bar_bottom_margin)
	var frame: Rect2 = Rect2(origin, bar_size).grow(3.0)
	var col: Color = bar_color
	if meter.is_locked_out:
		var flash: float = 0.5 + 0.5 * sin(Time.get_ticks_msec() * 0.025)
		col = bar_locked_color.lerp(Color.BLACK, flash * 0.6)
	elif meter.is_active:
		col = bar_active_color
	_overlay.draw_rect(frame, Color(0, 0, 0, 0.55), true)
	_overlay.draw_rect(frame, Color(col, 0.7), false, 1.5)
	var fill: Rect2 = Rect2(origin, Vector2(bar_size.x * meter.value, bar_size.y))
	if meter.is_active:
		_overlay.draw_rect(fill.grow(3.0), Color(col, 0.25), true)  # soft glow
	_overlay.draw_rect(fill, col, true)
	# Activation threshold tick.
	var tick_x: float = origin.x + bar_size.x * meter.min_to_activate
	_overlay.draw_line(Vector2(tick_x, frame.position.y), Vector2(tick_x, frame.end.y), Color(1, 1, 1, 0.5), 1.0)
	# Label.
	var font: Font = ThemeDB.fallback_font
	_overlay.draw_string(font, Vector2(origin.x, frame.position.y - 8.0), "SURGE  [Q]",
		HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(col, 0.9))
