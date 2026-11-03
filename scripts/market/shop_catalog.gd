class_name ShopCatalog
extends RefCounted
## What the Night Market shops sell (spec 22): ids, names, prices, descriptions and
## what buying does. [method buy] is the one place a purchase happens (UI and tests).

## id -> {name, price, desc, kind ("weapon" | "ammo" | "bionic"), max (bionic levels)}.
const ITEMS: Dictionary = {
	"rifle": {"name": "ASSAULT RIFLE", "price": 300, "kind": "weapon",
		"desc": "Full auto. Not yours, but close enough."},
	"shotgun": {"name": "SHOTGUN", "price": 250, "kind": "weapon",
		"desc": "Pump action. Clears a doorway."},
	"ammo": {"name": "AMMO REFILL", "price": 20, "kind": "ammo",
		"desc": "Tops up every magazine you carry."},
	"vital_weave": {"name": "VITAL WEAVE", "price": 200, "kind": "bionic", "max": 1,
		"desc": "Subdermal mesh. +25 max health."},
	"surge_cell": {"name": "SURGE CELL", "price": 350, "kind": "bionic", "max": 1,
		"desc": "Patches the crash damage. +1 s of Surge."},
	"quick_hands": {"name": "QUICK HANDS", "price": 150, "kind": "bionic", "max": 1,
		"desc": "Tendon servos. Reloads 20% faster."},
	"claw_edge": {"name": "CLAW EDGE", "price": 180, "kind": "bionic", "max": 1,
		"desc": "Monofilament edge for the claw. +40 claw damage."},
}

## Shop id -> item ids, in display order.
const SHOPS: Dictionary = {
	"arms": ["rifle", "shotgun", "ammo"],
	"bionics": ["vital_weave", "surge_cell", "quick_hands", "claw_edge"],
}

## Flag that gives an ally's discount at the arms dealer (the bar side task).
const DISCOUNT_FLAG: String = "ally_juno"
const DISCOUNT: float = 0.8


static func item(id: String) -> Dictionary:
	return ITEMS.get(id, {})


## Price after discounts.
static func price(id: String, shop: String = "") -> int:
	var base: int = int(item(id).get("price", 0))
	if shop == "arms" and Progression.has_flag(DISCOUNT_FLAG):
		return int(round(base * DISCOUNT / 5.0) * 5.0)
	return base


## "" if it can be bought now, else why not ("OWNED", "MAXED", "NO CRED").
static func block_reason(id: String, shop: String = "", arsenal: Arsenal = null) -> String:
	var it: Dictionary = item(id)
	if it.is_empty():
		return "UNKNOWN"
	match String(it["kind"]):
		"weapon":
			if Progression.weapons.has(id) or (arsenal != null and arsenal.has_weapon(id)):
				return "OWNED"
		"bionic":
			if Progression.level_of(id) >= int(it.get("max", 1)):
				return "INSTALLED"
	if Progression.cred < price(id, shop):
		return "NO CRED"
	return ""


## Buys [param id]: takes the cred and applies it (weapon to the Arsenal, ammo refill,
## bionic upgrade). Returns true on success.
static func buy(id: String, shop: String = "", arsenal: Arsenal = null) -> bool:
	if block_reason(id, shop, arsenal) != "":
		return false
	if not Progression.spend(price(id, shop)):
		return false
	var it: Dictionary = item(id)
	match String(it["kind"]):
		"weapon":
			Progression.own_weapon(id)
			if arsenal != null:
				arsenal.give(id, false)
		"ammo":
			if arsenal != null:
				for w: Weapon in arsenal.weapons:
					# No reserve ammo in the game yet (spec 22): a refill tops up the magazine.
					w.set("_in_mag", w.mag_size)
				if arsenal.current_weapon() != null:
					arsenal.current_weapon().announce()
		"bionic":
			Progression.add_upgrade(id)
			Progression.apply_to_player()
	return true
