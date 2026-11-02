extends CanvasLayer
## Story overlay autoload (`Story`): subtitles, interaction prompt, fades,
## title cards, colour grade and crash effects. Real time throughout, and it
## persists across scene changes. See docs/specs/10-inciting-incident.md.

var _subtitle_speaker: String = ""
var _subtitle_text: String = ""
var _subtitle_until_usec: int = 0
var _prompt: String = ""
var _fade: float = 0.0
var _fade_tween: Tween
var _title: String = ""
var _title_sub: String = ""
var _title_start_usec: int = -1
var _title_until_usec: int = -1
var _flash: float = 0.0
var _cracks: Array[PackedVector2Array] = []
var _last_usec: int = 0

@onready var _grade: ColorRect = $Grade
@onready var _grade_mat: ShaderMaterial = _grade.material as ShaderMaterial
@onready var _draw: Control = $Draw


func _ready() -> void:
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	_draw.draw.connect(_on_draw)
	_last_usec = Time.get_ticks_usec()
	reset()


func _process(_delta: float) -> void:
	var now: int = Time.get_ticks_usec()
	var dt: float = minf((now - _last_usec) / 1_000_000.0, 0.1)
	_last_usec = now
	_flash = maxf(_flash - dt * 2.2, 0.0)
	_draw.queue_redraw()


## Clears everything (call when a scene takes over).
func reset() -> void:
	_subtitle_text = ""
	_prompt = ""
	_title = ""
	_title_start_usec = -1
	_flash = 0.0
	_cracks.clear()
	set_grade(0.0, 0.0, 0.0, 0.0)


func say(speaker: String, text: String, seconds: float) -> void:
	_subtitle_speaker = speaker
	_subtitle_text = text
	_subtitle_until_usec = Time.get_ticks_usec() + int(seconds * 1_000_000.0)


func set_prompt(text: String) -> void:
	_prompt = text


## Fades the screen to `alpha` (1 = black) over `seconds`; await the result.
func fade_to(alpha: float, seconds: float) -> Signal:
	if _fade_tween != null:
		_fade_tween.kill()
	_fade_tween = create_tween().set_ignore_time_scale(true)
	_fade_tween.tween_property(self, "_fade", alpha, maxf(seconds, 0.01))
	return _fade_tween.finished


func set_black(alpha: float) -> void:
	if _fade_tween != null:
		_fade_tween.kill()
	_fade = alpha


func title(text: String, sub: String, seconds: float) -> void:
	_title = text
	_title_sub = sub
	_title_start_usec = Time.get_ticks_usec()
	_title_until_usec = _title_start_usec + int(seconds * 1_000_000.0)


## Colour grade: desaturate (except the kept yellow), darken, double vision, blur.
func set_grade(desaturate: float, darken: float, double_vision: float, blur: float) -> void:
	_grade.visible = desaturate > 0.0 or darken > 0.0 or double_vision > 0.0 or blur > 0.0
	_grade_mat.set_shader_parameter("desaturate", desaturate)
	_grade_mat.set_shader_parameter("darken", darken)
	_grade_mat.set_shader_parameter("double_vision", double_vision)
	_grade_mat.set_shader_parameter("blur", blur)


## A head hit: white flash plus a burst of screen cracks around `at` (0..1 screen coords).
func hit(at: Vector2, crack_count: int = 7) -> void:
	_flash = 1.0
	var view: Vector2 = _draw.size
	var origin: Vector2 = at * view
	for i: int in crack_count:
		var line: PackedVector2Array = PackedVector2Array([origin])
		var dir: Vector2 = Vector2.RIGHT.rotated(randf() * TAU)
		var p: Vector2 = origin
		for k: int in randi_range(3, 6):
			dir = dir.rotated(randf_range(-0.5, 0.5))
			p += dir * randf_range(40.0, 140.0)
			line.append(p)
		_cracks.append(line)


func clear_cracks() -> void:
	_cracks.clear()


func _on_draw() -> void:
	var view: Vector2 = _draw.size
	var font: Font = ThemeDB.fallback_font
	var now: int = Time.get_ticks_usec()
	for line: PackedVector2Array in _cracks:
		_draw.draw_polyline(line, Color(1, 1, 1, 0.75), 2.0, true)
		_draw.draw_polyline(line, Color(1, 1, 1, 0.18), 6.0, true)
	if _flash > 0.0:
		_draw.draw_rect(Rect2(Vector2.ZERO, view), Color(1, 1, 1, _flash * 0.9), true)
	if _fade > 0.0:
		_draw.draw_rect(Rect2(Vector2.ZERO, view), Color(0, 0, 0, _fade), true)
	if _title != "" and now < _title_until_usec:
		var k: float = clampf(float(now - _title_start_usec) / 900_000.0, 0.0, 1.0)
		var out: float = clampf(float(_title_until_usec - now) / 700_000.0, 0.0, 1.0)
		var a: float = minf(k, out)
		_draw.draw_string(font, Vector2(0, view.y * 0.47), _title, HORIZONTAL_ALIGNMENT_CENTER, view.x, 84, Color(1, 1, 1, a))
		_draw.draw_string(font, Vector2(0, view.y * 0.47 + 54), _title_sub, HORIZONTAL_ALIGNMENT_CENTER, view.x, 22, Color(1.0, 0.9, 0.5, a * 0.9))
	if _subtitle_text != "" and now < _subtitle_until_usec:
		var y: float = view.y - 150.0
		var line_text: String = (_subtitle_speaker + ":  " if _subtitle_speaker != "" else "") + _subtitle_text
		_draw.draw_string(font, Vector2(2, y + 2), line_text, HORIZONTAL_ALIGNMENT_CENTER, view.x, 26, Color(0, 0, 0, 0.8))
		_draw.draw_string(font, Vector2(0, y), line_text, HORIZONTAL_ALIGNMENT_CENTER, view.x, 26, Color(1, 1, 1, 0.95))
	if _prompt != "":
		_draw.draw_string(font, Vector2(0, view.y * 0.5 + 70), _prompt, HORIZONTAL_ALIGNMENT_CENTER, view.x, 22, Color(1.0, 0.9, 0.5, 0.95))
