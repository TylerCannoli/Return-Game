extends Node3D
## Dev preview of Rhett's look (DECISIONS #32): duster, tall collar, fedora. Lays out
## Rhett in a few clips, facing different ways. Capture with tools/capture_screenshot.gd
## (cam=...) or open scenes/dev/rhett_preview.tscn in the editor.

const BODY: Color = Color(0.45, 0.85, 1.0)
const COAT: Color = Color(0.55, 0.48, 0.78)
const POSES: Array = [["idle_guard", 0.0], ["idle_guard", 180.0], ["walk", -90.0], ["run", -60.0],
	["aim_pistol", 30.0], ["drive", 0.0]]


func _ready() -> void:
	for i: int in POSES.size():
		var holder: Node3D = Node3D.new()
		holder.position = Vector3((i - (POSES.size() - 1) * 0.5) * 1.6, 0.0, 0.0)
		holder.rotation.y = deg_to_rad(float(POSES[i][1]))
		add_child(holder)
		var piv: Dictionary = NeonMannequin.build(holder, BODY)
		for piece: String in ["Duster", "TallCollar", "Fedora"]:
			Outfit.attach(piv, piece, COAT, 0.8)
		var rig: NeonRig = NeonMannequin.rig_of(piv)
		if rig != null:
			rig.set_base(StringName(POSES[i][0]), 0.0)
