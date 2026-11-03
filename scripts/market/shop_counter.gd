class_name ShopCounter
extends Interactable
## A shop's counter (spec 22): [E] opens the [ShopUI] for [member shop]. Place it at
## the counter edge; the keeper is a separate person (a CrowdPerson) behind it.

signal shop_closed

## A ShopCatalog.SHOPS key ("arms", "bionics").
@export var shop: String = "arms"
@export var shop_title: String = "SHOP"
## The keeper's line at the top of the screen.
@export var greeting: String = ""
@export var accent: Color = Color(0.45, 0.85, 1.0)

var _ui: ShopUI = null
var visits: int = 0


func _ready() -> void:
	add_to_group("shop_counters")


func _on_used(_by: Node3D) -> void:
	open()


func open() -> ShopUI:
	if _ui != null and is_instance_valid(_ui):
		return _ui
	visits += 1
	_ui = ShopUI.open_shop(get_tree().root, shop, shop_title, greeting, accent)
	_ui.closed.connect(func() -> void:
		_ui = null
		shop_closed.emit())
	return _ui


func is_open() -> bool:
	return _ui != null and is_instance_valid(_ui)
