class_name Hud
extends CanvasLayer
## HUD: crosshair, Surge meter bar, Surge screen effect. See docs/specs/03-surge.md.

@export var bar_size: Vector2 = Vector2(360.0, 6.0)
@export var bar_bottom_margin: float = 64.0
@export var bar_color: Color = Color(0.35, 0.85, 1.0)
@export var bar_active_color: Color = Color(0.9, 0.95, 1.0)
@export var bar_locked_color: Color = Color(1.0, 0.2, 0.75)

@export var hit_marker_time: float = 0.12
@export var kill_marker_time: float = 0.25
@export var kill_color: Color = Color(1.0, 0.3, 0.8)
## Hit marker colour when the shot landed on shoot-off armour (docs/specs/13).
@export var armor_color: Color = Color(0.45, 0.8, 1.0)

var _ammo: int = 0
var _mag_size: int = 0
var _marker_until_usec: int = 0
var _marker_kill: bool = false
var _marker_head: bool = false
var _marker_armor: bool = false
var _marker_armor_broke: bool = false
var _armor_hit_frame: int = -1
var _armor_broke: bool = false
var _health: float = 100.0
var _max_health: float = 100.0
var _damage_flash: float = 0.0
var _damage_from: Vector3 = Vector3.ZERO
var _damage_until_usec: int = 0
var _wave: int = 0
var _wave_total: int = 0
var _banner_until_usec: int = 0
var _banner_text: String = ""
var _banner_color: Color = Color.WHITE
var _message: String = ""
var _sub_message: String = ""
var _last_usec: int = 0
var _objective: String = ""
var _has_waypoint: bool = false
var _waypoint: Vector3 = Vector3.ZERO
var _objective_flash_until_usec: int = 0
var _end_title: String = ""
var _end_subtitle: String = ""
var _end_start_usec: int = -1
var _combat_ui: bool = true
var _hint: String = ""
var _hint_usec: int = 0
var _tut_title: String = ""
var _tut_keys: String = ""
var _tut_start_usec: int = 0
var _tut_until_usec: int = 0

@onready var _screen_fx: ColorRect = %ScreenFX
@onready var _overlay: Control = %Overlay
@onready var _fx_material: ShaderMaterial = _screen_fx.material as ShaderMaterial
@onready var _damage_fx: ColorRect = %DamageFX
@onready var _damage_material: ShaderMaterial = _damage_fx.material as ShaderMaterial


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_overlay.draw.connect(_draw_overlay)
	GameEvents.ammo_changed.connect(_on_ammo_changed)
	GameEvents.hit_confirmed.connect(_on_hit_confirmed)
	GameEvents.armor_hit.connect(_on_armor_hit)
	GameEvents.player_health_changed.connect(_on_health_changed)
	GameEvents.player_damaged.connect(_on_player_damaged)
	GameEvents.player_died.connect(_on_player_died)
	GameEvents.wave_changed.connect(_on_wave_changed)
	GameEvents.encounter_cleared.connect(_on_encounter_cleared)
	GameEvents.area_entered.connect(_on_area_entered)
	GameEvents.objective_changed.connect(_on_objective_changed)
	GameEvents.combat_hud_visible.connect(func(v: bool) -> void: _combat_ui = v)
	GameEvents.mission_complete.connect(_on_mission_complete)
	GameEvents.tutorial_shown.connect(func(title: String, keys: String, seconds: float) -> void:
		_tut_title = title
		_tut_keys = keys
		_tut_start_usec = Time.get_ticks_usec()
		_tut_until_usec = _tut_start_usec + int(seconds * 1_000_000.0))
	GameEvents.action_hint.connect(func(t: String) -> void:
		_hint = t
		_hint_usec = Time.get_ticks_usec())
	_last_usec = Time.get_ticks_usec()


func _on_health_changed(health: float, max_health: float) -> void:
	_health = health
	_max_health = max_health


func _on_player_damaged(amount: float, from_position: Vector3) -> void:
	_damage_flash = clampf(_damage_flash + amount / 25.0, 0.0, 1.0)
	_damage_from = from_position
	_damage_until_usec = Time.get_ticks_usec() + 1_000_000


func _on_player_died() -> void:
	_message = "YOU DIED"
	_sub_message = "restarting..."


func _on_wave_changed(wave: int, total: int) -> void:
	_wave = wave
	_wave_total = total
	if total <= 1:
		return  # one group per area (DECISIONS #31): no wave banner
	_banner_text = "WAVE %d / %d" % [wave, total]
	_banner_color = Color.WHITE
	_banner_until_usec = Time.get_ticks_usec() + 2_000_000


func _on_encounter_cleared() -> void:
	_wave = 0
	_banner_text = "AREA CLEAR"
	_banner_color = Color(1, 1, 1)
	_banner_until_usec = Time.get_ticks_usec() + 2_500_000


func _on_objective_changed(text: String, has_waypoint: bool, waypoint: Vector3) -> void:
	_objective = text
	_has_waypoint = has_waypoint
	_waypoint = waypoint
	_objective_flash_until_usec = Time.get_ticks_usec() + 1_200_000


func _on_mission_complete(title: String, subtitle: String) -> void:
	_end_title = title
	_end_subtitle = subtitle
	_end_start_usec = Time.get_ticks_usec()


func _on_area_entered(area_name: String, color: Color) -> void:
	if _wave > 0:
		return  # don't cover the wave banner mid-fight
	_banner_text = area_name.to_upper()
	_banner_color = color
	_banner_until_usec = Time.get_ticks_usec() + 2_200_000


func _on_ammo_changed(in_mag: int, mag_size: int) -> void:
	_ammo = in_mag
	_mag_size = mag_size


func _on_hit_confirmed(is_kill: bool, is_headshot: bool) -> void:
	var t: float = kill_marker_time if is_kill else hit_marker_time
	_marker_until_usec = Time.get_ticks_usec() + int(t * 1_000_000.0)
	_marker_kill = is_kill
	_marker_head = is_headshot
	# armor_hit fires inside the same shot, just before hit_confirmed.
	_marker_armor = _armor_hit_frame == Engine.get_process_frames() and not is_kill
	_marker_armor_broke = _marker_armor and _armor_broke


func _on_armor_hit(broke: bool) -> void:
	_armor_hit_frame = Engine.get_process_frames()
	_armor_broke = broke


func _process(_delta: float) -> void:
	var now: int = Time.get_ticks_usec()
	var real_delta: float = minf((now - _last_usec) / 1_000_000.0, 0.1)
	_last_usec = now
	_damage_flash = maxf(_damage_flash - real_delta * 1.6, 0.0)
	var low: float = clampf(1.0 - _health / (_max_health * 0.5), 0.0, 1.0) * 0.55
	var dmg_intensity: float = maxf(_damage_flash * 0.8, low)
	_damage_fx.visible = dmg_intensity > 0.001
	_damage_material.set_shader_parameter("intensity", dmg_intensity)
	var blend: float = Surge.blend
	_screen_fx.visible = blend > 0.001
	_fx_material.set_shader_parameter("intensity", blend)
	_overlay.queue_redraw()


func _draw_overlay() -> void:
	var view: Vector2 = _overlay.size
	var centre: Vector2 = view * 0.5
	if not _combat_ui:
		_draw_story_ui(view)
		return

	# Crosshair: dot + four short ticks.
	var ch: Color = Color(1, 1, 1, 0.85)
	_overlay.draw_circle(centre, 2.0, ch)
	for dir: Vector2 in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
		_overlay.draw_line(centre + dir * 7.0, centre + dir * 13.0, ch, 2.0, true)

	# Action hint under the crosshair ("X  EXECUTE", spec 21): pulses gently.
	if _hint != "":
		var pulse: float = 0.75 + 0.25 * sin(float(Time.get_ticks_usec() - _hint_usec) / 1_000_000.0 * 7.0)
		var warn: bool = _hint.begins_with("ARMOURED")
		var hc: Color = Color(1.0, 0.45, 0.4) if warn else Color(0.75, 1.0, 1.0)
		_overlay.draw_string(ThemeDB.fallback_font, Vector2(0.0, centre.y + 58.0), _hint,
			HORIZONTAL_ALIGNMENT_CENTER, view.x, 20, Color(hc, 0.95 * pulse))

	# Hit marker (real time, so it reads the same during Surge).
	if Time.get_ticks_usec() < _marker_until_usec:
		var mc: Color = kill_color if _marker_kill else (armor_color if _marker_armor else Color.WHITE)
		var inner: float = 10.0 if not _marker_kill else 12.0
		var outer: float = 18.0 if not _marker_kill else 26.0
		if _marker_armor_broke:
			outer = 24.0
		var w: float = 3.0 if _marker_head or _marker_kill or _marker_armor_broke else 2.0
		for d: Vector2 in [Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]:
			var n: Vector2 = d.normalized()
			_overlay.draw_line(centre + n * inner, centre + n * outer, mc, w, true)

	# Damage direction arc around the crosshair.
	var now_usec: int = Time.get_ticks_usec()
	if now_usec < _damage_until_usec:
		var cam: Camera3D = get_viewport().get_camera_3d()
		if cam != null:
			var local: Vector3 = cam.global_basis.inverse() * (_damage_from - cam.global_position)
			var ang: float = atan2(local.x, -local.z) - PI * 0.5  # 0 = screen up
			var a: float = float(_damage_until_usec - now_usec) / 1_000_000.0
			_overlay.draw_arc(centre, 70.0, ang - 0.35, ang + 0.35, 16, Color(1.0, 0.25, 0.5, a), 5.0, true)

	# Health bar (bottom left).
	var font_h: Font = ThemeDB.fallback_font
	var hb_origin: Vector2 = Vector2(60.0, view.y - bar_bottom_margin)
	var hb_size: Vector2 = Vector2(260.0, 8.0)
	var hb_frame: Rect2 = Rect2(hb_origin, hb_size).grow(3.0)
	var frac: float = clampf(_health / _max_health, 0.0, 1.0)
	var hcol: Color = Color(0.95, 0.95, 1.0).lerp(Color(1.0, 0.25, 0.5), 1.0 - frac)
	_overlay.draw_rect(hb_frame, Color(0, 0, 0, 0.55), true)
	_overlay.draw_rect(hb_frame, Color(hcol, 0.7), false, 1.5)
	_overlay.draw_rect(Rect2(hb_origin, Vector2(hb_size.x * frac, hb_size.y)), hcol, true)
	_overlay.draw_string(font_h, Vector2(hb_origin.x, hb_frame.position.y - 8.0), "HEALTH  %d" % ceili(_health),
		HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(hcol, 0.9))

	# Banner (wave start, area clear, area name) and the wave counter.
	if now_usec < _banner_until_usec and _banner_text != "":
		var fade: float = clampf(float(_banner_until_usec - now_usec) / 400_000.0, 0.0, 1.0)
		_overlay.draw_string(font_h, Vector2(0.0, view.y * 0.22), _banner_text,
			HORIZONTAL_ALIGNMENT_CENTER, view.x, 48, Color(_banner_color, 0.95 * fade))
	if _wave > 0:
		var enemies_left: int = get_tree().get_nodes_in_group("enemies").filter(
			func(n: Node) -> bool: return not n.is_queued_for_deletion()).size()
		_overlay.draw_string(font_h, Vector2(0.0, 52.0), ("WAVE %d/%d   ·   %d LEFT" % [_wave, _wave_total, enemies_left]) if _wave_total > 1 else "%d LEFT" % enemies_left,
			HORIZONTAL_ALIGNMENT_CENTER, view.x, 18, Color(1, 1, 1, 0.8))

	# Objective (top left) and waypoint marker.
	if _objective != "":
		var flash: float = 1.0 if now_usec < _objective_flash_until_usec and (now_usec / 150_000) % 2 == 0 else 0.0
		var oc: Color = Color(0.45, 0.85, 1.0).lerp(Color.WHITE, flash)
		_overlay.draw_string(font_h, Vector2(60.0, 70.0), "OBJECTIVE", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color(oc, 0.7))
		_overlay.draw_string(font_h, Vector2(60.0, 96.0), _objective, HORIZONTAL_ALIGNMENT_LEFT, -1, 22, Color(oc, 0.95))
	if _has_waypoint and _objective != "":
		_draw_waypoint(view, font_h)

	# Tutorial card (top centre): slides in, holds, fades.
	if now_usec < _tut_until_usec and _tut_title != "":
		_draw_tutorial(view, font_h, now_usec)

	# Centre message (death / clear).
	if _message != "":
		_overlay.draw_string(font_h, Vector2(0.0, view.y * 0.4), _message,
			HORIZONTAL_ALIGNMENT_CENTER, view.x, 64, Color(1, 1, 1, 0.95))
		_overlay.draw_string(font_h, Vector2(0.0, view.y * 0.4 + 44.0), _sub_message,
			HORIZONTAL_ALIGNMENT_CENTER, view.x, 20, Color(1, 1, 1, 0.7))

	# End card: fade to black, title, subtitle.
	if _end_start_usec > 0:
		var k: float = clampf(float(now_usec - _end_start_usec) / 1_500_000.0, 0.0, 1.0)
		_overlay.draw_rect(Rect2(Vector2.ZERO, view), Color(0, 0, 0, k), true)
		var tk: float = clampf(float(now_usec - _end_start_usec - 1_200_000) / 800_000.0, 0.0, 1.0)
		_overlay.draw_string(font_h, Vector2(0.0, view.y * 0.45), _end_title,
			HORIZONTAL_ALIGNMENT_CENTER, view.x, 72, Color(1, 1, 1, tk))
		_overlay.draw_string(font_h, Vector2(0.0, view.y * 0.45 + 52.0), _end_subtitle,
			HORIZONTAL_ALIGNMENT_CENTER, view.x, 22, Color(0.45, 0.85, 1.0, tk * 0.9))
		_overlay.draw_string(font_h, Vector2(0.0, view.y * 0.45 + 92.0), "press Enter to continue",
			HORIZONTAL_ALIGNMENT_CENTER, view.x, 16, Color(1, 1, 1, tk * 0.6))
		return

	# Ammo (bottom right).
	var font_a: Font = ThemeDB.fallback_font
	var ars: Arsenal = get_tree().get_first_node_in_group("arsenal") as Arsenal
	if ars == null or ars.current_weapon() != null:  # unarmed (claw only): no ammo readout
		var ammo_text: String = "%d / %d" % [_ammo, _mag_size]
		var ammo_col: Color = Color(1, 1, 1, 0.9) if _ammo > 0 else kill_color
		_overlay.draw_string(font_a, Vector2(view.x - 220.0, view.y - bar_bottom_margin + 6.0), ammo_text,
			HORIZONTAL_ALIGNMENT_RIGHT, 160.0, 28, ammo_col)
	_draw_arsenal(view, font_a)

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
	_overlay.draw_string(font, Vector2(origin.x, frame.position.y - 8.0), "SURGE  [RMB]",
		HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(col, 0.9))


func _draw_waypoint(view: Vector2, font: Font) -> void:
	var cam: Camera3D = get_viewport().get_camera_3d()
	if cam == null:
		return
	var margin: float = 48.0
	var behind: bool = cam.is_position_behind(_waypoint)
	var local: Vector3 = cam.global_transform.affine_inverse() * _waypoint
	var p: Vector2
	if absf(local.z) < 0.05:
		# On the camera's view plane: unproject is undefined, so point at the edge.
		var dir2: Vector2 = Vector2(local.x, -local.y)
		p = view * 0.5 + (dir2.normalized() if dir2.length() > 0.001 else Vector2.DOWN) * view.length()
		behind = false
	else:
		p = cam.unproject_position(_waypoint)
		if behind:
			p = view - p  # mirror so the marker points the right way
	var on_screen: bool = not behind and Rect2(Vector2(margin, margin), view - Vector2(margin, margin) * 2.0).has_point(p)
	if not on_screen:
		var c: Vector2 = view * 0.5
		var d: Vector2 = (p - c)
		if d.length() < 0.001:
			d = Vector2.DOWN
		var scale_x: float = (view.x * 0.5 - margin) / maxf(absf(d.x), 0.001)
		var scale_y: float = (view.y * 0.5 - margin) / maxf(absf(d.y), 0.001)
		p = c + d * minf(scale_x, scale_y)
	var col: Color = Color(0.45, 0.85, 1.0, 0.95)
	var s: float = 9.0
	var pts: PackedVector2Array = PackedVector2Array([p + Vector2(0, -s), p + Vector2(s, 0), p + Vector2(0, s), p + Vector2(-s, 0), p + Vector2(0, -s)])
	_overlay.draw_polyline(pts, col, 2.0, true)
	_overlay.draw_circle(p, 2.5, col)
	var player: Node3D = get_tree().get_first_node_in_group("player") as Node3D
	if player != null:
		var dist: int = roundi(player.global_position.distance_to(_waypoint))
		_overlay.draw_string(font, p + Vector2(-30, 26), "%d m" % dist, HORIZONTAL_ALIGNMENT_CENTER, 60.0, 14, col)


## Weapon name above the ammo; grenades and the blade cooldown below it (spec 19).
func _draw_arsenal(view: Vector2, font: Font) -> void:
	var arsenal: Arsenal = get_tree().get_first_node_in_group("arsenal") as Arsenal
	if arsenal == null or not arsenal.is_visible_in_tree():
		return
	var accent: Color = Color(0.45, 0.85, 1.0)
	var right: float = view.x - 60.0
	var w: Weapon = arsenal.current_weapon()
	if w != null:
		var slot: String = "%d  %s" % [arsenal.current_index() + 1, w.weapon_name]
		_overlay.draw_string(font, Vector2(right - 260.0, view.y - bar_bottom_margin - 26.0), slot,
			HORIZONTAL_ALIGNMENT_RIGHT, 260.0, 14, Color(accent, 0.85))
	var row_y: float = view.y - bar_bottom_margin + 26.0
	# Grenades: one diamond each, then the key.
	var count: int = arsenal.grenade_count()
	var gx: float = right - 14.0
	_overlay.draw_string(font, Vector2(gx, row_y + 5.0), "G", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color(1, 1, 1, 0.6))
	gx -= 14.0
	for i: int in maxi(count, 1):
		var c: Vector2 = Vector2(gx - i * 15.0, row_y)
		var pts: PackedVector2Array = PackedVector2Array([c + Vector2(0, -6), c + Vector2(5, 0), c + Vector2(0, 6), c + Vector2(-5, 0)])
		if count > 0:
			_overlay.draw_colored_polygon(pts, Color(1.0, 0.45, 0.4, 0.9))
		pts.append(pts[0])
		_overlay.draw_polyline(pts, Color(1.0, 0.45, 0.4, 0.9 if count > 0 else 0.35), 1.5, true)
	# Blade: label plus a bar that fills over the cooldown.
	var bx: float = gx - maxi(count, 1) * 15.0 - 110.0
	var ready: float = arsenal.melee_ready_fraction()
	var bc: Color = Color.WHITE if ready >= 1.0 else accent
	_overlay.draw_string(font, Vector2(bx, row_y + 5.0), "CLAW [V]", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color(bc, 0.8))
	var bar: Rect2 = Rect2(Vector2(bx, row_y + 9.0), Vector2(62.0, 2.0))
	_overlay.draw_rect(bar, Color(1, 1, 1, 0.15), true)
	_overlay.draw_rect(Rect2(bar.position, Vector2(bar.size.x * ready, bar.size.y)), Color(bc, 0.85), true)


func _draw_tutorial(view: Vector2, font: Font, now_usec: int) -> void:
	var t_in: float = clampf(float(now_usec - _tut_start_usec) / 250_000.0, 0.0, 1.0)
	var t_out: float = clampf(float(_tut_until_usec - now_usec) / 400_000.0, 0.0, 1.0)
	var a: float = minf(t_in, t_out)
	var accent: Color = Color(0.45, 0.85, 1.0)
	var w: float = maxf(font.get_string_size(_tut_title, HORIZONTAL_ALIGNMENT_LEFT, -1, 20).x,
		font.get_string_size(_tut_keys, HORIZONTAL_ALIGNMENT_LEFT, -1, 17).x) + 56.0
	var h: float = 76.0 if _tut_keys != "" else 48.0
	var top: float = 118.0 - (1.0 - t_in) * 12.0
	var r: Rect2 = Rect2(Vector2((view.x - w) * 0.5, top), Vector2(w, h))
	_overlay.draw_rect(r, Color(0.02, 0.02, 0.05, 0.72 * a), true)
	_overlay.draw_rect(r, Color(accent, 0.6 * a), false, 1.5)
	_overlay.draw_rect(Rect2(r.position, Vector2(3.0, h)), Color(accent, 0.95 * a), true)
	_overlay.draw_string(font, Vector2(r.position.x, top + 30.0), _tut_title, HORIZONTAL_ALIGNMENT_CENTER, w, 20,
		Color(1, 1, 1, 0.95 * a))
	if _tut_keys != "":
		_overlay.draw_string(font, Vector2(r.position.x, top + 58.0), _tut_keys, HORIZONTAL_ALIGNMENT_CENTER, w, 17,
			Color(accent, 0.95 * a))


## Story scenes: only the objective line and waypoint.
func _draw_story_ui(view: Vector2) -> void:
	var font: Font = ThemeDB.fallback_font
	if _objective != "":
		var oc: Color = Color(1.0, 0.9, 0.5)
		_overlay.draw_string(font, Vector2(60.0, 96.0), _objective, HORIZONTAL_ALIGNMENT_LEFT, -1, 22, Color(oc, 0.9))
		if _has_waypoint:
			_draw_waypoint(view, font)
