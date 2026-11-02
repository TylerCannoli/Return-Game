@tool
class_name KitBuilding
extends NeonBox
## A NeonBox (simple box collision, silhouette lines, line_color) dressed with
## modular facade pieces from the building kit: windows, ledges, balconies, AC
## units, pipes, fire escapes, shopfronts, parapets, roof props, interior trim.
## The layout is deterministic for size + style + seed. StaticBatcher merges the
## pieces into per-cell MultiMeshes; unbatched, the building draws its own.
## See docs/specs/14-building-kit.md.

enum Style { TENEMENT, SHOP, TOWER, WAREHOUSE, HOUSE, WALL, INTERIOR }

const FACE_POS_Z: int = 1
const FACE_NEG_Z: int = 2
const FACE_POS_X: int = 4
const FACE_NEG_X: int = 8
const BAY: float = 2.0
const FLOOR_H: float = 3.0
const MIN_MARGIN: float = 0.3
## Kit lines are a little dimmer than the box silhouette, so the shape reads first.
const DETAIL_DIM: float = 0.8
const KIT_PREFIX: String = "_Kit"
const GLOW_SCALE: Dictionary = {
	&"WinLit": 0.5, &"WinLitBlind": 0.5, &"WinBandLit": 0.32, &"ShopOpen": 0.55,
	&"ShopShutter": 0.9, &"Lobby": 0.3, &"DoorBay": 1.0, &"Awning": 1.0,
	&"SignBracket": 1.0, &"Antenna": 1.6, &"TrimLight": 0.8,
}
const WINDOWS: Array[StringName] = [&"WinPlain", &"WinMullion", &"WinShutter"]


## One kit piece in building-local space (origin at the box's base centre).
class Placement:
	var piece: StringName
	var xform: Transform3D
	var color: Color  ## line colour (sRGB)
	var glow: Color  ## glow colour (sRGB, pre-scaled)

	func _init(p: StringName, x: Transform3D, c: Color, g: Color) -> void:
		piece = p
		xform = x
		color = c
		glow = g


@export var kit_style: Style = Style.TENEMENT:
	set(value):
		kit_style = value
		_rebuild_kit()
## Faces to dress: 1 = +Z, 2 = -Z, 4 = +X, 8 = -X.
@export_flags("+Z", "-Z", "+X", "-X") var kit_faces: int = 15:
	set(value):
		kit_faces = value
		_rebuild_kit()
@export var kit_seed: int = 0:
	set(value):
		kit_seed = value
		_rebuild_kit()
## Glow colour for lit windows and signs. Alpha 0 = derived from line_color.
@export var accent_color: Color = Color(0, 0, 0, 0):
	set(value):
		accent_color = value
		_rebuild_kit()
@export_range(0.0, 1.0, 0.05) var lit_ratio: float = 0.25:
	set(value):
		lit_ratio = value
		_rebuild_kit()
## Roof props (water tanks, antennas, AC boxes) and parapets.
@export var kit_roof: bool = true:
	set(value):
		kit_roof = value
		_rebuild_kit()
## Optional second layout on other faces (e.g. a shell wall: INTERIOR trim inside,
## a facade outside). 0 = none.
@export var outer_style: Style = Style.WALL:
	set(value):
		outer_style = value
		_rebuild_kit()
@export_flags("+Z", "-Z", "+X", "-X") var outer_faces: int = 0:
	set(value):
		outer_faces = value
		_rebuild_kit()
## Along-face range (x0, x1, top height) kept clear of pieces on every dressed face
## (e.g. a big door box in front of the wall). x0 >= x1 = none.
@export var kit_clear: Vector3 = Vector3.ZERO:
	set(value):
		kit_clear = value
		_rebuild_kit()

## Set by StaticBatcher: the batch draws this building's pieces.
var kit_batched: bool = false
var _kit_pending: bool = false


func _rebuild() -> void:
	super._rebuild()
	_rebuild_kit()


## Called by StaticBatcher once it has taken over this building's pieces.
func mark_kit_batched() -> void:
	kit_batched = true
	_clear_kit()


func _rebuild_kit() -> void:
	if not is_node_ready():
		return
	if Engine.is_editor_hint():
		_build_own_kit()
	elif not _kit_pending:
		_kit_pending = true
		_build_if_unbatched.call_deferred()


func _build_if_unbatched() -> void:
	# Give a StaticBatcher one frame to claim the pieces first.
	await get_tree().process_frame
	_kit_pending = false
	if not kit_batched and is_inside_tree():
		_build_own_kit()


func _build_own_kit() -> void:
	_clear_kit()
	var by_piece: Dictionary = {}  # StringName -> [Array[Transform3D], PackedColorArray, PackedColorArray]
	for p: Placement in get_kit_placements():
		if not by_piece.has(p.piece):
			var xs: Array[Transform3D] = []
			by_piece[p.piece] = [xs, PackedColorArray(), PackedColorArray()]
		var e: Array = by_piece[p.piece]
		(e[0] as Array).append(p.xform)
		var cs: PackedColorArray = e[1]
		cs.append(p.color.srgb_to_linear())
		e[1] = cs
		var gs: PackedColorArray = e[2]
		gs.append(p.glow.srgb_to_linear())
		e[2] = gs
	for piece: StringName in by_piece:
		var e: Array = by_piece[piece]
		var mmi: MultiMeshInstance3D = KitLibrary.make_instance(piece, e[0], e[1], e[2])
		if mmi != null:
			mmi.name = KIT_PREFIX + String(piece)
			add_child(mmi, false, Node.INTERNAL_MODE_FRONT)


func _clear_kit() -> void:
	for child: Node in get_children(true):
		if child.name.begins_with(KIT_PREFIX):
			remove_child(child)
			child.queue_free()


# --- Layout --------------------------------------------------------------------------

## Deterministic piece list for the current size, style(s), faces and seed.
func get_kit_placements() -> Array[Placement]:
	var out: Array[Placement] = []
	if not KitLibrary.enabled or size.y < 0.5:
		return out
	_layout_pass(out, kit_style, kit_faces, kit_seed, kit_roof)
	if outer_faces != 0:
		_layout_pass(out, outer_style, outer_faces, kit_seed + 1, false)
	return out


func _layout_pass(out: Array[Placement], style: Style, faces: int, seed_value: int, roof: bool) -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = hash(seed_value * 7919 + int(style))
	var ctx: Dictionary = {
		"style": style,
		"faces": faces,
		"roof": roof,
		"detail": Color(line_color.r * DETAIL_DIM, line_color.g * DETAIL_DIM, line_color.b * DETAIL_DIM),
		"accent": accent_color if accent_color.a > 0.0 else line_color.lightened(0.35),
		"win": WINDOWS[rng.randi() % WINDOWS.size()],
		"ledges": rng.randf() < 0.5,
		"fire_face": -1,
	}
	if style == Style.TENEMENT or style == Style.SHOP:
		if floors(size.y) >= 3 and rng.randf() < 0.55:
			for fi: int in 4:
				if (faces & (1 << fi)) != 0 and face_width(fi) >= 6.0:
					ctx["fire_face"] = fi
					break
	var first_face: int = -1
	for fi: int in 4:
		if (faces & (1 << fi)) == 0:
			continue
		if first_face < 0:
			first_face = fi
		var frame: Transform3D = face_frame(fi)
		var w: float = face_width(fi)
		ctx["first"] = fi == first_face
		ctx["fi"] = fi
		match style:
			Style.TENEMENT, Style.SHOP:
				_layout_tenement(out, frame, w, rng, ctx)
			Style.TOWER:
				_layout_tower(out, frame, w, rng, ctx)
			Style.WAREHOUSE:
				_layout_warehouse(out, frame, w, rng, ctx)
			Style.HOUSE:
				_layout_house(out, frame, w, rng, ctx)
			Style.WALL:
				_layout_wall(out, frame, w, rng, ctx)
			Style.INTERIOR:
				_layout_interior(out, frame, w, rng, ctx)
	if roof and style in [Style.TENEMENT, Style.SHOP, Style.TOWER, Style.WAREHOUSE]:
		_layout_roof(out, rng, ctx)


## Number of 3 m floors whose windows fit under the roof line.
static func floors(height: float) -> int:
	return 0 if height < 2.9 else floori((height - 2.9) / FLOOR_H) + 1


## Bay centres along a face of width [param w] (bays are 2 m, corners keep >= 0.3 m).
static func bay_centres(w: float) -> PackedFloat32Array:
	var out: PackedFloat32Array = PackedFloat32Array()
	var n: int = floori((w - 2.0 * MIN_MARGIN) / BAY)
	if n < 1:
		return out
	var x0: float = -w * 0.5 + (w - n * BAY) * 0.5 + BAY * 0.5
	for i: int in n:
		out.append(x0 + i * BAY)
	return out


## Face frame in box-local space: origin at the bottom centre of the face,
## basis x along the face, y up, z out of the wall.
func face_frame(fi: int) -> Transform3D:
	var h: Vector3 = size * 0.5
	match fi:
		0:
			return Transform3D(Basis(Vector3.RIGHT, Vector3.UP, Vector3.BACK), Vector3(0, 0, h.z))
		1:
			return Transform3D(Basis(Vector3.LEFT, Vector3.UP, Vector3.FORWARD), Vector3(0, 0, -h.z))
		2:
			return Transform3D(Basis(Vector3.FORWARD, Vector3.UP, Vector3.RIGHT), Vector3(h.x, 0, 0))
		_:
			return Transform3D(Basis(Vector3.BACK, Vector3.UP, Vector3.LEFT), Vector3(-h.x, 0, 0))


func face_width(fi: int) -> float:
	return size.x if fi < 2 else size.z


## Faces at the -x / +x ends of face [param fi] (for strips that wrap corners).
static func _end_faces(fi: int) -> Vector2i:
	match fi:
		0:
			return Vector2i(3, 2)
		1:
			return Vector2i(2, 3)
		2:
			return Vector2i(0, 1)
		_:
			return Vector2i(1, 0)


func _cleared(x: float, half_w: float, y: float) -> bool:
	if kit_clear.x >= kit_clear.y:
		return false
	return x + half_w > kit_clear.x and x - half_w < kit_clear.y and y < kit_clear.z


func _put(out: Array[Placement], frame: Transform3D, piece: StringName, x: float, y: float,
		col: Color, glow: Color = Color(0, 0, 0)) -> void:
	if _cleared(x, 1.0, y):
		return
	var g: Color = glow * float(GLOW_SCALE.get(piece, 0.0))
	out.append(Placement.new(piece, frame * Transform3D(Basis.IDENTITY, Vector3(x, y, 0)), col, g))


## A strip piece stretched along the face; [param wrap] extends it over dressed
## neighbouring faces by [param depth] so corners close. Split around kit_clear.
func _strip(out: Array[Placement], frame: Transform3D, piece: StringName, y: float, w: float,
		col: Color, ctx: Dictionary, depth: float = 0.0) -> void:
	var ends: Vector2i = _end_faces(ctx["fi"])
	var faces: int = ctx["faces"]
	var x0: float = -w * 0.5 - (depth if (faces & (1 << ends.x)) != 0 else 0.0)
	var x1: float = w * 0.5 + (depth if (faces & (1 << ends.y)) != 0 else 0.0)
	var spans: Array[Vector2] = [Vector2(x0, x1)]
	if kit_clear.x < kit_clear.y and y < kit_clear.z:
		spans = [Vector2(x0, minf(x1, kit_clear.x)), Vector2(maxf(x0, kit_clear.y), x1)]
	for s: Vector2 in spans:
		if s.y - s.x < 0.2:
			continue
		var b: Basis = Basis(Vector3(s.y - s.x, 0, 0), Vector3.UP, Vector3.BACK)
		out.append(Placement.new(piece, frame * Transform3D(b, Vector3((s.x + s.y) * 0.5, y, 0)), col, Color(0, 0, 0)))


func _lit_glow(rng: RandomNumberGenerator, ctx: Dictionary) -> Color:
	return ctx["accent"] if rng.randf() < 0.65 else line_color


func _pipe(out: Array[Placement], frame: Transform3D, x: float, col: Color) -> void:
	var y: float = 0.0
	while y + FLOOR_H <= size.y - 0.9:
		_put(out, frame, &"PipeV", x, y, col)
		y += FLOOR_H
	if y + 0.9 <= size.y:
		_put(out, frame, &"PipeTop", x, y, col)


func _roof_strips(out: Array[Placement], frame: Transform3D, w: float, col: Color, ctx: Dictionary) -> void:
	if size.y >= 6.0:
		_strip(out, frame, &"Cornice", size.y, w, col, ctx, 0.46)
	if ctx["roof"]:
		_strip(out, frame, &"Parapet", size.y, w, col, ctx)


func _layout_tenement(out: Array[Placement], frame: Transform3D, w: float, rng: RandomNumberGenerator,
		ctx: Dictionary) -> void:
	var col: Color = ctx["detail"]
	var accent: Color = ctx["accent"]
	var xs: PackedFloat32Array = bay_centres(w)
	var nf: int = floors(size.y)
	var nb: int = xs.size()
	var win: StringName = ctx["win"]
	if nb > 0 and nf > 0:
		# Column types keep balconies and blank strips stacked vertically.
		var kinds: PackedInt32Array = PackedInt32Array()
		for i: int in nb:
			var r: float = rng.randf()
			kinds.append(1 if (r < 0.14 and nf >= 3) else (2 if r < 0.22 else 0))
		var fe: int = -1
		if ctx["fire_face"] == ctx["fi"] and nb >= 2:
			fe = rng.randi_range(0, nb - 2)
			kinds[fe] = 0
			kinds[fe + 1] = 0
		# Ground floor.
		var door: int = rng.randi_range(0, nb - 1) if ctx["first"] or rng.randf() < 0.4 else -1
		for i: int in nb:
			if i == door:
				_put(out, frame, &"DoorBay", xs[i], 0.0, col, accent)
			elif ctx["style"] == Style.SHOP:
				if rng.randf() < 0.6:
					_put(out, frame, &"ShopOpen", xs[i], 0.0, col, _lit_glow(rng, ctx))
					if rng.randf() < 0.7:
						_put(out, frame, &"Awning", xs[i], 0.0, col, accent)
				else:
					_put(out, frame, &"ShopShutter", xs[i], 0.0, col, accent)
			elif rng.randf() < 0.7:
				_put(out, frame, win, xs[i], 0.0, col)
			else:
				_put(out, frame, &"PanelInset", xs[i], 0.0, col)
		# Upper floors.
		for f: int in range(1, nf):
			var y: float = f * FLOOR_H
			for i: int in nb:
				match kinds[i]:
					1:
						_put(out, frame, &"BalconyDoor", xs[i], y, col)
						_put(out, frame, &"Balcony", xs[i], y, col)
					2:
						var r2: float = rng.randf()
						if r2 < 0.45:
							_put(out, frame, &"PanelInset", xs[i], y, col)
						elif r2 < 0.7:
							_put(out, frame, &"PanelVent", xs[i], y, col)
					_:
						if rng.randf() < lit_ratio:
							var lit: StringName = &"WinLit" if rng.randf() < 0.6 else &"WinLitBlind"
							_put(out, frame, lit, xs[i], y, col, _lit_glow(rng, ctx))
						else:
							_put(out, frame, win, xs[i], y, col)
						var on_fe: bool = fe >= 0 and (i == fe or i == fe + 1)
						if not on_fe and rng.randf() < 0.12:
							_put(out, frame, &"AC", xs[i] + (0.3 if rng.randf() < 0.5 else -0.3), y + 0.02, col)
		if fe >= 0:
			var fx: float = (xs[fe] + xs[fe + 1]) * 0.5
			for f: int in range(1, nf):
				_put(out, frame, &"FireEscapeTop" if f == nf - 1 else &"FireEscape", fx, f * FLOOR_H, col)
			_put(out, frame, &"FireEscapeLadder", fx, FLOOR_H, col)
		# Blade sign on a bracket at a bay boundary (second floor).
		var sign_p: float = 0.6 if ctx["style"] == Style.SHOP else 0.3
		if nb >= 2 and nf >= 2 and rng.randf() < sign_p:
			var k: int = rng.randi_range(0, nb - 2)
			if kinds[k] != 1 and kinds[k + 1] != 1 and not (fe >= 0 and absi(k - fe) <= 1):
				_put(out, frame, &"SignBracket", xs[k] + BAY * 0.5, FLOOR_H, col, accent)
		# Down pipe in the corner margin (or at the first bay boundary).
		if nf >= 2 and rng.randf() < 0.5:
			var margin: float = xs[0] - BAY * 0.5 + w * 0.5
			var px: float = -w * 0.5 + margin * 0.5 if margin >= 0.45 else xs[0] + BAY * 0.5
			if margin >= 0.45 or (nb >= 2 and kinds[0] != 1 and kinds[1] != 1 and fe != 0):
				_pipe(out, frame, px, col)
	# Ledges at floor lines.
	if nf >= 2:
		_strip(out, frame, &"Ledge", FLOOR_H, w, col, ctx, 0.22)
		if ctx["ledges"]:
			for f: int in range(2, nf):
				_strip(out, frame, &"Ledge", f * FLOOR_H, w, col, ctx, 0.22)
	_roof_strips(out, frame, w, col, ctx)


func _layout_tower(out: Array[Placement], frame: Transform3D, w: float, rng: RandomNumberGenerator,
		ctx: Dictionary) -> void:
	var col: Color = ctx["detail"]
	var xs: PackedFloat32Array = bay_centres(w)
	var nf: int = floors(size.y)
	for i: int in xs.size():
		if nf > 0:
			_put(out, frame, &"Lobby", xs[i], 0.0, col, ctx["accent"])
		for f: int in range(1, nf):
			if rng.randf() < lit_ratio:
				_put(out, frame, &"WinBandLit", xs[i], f * FLOOR_H, col, _lit_glow(rng, ctx))
			else:
				_put(out, frame, &"WinBand", xs[i], f * FLOOR_H, col)
	for f: int in range(1, nf):
		if f % 4 == 1:
			_strip(out, frame, &"Ledge", f * FLOOR_H, w, col, ctx, 0.22)
	_roof_strips(out, frame, w, col, ctx)


func _layout_warehouse(out: Array[Placement], frame: Transform3D, w: float, rng: RandomNumberGenerator,
		ctx: Dictionary) -> void:
	var col: Color = ctx["detail"]
	var xs: PackedFloat32Array = bay_centres(w)
	var nf: int = floors(size.y)
	var nb: int = xs.size()
	for i: int in nb:
		for f: int in nf:
			var y: float = f * FLOOR_H
			if f == nf - 1 and nf >= 2:
				if rng.randf() < lit_ratio:
					_put(out, frame, &"WinLit", xs[i], y, col, _lit_glow(rng, ctx))
				else:
					_put(out, frame, &"WinMullion", xs[i], y, col)
			elif f == 0 and i == nb - 1 and ctx["first"]:
				_put(out, frame, &"DoorBay", xs[i], y, col, ctx["accent"])
			elif rng.randf() < 0.25:
				_put(out, frame, &"PanelVent", xs[i], y, col)
			else:
				_put(out, frame, &"PanelInset", xs[i], y, col)
	if nb > 0 and nf >= 2:
		_pipe(out, frame, xs[0] - BAY * 0.5 + 0.15, col)
		_strip(out, frame, &"Ledge", FLOOR_H, w, col, ctx, 0.22)
	_roof_strips(out, frame, w, col, ctx)


func _layout_house(out: Array[Placement], frame: Transform3D, w: float, rng: RandomNumberGenerator,
		ctx: Dictionary) -> void:
	var col: Color = ctx["detail"]
	var xs: PackedFloat32Array = bay_centres(w)
	var nf: int = floors(size.y)
	var win: StringName = &"WinShutter" if ctx["win"] == &"WinShutter" else &"WinSmall"
	var door: int = rng.randi_range(0, xs.size() - 1) if ctx["first"] and xs.size() > 0 else -1
	for i: int in xs.size():
		for f: int in nf:
			if f == 0 and i == door:
				_put(out, frame, &"DoorBay", xs[i], 0.0, col, ctx["accent"])
			elif rng.randf() < lit_ratio:
				_put(out, frame, &"WinLit", xs[i], f * FLOOR_H, col, ctx["accent"])
			elif rng.randf() < 0.85:
				_put(out, frame, win, xs[i], f * FLOOR_H, col)


func _layout_wall(out: Array[Placement], frame: Transform3D, w: float, rng: RandomNumberGenerator,
		ctx: Dictionary) -> void:
	var col: Color = ctx["detail"]
	var xs: PackedFloat32Array = bay_centres(w)
	var nf: int = floors(size.y)
	for i: int in xs.size():
		for f: int in nf:
			if f == 0:
				_put(out, frame, &"PanelInset", xs[i], 0.0, col)
			elif rng.randf() < lit_ratio:
				_put(out, frame, &"WinLit", xs[i], f * FLOOR_H, col, _lit_glow(rng, ctx))
			else:
				_put(out, frame, &"WinMullion", xs[i], f * FLOOR_H, col)
		if i % 2 == 0 and i + 1 < xs.size():
			var px: float = xs[i] + BAY * 0.5
			if not _cleared(px, 0.2, 0.0):
				var b: Basis = Basis(Vector3.RIGHT, Vector3(0, size.y, 0), Vector3.BACK)
				out.append(Placement.new(&"TrimPilaster", frame * Transform3D(b, Vector3(px, 0, 0)), col, Color(0, 0, 0)))
	if nf >= 2:
		_strip(out, frame, &"Ledge", FLOOR_H, w, col, ctx, 0.22)
	if size.y >= 6.0:
		_strip(out, frame, &"Cornice", size.y, w, col, ctx, 0.46)


func _layout_interior(out: Array[Placement], frame: Transform3D, w: float, _rng: RandomNumberGenerator,
		ctx: Dictionary) -> void:
	var col: Color = ctx["detail"]
	_strip(out, frame, &"TrimBase", 0.0, w, col, ctx)
	if size.y >= 2.5:
		_strip(out, frame, &"TrimRail", 0.0, w, col, ctx)
	_strip(out, frame, &"TrimCrown", size.y, w, col, ctx)
	if size.y < 3.0:
		return
	var xs: PackedFloat32Array = bay_centres(w)
	for i: int in xs.size():
		if i % 3 == 1:
			_put(out, frame, &"TrimLight", xs[i], 0.0, col, ctx["accent"])
		else:
			_put(out, frame, &"TrimPanel", xs[i], 0.0, col)
		if size.y >= 6.0 and i % 2 == 0 and i + 1 < xs.size():
			var b: Basis = Basis(Vector3.RIGHT, Vector3(0, size.y, 0), Vector3.BACK)
			out.append(Placement.new(&"TrimPilaster", frame * Transform3D(b, Vector3(xs[i] + BAY * 0.5, 0, 0)),
					col, Color(0, 0, 0)))


func _layout_roof(out: Array[Placement], rng: RandomNumberGenerator, ctx: Dictionary) -> void:
	if size.y > 45.0 or size.x < 4.5 or size.z < 4.5:
		return
	var col: Color = ctx["detail"]
	var count: int = rng.randi_range(0, 2)
	for k: int in count:
		var r: float = rng.randf()
		var piece: StringName = &"Antenna" if (ctx["style"] == Style.TOWER or r < 0.3) else (&"WaterTank" if r < 0.65 else &"RoofAC")
		var hx: float = size.x * 0.5 - 1.6
		var hz: float = size.z * 0.5 - 1.6
		var pos: Vector3 = Vector3(rng.randf_range(-hx, hx), size.y, rng.randf_range(-hz, hz))
		var b: Basis = Basis(Vector3.UP, PI * 0.5 * rng.randi_range(0, 3))
		var g: Color = ctx["accent"] * float(GLOW_SCALE.get(piece, 0.0))
		out.append(Placement.new(piece, Transform3D(b, pos), col, g))
