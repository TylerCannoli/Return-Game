@tool
class_name PropGallery
extends Node3D
## Lays out every prop in assets/models/props/manifest.json, one row per
## category, each row in its own colour, with name labels. Open
## scenes/props/prop_gallery.tscn to browse the library. See docs/specs/16-props.md.

const MANIFEST: String = "res://assets/models/props/manifest.json"
const GAP: float = 1.6
const ROW_GAP: float = 4.5
const COLORS: Dictionary = {
	"market": Color(1.0, 0.35, 0.75), "office": Color(0.55, 0.85, 1.0), "hotel": Color(0.7, 0.5, 1.0),
	"server": Color(0.3, 1.0, 0.85), "club": Color(0.9, 0.3, 1.0), "docks": Color(1.0, 0.62, 0.25),
	"park": Color(0.5, 0.95, 0.7), "street": Color(1.0, 0.85, 0.35),
	"alley": Color(1.0, 0.4, 0.8),
}

## [category, Array[NeonProp]] per row, filled by build().
var rows: Array = []


func _ready() -> void:
	build()


static func read_manifest() -> Array:
	var text: String = FileAccess.get_file_as_string(MANIFEST)
	var data: Variant = JSON.parse_string(text)
	return (data as Dictionary).get("props", []) if data is Dictionary else []


func build() -> void:
	for c: Node in get_children():
		if c.name.begins_with("Row"):
			remove_child(c)
			c.free()
	rows.clear()
	var by_cat: Dictionary = {}
	var order: Array[String] = []
	for entry: Dictionary in read_manifest():
		var cat: String = entry["category"]
		if not by_cat.has(cat):
			by_cat[cat] = []
			order.append(cat)
		(by_cat[cat] as Array).append(entry)
	var z: float = 0.0
	for r: int in order.size():
		var cat: String = order[r]
		var depth: float = 0.0
		for entry: Dictionary in by_cat[cat]:
			depth = maxf(depth, float((entry["size"] as Array)[1]))
		z -= depth * 0.5
		var row: Node3D = Node3D.new()
		row.name = "Row_" + cat
		row.position.z = z
		z -= depth * 0.5 + ROW_GAP
		add_child(row)
		var props: Array[NeonProp] = []
		var x: float = 0.0
		for entry: Dictionary in by_cat[cat]:
			var size: Array = entry["size"]
			var w: float = float(size[0])
			x += w * 0.5
			var p: NeonProp = NeonProp.new()
			p.name = String(entry["name"])
			p.prop = String(entry["name"])
			p.line_color = COLORS.get(cat, Color.WHITE)
			p.collide = false
			p.position = Vector3(x, 0.0, 0.0)
			p.rotation.y = PI  # fronts (Blender +Y = Godot -Z) towards the +Z viewer
			if float(entry["min_z"]) < -0.01:  # hanging props: lift them off the floor
				p.position.y = -float(entry["min_z"]) + 0.6
			row.add_child(p)
			props.append(p)
			var label: Label3D = Label3D.new()
			label.text = p.prop
			label.font_size = 48
			label.pixel_size = 0.004
			label.modulate = COLORS.get(cat, Color.WHITE)
			label.position = Vector3(x, 0.05, float(size[1]) * 0.5 + 0.6)
			label.rotation.x = -PI / 2
			row.add_child(label)
			x += w * 0.5 + GAP
		rows.append([cat, props])
