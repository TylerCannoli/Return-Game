@tool
class_name NeonTree
extends NeonProp
## Faceted low-poly tree from the prop library (tree_pine / tree_round / tree_poplar),
## scaled uniformly to [member height]. Trunk-only collision. See docs/specs/16-props.md.

const SPECIES: PackedStringArray = ["pine", "round", "poplar"]

## "auto" picks a species from the tree's position (stable variety for old generators).
@export_enum("auto", "pine", "round", "poplar") var species: String = "auto":
	set(value):
		species = value
		_rebuild()
@export var height: float = 5.0:
	set(value):
		height = maxf(value, 0.5)
		_rebuild()
@export var canopy_color: Color = Color(0.5, 0.89, 0.77):
	set(value):
		canopy_color = value
		line_color = value


func _init() -> void:
	prop = "tree_pine"
	line_color = canopy_color


func _rebuild() -> void:
	if not is_node_ready():
		return
	var sp: String = species
	if sp not in SPECIES:
		var h: int = absi(int(position.x * 7.0) * 31 + int(position.z * 7.0) * 17)
		sp = SPECIES[h % SPECIES.size()]
	if prop != "tree_" + sp:
		prop = "tree_" + sp  # the setter calls _rebuild again with the right model
		return
	var aabb: AABB = get_aabb()
	if aabb.size.y > 0.0:
		var s: float = height / aabb.size.y
		if not is_equal_approx(scale.x, s):
			scale = Vector3.ONE * s
	super()
