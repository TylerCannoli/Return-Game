extends CanvasLayer
## Pause menu autoload (spec 24): Esc pauses the game and opens a neon panel drawn in
## code in the HUD/shop style. Access globally as `PauseMenu`.
## Keyboard: W/S or arrows to pick, E/Enter/Space to choose, Esc to resume.
## Mouse: hover picks, click chooses.

signal opened
signal closed

const ROW_H: float = 58.0
const PANEL_W: float = 520.0
const DUCK_DB: float = -8.0
const ITEMS: Array[String] = ["RESUME", "RESTART CHECKPOINT", "QUIT TO DESKTOP"]
const ACCENT: Color = Color(0.45, 0.85, 1.0)

var is_open: bool = false
var selected: int = 0

var _view: Control
var _scene: Node
var _scene_mode: Node.ProcessMode = Node.PROCESS_MODE_INHERIT
var _mouse_mode: Input.MouseMode = Input.MOUSE_MODE_CAPTURED
var _master_db: float = 0.0
var _opened_usec: int = 0


func _ready() -> void:
	layer = 100
	process_mode = Node.PROCESS_MODE_ALWAYS
	_view = Control.new()
	_view.set_anchors_preset(Control.PRESET_FULL_RECT)
	_view.mouse_filter = Control.MOUSE_FILTER_STOP
	_view.draw.connect(_draw_view)
	_view.gui_input.connect(_on_gui_input)
	_view.visible = false
	add_child(_view)


func _unhandled_input(event: InputEvent) -> void:
	if not is_open:
		if event.is_action_pressed("ui_cancel") and not event.is_echo() and can_open():
			open()
			get_viewport().set_input_as_handled()
		return
	if Time.get_ticks_usec() - _opened_usec < 120_000:
		return  # the Esc that opened it (key repeat)
	if event.is_action_pressed("ui_cancel"):
		resume()
	elif event.is_action_pressed("move_forward") or event.is_action_pressed("ui_up"):
		_move(-1)
	elif event.is_action_pressed("move_back") or event.is_action_pressed("ui_down"):
		_move(1)
	elif event.is_action_pressed("interact") or event.is_action_pressed("ui_accept"):
		choose(selected)
	else:
		return
	get_viewport().set_input_as_handled()


## True when nothing else (the shop, the end card) already holds the tree paused.
func can_open() -> bool:
	return not is_open and not get_tree().paused and get_tree().current_scene != null


func open() -> void:
	if not can_open():
		return
	is_open = true
	selected = 0
	_opened_usec = Time.get_ticks_usec()
	# Main runs its scene root as ALWAYS, so make the scene pausable for the duration.
	_scene = get_tree().current_scene
	_scene_mode = _scene.process_mode
	_scene.process_mode = Node.PROCESS_MODE_PAUSABLE
	get_tree().paused = true
	_mouse_mode = Input.mouse_mode
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var bus: int = AudioServer.get_bus_index("Master")
	_master_db = AudioServer.get_bus_volume_db(bus)
	AudioServer.set_bus_volume_db(bus, _master_db + DUCK_DB)
	_view.visible = true
	Sfx.play("weapon_switch", -10.0)
	opened.emit()


func resume() -> void:
	if not is_open:
		return
	_close()
	# Capture one frame later so the click on RESUME can't also fire the gun.
	await get_tree().process_frame
	if not is_open:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


## Activates the item at [param index].
func choose(index: int) -> void:
	match index:
		0:
			resume()
		1:
			_close()
			var main: Main = get_tree().current_scene as Main
			if main != null:
				main.restart()
			else:
				Surge.reset()
				get_tree().reload_current_scene()
		2:
			get_tree().quit()


func _close() -> void:
	is_open = false
	_view.visible = false
	if is_instance_valid(_scene):
		_scene.process_mode = _scene_mode
	_scene = null
	get_tree().paused = false
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Master"), _master_db)
	Input.mouse_mode = _mouse_mode if _mouse_mode != Input.MOUSE_MODE_CAPTURED else Input.MOUSE_MODE_VISIBLE
	closed.emit()


func _move(step: int) -> void:
	selected = posmod(selected + step, ITEMS.size())
	Sfx.play("weapon_switch", -14.0)


func _process(_delta: float) -> void:
	if is_open:
		_view.queue_redraw()


func _on_gui_input(event: InputEvent) -> void:
	var i: int = _row_at(_view.get_local_mouse_position())
	if event is InputEventMouseMotion and i >= 0 and i != selected:
		selected = i
	elif event is InputEventMouseButton and event.pressed \
			and (event as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT and i >= 0:
		selected = i
		choose(i)


func _panel_rect() -> Rect2:
	var view: Vector2 = _view.size
	var h: float = 120.0 + ITEMS.size() * ROW_H + 50.0
	return Rect2(Vector2((view.x - PANEL_W) * 0.5, (view.y - h) * 0.5), Vector2(PANEL_W, h))


func _row_rect(i: int) -> Rect2:
	var p: Rect2 = _panel_rect()
	return Rect2(p.position + Vector2(24.0, 100.0 + i * ROW_H), Vector2(PANEL_W - 48.0, ROW_H - 10.0))


func _row_at(at: Vector2) -> int:
	for i: int in ITEMS.size():
		if _row_rect(i).has_point(at):
			return i
	return -1


func _draw_view() -> void:
	var font: Font = ThemeDB.fallback_font
	_view.draw_rect(Rect2(Vector2.ZERO, _view.size), Color(0.0, 0.0, 0.02, 0.6), true)
	var p: Rect2 = _panel_rect()
	_view.draw_rect(p, Color(0.02, 0.02, 0.05, 0.92), true)
	_view.draw_rect(p, Color(ACCENT, 0.75), false, 2.0)
	_view.draw_rect(Rect2(p.position, Vector2(p.size.x, 4.0)), Color(ACCENT, 0.95), true)
	_view.draw_string(font, Vector2(p.position.x, p.position.y + 62.0), "PAUSED", HORIZONTAL_ALIGNMENT_CENTER,
		PANEL_W, 38, ACCENT * 1.2)
	for i: int in ITEMS.size():
		var r: Rect2 = _row_rect(i)
		var sel: bool = i == selected
		if sel:
			_view.draw_rect(r, Color(ACCENT, 0.14), true)
			_view.draw_rect(r, Color(ACCENT, 0.8), false, 1.5)
			_view.draw_rect(Rect2(r.position, Vector2(4.0, r.size.y)), ACCENT, true)
		_view.draw_string(font, Vector2(r.position.x, r.position.y + 32.0), ITEMS[i], HORIZONTAL_ALIGNMENT_CENTER,
			r.size.x, 22, Color(1, 1, 1, 0.95 if sel else 0.6))
	_view.draw_string(font, Vector2(p.position.x, p.end.y - 22.0), "[W/S] choose     [E] select     [ESC] resume",
		HORIZONTAL_ALIGNMENT_CENTER, PANEL_W, 15, Color(1, 1, 1, 0.5))
