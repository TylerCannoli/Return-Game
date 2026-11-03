class_name ShopUI
extends CanvasLayer
## The shop screen (spec 22): a neon panel listing a shop's items with prices. The
## world pauses while it is open. Keyboard: W/S or arrows to pick, E/Enter/Space to
## buy, Esc/Tab to leave. Mouse: hover picks, click buys, click outside leaves.
## Built in code; open one with [method open_shop].

signal closed

const ROW_H: float = 66.0
const PANEL_W: float = 780.0

var shop_id: String = ""
var title: String = "SHOP"
var greeting: String = ""
var accent: Color = Color(0.45, 0.85, 1.0)
var selected: int = 0

var _items: Array = []
var _arsenal: Arsenal
var _view: Control
var _message: String = ""
var _message_good: bool = true
var _message_usec: int = 0
var _was_paused: bool = false
var _opened_usec: int = 0


## Opens the screen for [param shop] (a ShopCatalog.SHOPS key) under [param parent].
static func open_shop(parent: Node, shop: String, shop_title: String, line: String, color: Color) -> ShopUI:
	var ui: ShopUI = ShopUI.new()
	ui.shop_id = shop
	ui.title = shop_title
	ui.greeting = line
	ui.accent = color
	parent.add_child(ui)
	return ui


func _ready() -> void:
	layer = 20
	process_mode = Node.PROCESS_MODE_ALWAYS
	_items = ShopCatalog.SHOPS.get(shop_id, [])
	_arsenal = get_tree().get_first_node_in_group("arsenal") as Arsenal
	_view = Control.new()
	_view.set_anchors_preset(Control.PRESET_FULL_RECT)
	_view.mouse_filter = Control.MOUSE_FILTER_STOP
	_view.draw.connect(_draw_view)
	_view.gui_input.connect(_on_gui_input)
	add_child(_view)
	_was_paused = get_tree().paused
	get_tree().paused = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	Story.set_prompt("")
	_opened_usec = Time.get_ticks_usec()
	Sfx.play("weapon_switch", -8.0)


func close() -> void:
	if is_queued_for_deletion():
		return
	get_tree().paused = _was_paused
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	closed.emit()
	queue_free()


## Buys the item at [param index]. Returns true on success.
func buy(index: int) -> bool:
	if index < 0 or index >= _items.size():
		return false
	var id: String = _items[index]
	var why: String = ShopCatalog.block_reason(id, shop_id, _arsenal)
	if why != "" or not ShopCatalog.buy(id, shop_id, _arsenal):
		_flash(why if why != "" else "CAN'T BUY", false)
		Sfx.play("dry_fire", -6.0)
		return false
	var it: Dictionary = ShopCatalog.item(id)
	var verb: String = {"weapon": "BOUGHT", "ammo": "REFILLED", "bionic": "INSTALLED"}.get(String(it["kind"]), "BOUGHT")
	_flash("%s  %s" % [verb, it["name"]], true)
	Sfx.play("pickup", -4.0)
	return true


func _flash(text: String, good: bool) -> void:
	_message = text
	_message_good = good
	_message_usec = Time.get_ticks_usec()


func _process(_delta: float) -> void:
	_view.queue_redraw()


func _unhandled_input(event: InputEvent) -> void:
	if Time.get_ticks_usec() - _opened_usec < 150_000:
		return  # the E that opened it
	if event.is_action_pressed("ui_cancel") or (event is InputEventKey and event.pressed and not event.echo
			and (event as InputEventKey).keycode == KEY_TAB):
		close()
	elif event.is_action_pressed("move_forward") or event.is_action_pressed("ui_up"):
		_move(-1)
	elif event.is_action_pressed("move_back") or event.is_action_pressed("ui_down"):
		_move(1)
	elif event.is_action_pressed("interact") or event.is_action_pressed("ui_accept"):
		buy(selected)
	else:
		return
	get_viewport().set_input_as_handled()


func _move(step: int) -> void:
	if _items.is_empty():
		return
	selected = posmod(selected + step, _items.size())
	Sfx.play("weapon_switch", -14.0)


func _on_gui_input(event: InputEvent) -> void:
	var i: int = _row_at(_view.get_local_mouse_position())
	if event is InputEventMouseMotion and i >= 0:
		selected = i
	elif event is InputEventMouseButton and event.pressed and (event as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT:
		if i >= 0:
			selected = i
			buy(i)
		elif not _panel_rect().has_point(_view.get_local_mouse_position()):
			close()


func _panel_rect() -> Rect2:
	var view: Vector2 = _view.size
	var h: float = 150.0 + _items.size() * ROW_H + 70.0
	return Rect2(Vector2((view.x - PANEL_W) * 0.5, (view.y - h) * 0.5), Vector2(PANEL_W, h))


func _row_rect(i: int) -> Rect2:
	var p: Rect2 = _panel_rect()
	return Rect2(p.position + Vector2(24.0, 132.0 + i * ROW_H), Vector2(PANEL_W - 48.0, ROW_H - 8.0))


func _row_at(at: Vector2) -> int:
	for i: int in _items.size():
		if _row_rect(i).has_point(at):
			return i
	return -1


func _draw_view() -> void:
	var font: Font = ThemeDB.fallback_font
	var view: Vector2 = _view.size
	_view.draw_rect(Rect2(Vector2.ZERO, view), Color(0.0, 0.0, 0.02, 0.55), true)
	var p: Rect2 = _panel_rect()
	_view.draw_rect(p, Color(0.02, 0.02, 0.05, 0.92), true)
	_view.draw_rect(p, Color(accent, 0.75), false, 2.0)
	_view.draw_rect(Rect2(p.position, Vector2(p.size.x, 4.0)), Color(accent, 0.95), true)
	var x: float = p.position.x + 32.0
	_view.draw_string(font, Vector2(x, p.position.y + 54.0), title, HORIZONTAL_ALIGNMENT_LEFT, -1, 34, accent * 1.2)
	_view.draw_string(font, Vector2(x, p.position.y + 86.0), greeting, HORIZONTAL_ALIGNMENT_LEFT, PANEL_W - 64.0, 17,
		Color(1, 1, 1, 0.7))
	var cred: String = "%d CRED" % Progression.cred
	_view.draw_string(font, Vector2(p.end.x - 232.0, p.position.y + 54.0), cred, HORIZONTAL_ALIGNMENT_RIGHT, 200.0, 26,
		Color(1.0, 0.85, 0.35))
	if ShopCatalog.SHOPS.get(shop_id, []).has("rifle") and Progression.has_flag(ShopCatalog.DISCOUNT_FLAG):
		_view.draw_string(font, Vector2(p.end.x - 232.0, p.position.y + 82.0), "JUNO'S DISCOUNT -20%",
			HORIZONTAL_ALIGNMENT_RIGHT, 200.0, 14, Color(0.5, 1.0, 0.6, 0.9))
	for i: int in _items.size():
		_draw_row(font, i)
	# Footer: last message, then the keys.
	var fy: float = p.end.y - 26.0
	var age: float = (Time.get_ticks_usec() - _message_usec) / 1_000_000.0
	if _message != "" and age < 2.5:
		var mc: Color = Color(0.5, 1.0, 0.6) if _message_good else Color(1.0, 0.4, 0.4)
		_view.draw_string(font, Vector2(x, fy - 30.0), _message, HORIZONTAL_ALIGNMENT_LEFT, -1, 18,
			Color(mc, clampf(2.5 - age, 0.0, 1.0)))
	_view.draw_string(font, Vector2(x, fy), "[W/S] choose     [E] buy     [ESC] leave", HORIZONTAL_ALIGNMENT_LEFT, -1, 15,
		Color(1, 1, 1, 0.5))


func _draw_row(font: Font, i: int) -> void:
	var id: String = _items[i]
	var it: Dictionary = ShopCatalog.item(id)
	var r: Rect2 = _row_rect(i)
	var sel: bool = i == selected
	var why: String = ShopCatalog.block_reason(id, shop_id, _arsenal)
	var done: bool = why == "OWNED" or why == "INSTALLED"
	if sel:
		_view.draw_rect(r, Color(accent, 0.14), true)
		_view.draw_rect(r, Color(accent, 0.8), false, 1.5)
		_view.draw_rect(Rect2(r.position, Vector2(4.0, r.size.y)), accent, true)
	var name_col: Color = Color(1, 1, 1, 0.4) if done else Color(1, 1, 1, 0.95)
	_view.draw_string(font, r.position + Vector2(20.0, 26.0), String(it["name"]), HORIZONTAL_ALIGNMENT_LEFT, -1, 21, name_col)
	_view.draw_string(font, r.position + Vector2(20.0, 48.0), String(it["desc"]), HORIZONTAL_ALIGNMENT_LEFT,
		r.size.x - 200.0, 15, Color(1, 1, 1, 0.55))
	var right: String = why if done else "%d CRED" % ShopCatalog.price(id, shop_id)
	var rc: Color = Color(0.5, 1.0, 0.6, 0.7) if done else (Color(1.0, 0.4, 0.4) if why == "NO CRED" else Color(1.0, 0.85, 0.35))
	_view.draw_string(font, Vector2(r.end.x - 180.0, r.position.y + 36.0), right, HORIZONTAL_ALIGNMENT_RIGHT, 160.0, 20, rc)
