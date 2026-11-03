class_name Outfit
extends RefCounted
## Armour, hats and accessories for NeonMannequin characters (gear.glb from
## tools/blender/build_gear.py). Each piece on each pivot is one cached mesh
## (faces + edge lines + outline shell, one draw call, shaders/neon_gear.gdshader).
## See docs/specs/13-gear-armour.md.

const GEAR_PATH: String = "res://assets/models/characters/gear.glb"
const MATERIAL: Material = preload("res://assets/materials/neon_gear.tres")
const ARMOR_LINE: float = 0.006
const ACC_LINE: float = 0.0045
const EDGE_ANGLE: float = 10.0

## Base HP per armour piece (the pistol does 25 per shot).
const ARMOR_HP: Dictionary = {
	"Helmet": 20.0, "ChestPlate": 45.0, "BackPlate": 45.0,
	"ShoulderPadL": 20.0, "ShoulderPadR": 20.0, "ThighPlateL": 20.0, "ThighPlateR": 20.0,
	"KneePlateL": 15.0, "KneePlateR": 15.0,
}
const SET_ARMORED: Array[String] = ["Helmet", "ChestPlate"]
const SET_HEAVY: Array[String] = ["Helmet", "ChestPlate", "BackPlate", "ShoulderPadL", "ShoulderPadR",
	"ThighPlateL", "ThighPlateR", "KneePlateL", "KneePlateR"]
## Slots each piece occupies; a random outfit never doubles up a slot.
const SLOTS: Dictionary = {
	"Cap": ["hat"], "Beanie": ["hat"], "Fedora": ["hat"], "Bow": ["hat"], "Headphones": ["hat"],
	"Hood": ["hat", "neck"], "Helmet": ["hat", "eyes"], "Shades": ["eyes"], "Visor": ["eyes"],
	"Backpack": ["back"], "Bag": ["back"], "BackPlate": ["back"], "Scarf": ["neck"], "Collar": ["neck"],
	"Tie": ["tie"], "Skirt": ["legs"], "Duster": ["coat", "legs"], "TallCollar": ["neck"],
}

## Hit volumes reach out to cover the body hitboxes behind each plate (grunt.tscn:
## body capsule radius 0.3, head sphere radius 0.17 at y 1.73). Pivot-local.
const _REACH: Dictionary = {
	"ChestPlate": {"z_min": -0.32}, "BackPlate": {"z_max": 0.32},
	"ThighPlateL": {"z_min": -0.32, "x_min": -0.21}, "ThighPlateR": {"z_min": -0.32, "x_max": 0.21},
	"KneePlateL": {"z_min": -0.32}, "KneePlateR": {"z_min": -0.32},
	"ShoulderPadL": {"z_min": -0.17, "z_max": 0.17}, "ShoulderPadR": {"z_min": -0.17, "z_max": 0.17},
}

static var _loaded: bool = false
## piece -> Array of [pivot: String, mesh: ArrayMesh, shatter_mesh: ArrayMesh, aabb: AABB]
static var _pieces: Dictionary = {}


static func has_piece(piece: String) -> bool:
	_load()
	return _pieces.has(piece)


static func is_armor(piece: String) -> bool:
	return ARMOR_HP.has(piece)


static func piece_names() -> Array[String]:
	_load()
	var names: Array[String] = []
	names.assign(_pieces.keys())
	names.sort()
	return names


## Lighter tint of a character colour: armour edges and enemy hats.
static func tint_of(color: Color, amount: float = 0.18) -> Color:
	return color.lerp(Color.WHITE, amount)


## Accessory tint for enemies: a lighter colour nudged round the hue wheel, so a
## hat reads as a separate item without leaving the faction's colour family.
static func accent_of(color: Color) -> Color:
	return Color.from_hsv(fposmod(color.h - 0.07, 1.0), color.s * 0.75, 1.0)


## Adds a hat/accessory under its pivot(s). [param fill] 1 = the body's dim fill,
## 0 = dark faces. Returns the created mesh nodes (empty if the piece is missing).
static func attach(pivots: Dictionary, piece: String, tint: Color, fill: float = 1.0) -> Array[Node3D]:
	var nodes: Array[Node3D] = []
	if not has_piece(piece):
		return nodes
	for entry: Array in _pieces[piece]:
		var mi: MeshInstance3D = _instance(entry, piece, tint, fill)
		(pivots[entry[0]] as Node3D).add_child(mi)
		nodes.append(mi)
	return nodes


## Adds a shoot-off armour piece (an ArmorPiece hit area holding the mesh).
## Returns null if the piece is missing.
static func attach_armor(pivots: Dictionary, piece: String, tint: Color, hp_scale: float = 1.0) -> ArmorPiece:
	if not has_piece(piece):
		return null
	var entry: Array = (_pieces[piece] as Array)[0]
	var area: ArmorPiece = ArmorPiece.new()
	area.name = "Armor_" + piece
	area.piece = piece
	area.max_hp = float(ARMOR_HP.get(piece, 20.0)) * hp_scale
	area.tint = tint
	area.add_child(_instance(entry, piece, tint, 0.0))
	var shape: CollisionShape3D = CollisionShape3D.new()
	var box: BoxShape3D = BoxShape3D.new()
	var aabb: AABB = hit_box(piece, entry[3])
	box.size = aabb.size
	shape.shape = box
	shape.position = aabb.get_center()
	area.add_child(shape)
	(pivots[entry[0]] as Node3D).add_child(area)
	return area


## The hit volume of an armour piece in its pivot's space.
static func hit_box(piece: String, mesh_aabb: AABB) -> AABB:
	var b: AABB = mesh_aabb.grow(0.025)
	if piece == "Helmet":
		# Head sphere (r 0.17 at y 1.73) in Head-pivot space (pivot at 1.74), plus margin.
		b = b.merge(AABB(Vector3(-0.19, -0.2, -0.19), Vector3(0.38, 0.38, 0.38)))
	var reach: Dictionary = _REACH.get(piece, {})
	var lo: Vector3 = b.position
	var hi: Vector3 = b.end
	lo.x = minf(lo.x, reach.get("x_min", lo.x))
	hi.x = maxf(hi.x, reach.get("x_max", hi.x))
	lo.z = minf(lo.z, reach.get("z_min", lo.z))
	hi.z = maxf(hi.z, reach.get("z_max", hi.z))
	return AABB(lo, hi - lo)


## A random civilian look: maybe a hat, glasses, a bag, a neck piece, a skirt.
static func random_civilian(rng: RandomNumberGenerator, child: bool = false) -> Array[String]:
	var picks: Array[String] = []
	if child:
		if rng.randf() < 0.6:
			picks.append(["Cap", "Beanie", "Bow"][rng.randi_range(0, 2)])
		if rng.randf() < 0.3:
			picks.append("Backpack")
		return picks
	if rng.randf() < 0.6:
		picks.append(["Cap", "Beanie", "Fedora", "Hood", "Headphones", "Cap"][rng.randi_range(0, 5)])
	if rng.randf() < 0.3:
		picks.append("Shades" if rng.randf() < 0.75 else "Visor")
	if rng.randf() < 0.35:
		picks.append("Backpack" if rng.randf() < 0.5 else "Bag")
	var neck: float = rng.randf()
	if neck < 0.2:
		picks.append("Scarf")
	elif neck < 0.4:
		picks.append("Collar")
		if rng.randf() < 0.4:
			picks.append("Tie")
	if rng.randf() < 0.2:
		picks.append("Skirt")
	return compatible(picks)


## Drops pieces whose slots are already taken (first one wins).
static func compatible(pieces: Array[String]) -> Array[String]:
	var used: Dictionary = {}
	var out: Array[String] = []
	for p: String in pieces:
		var slots: Array = SLOTS.get(p, [])
		var clash: bool = false
		for s: String in slots:
			if used.has(s):
				clash = true
		if clash:
			continue
		for s: String in slots:
			used[s] = true
		out.append(p)
	return out


# --- Building ---------------------------------------------------------------------

static func _instance(entry: Array, piece: String, tint: Color, fill: float) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = "Gear_" + piece
	mi.mesh = entry[1]
	mi.material_override = MATERIAL
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.set_instance_shader_parameter("line_color", tint)
	mi.set_instance_shader_parameter("glow_color", tint.lerp(Color.WHITE, 0.35))
	mi.set_instance_shader_parameter("fill", fill)
	mi.set_meta("shatter_mesh", entry[2])
	return mi


static func _load() -> void:
	if _loaded:
		return
	_loaded = true
	if not ResourceLoader.exists(GEAR_PATH):
		return
	# piece -> pivot -> {"solid": Array[Mesh], "glow": Array[Mesh], "armor": bool}
	var groups: Dictionary = {}
	var src: Node = (load(GEAR_PATH) as PackedScene).instantiate()
	for n: Node in src.find_children("*", "MeshInstance3D", true, false):
		var mi: MeshInstance3D = n
		var parts: PackedStringArray = String(mi.name).split("_")
		if parts.size() < 3 or not parts[0] in ["Armor", "Acc", "Glow"]:
			continue
		var piece: String = parts[2]
		var pivot: String = parts[1]
		if not groups.has(piece):
			groups[piece] = {}
		var by_pivot: Dictionary = groups[piece]
		if not by_pivot.has(pivot):
			by_pivot[pivot] = {"solid": [], "glow": []}
		var g: Dictionary = by_pivot[pivot]
		(g["glow" if parts[0] == "Glow" else "solid"] as Array).append(mi.mesh)
	src.free()
	for piece: String in groups:
		var entries: Array = []
		var line: float = ARMOR_LINE if is_armor(piece) else ACC_LINE
		for pivot: String in groups[piece]:
			var g: Dictionary = groups[piece][pivot]
			entries.append(_merge(pivot, g["solid"], g["glow"], line))
		_pieces[piece] = entries


## One mesh: flat faces (flag 0), edge prisms (R), outline shell (G), glow (B).
static func _merge(pivot: String, solids: Array, glows: Array, line: float) -> Array:
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var faces_only: SurfaceTool = SurfaceTool.new()
	faces_only.begin(Mesh.PRIMITIVE_TRIANGLES)
	var aabb: AABB = AABB()
	var first: bool = true
	for m: Mesh in solids:
		var flat: ArrayMesh = NeonParts.flatten(m)
		aabb = flat.get_aabb() if first else aabb.merge(flat.get_aabb())
		first = false
		_append(st, flat, Color(0, 0, 0))
		_append(faces_only, flat, Color(0, 0, 0))
		_append(st, EdgeLineBuilder.build_for_mesh(flat, line, EDGE_ANGLE), Color(1, 0, 0))
		_append(st, NeonParts.smooth_normals(m), Color(0, 1, 0))
	for m: Mesh in glows:
		var flat_g: ArrayMesh = NeonParts.flatten(m)
		aabb = flat_g.get_aabb() if first else aabb.merge(flat_g.get_aabb())
		first = false
		_append(st, flat_g, Color(0, 0, 1))
		_append(faces_only, flat_g, Color(0, 0, 1))
	return [pivot, st.commit(), faces_only.commit(), aabb]


static func _append(st: SurfaceTool, mesh: Mesh, flags: Color) -> void:
	for si: int in mesh.get_surface_count():
		var arrays: Array = mesh.surface_get_arrays(si)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var norms: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
		var idx: PackedInt32Array = PackedInt32Array()
		if arrays[Mesh.ARRAY_INDEX] != null:
			idx = arrays[Mesh.ARRAY_INDEX]
		var count: int = idx.size() if not idx.is_empty() else verts.size()
		for k: int in count:
			var i: int = idx[k] if not idx.is_empty() else k
			st.set_color(flags)
			st.set_normal(norms[i] if not norms.is_empty() else Vector3.UP)
			st.add_vertex(verts[i])
