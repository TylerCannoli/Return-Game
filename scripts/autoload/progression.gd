extends Node
## Progression autoload (spec 22): what Rhett carries between scenes. Cred (money),
## bought bionic upgrades, weapons bought or found, collectibles and story flags.
## Lives in memory for the whole run (scene changes and death reloads keep it);
## [method save_to] / [method load_from] write it to a ConfigFile for a later save system.
##
## Applying it: after every scene change (and on [method apply_to_player]) the player
## gets the owned weapons (Arsenal.give) and the upgrade stats (max health, Surge
## capacity, reload speed, claw damage). Prices and effects live in [ShopCatalog].

signal cred_changed(cred: int, delta: int)
signal upgraded(id: String)
signal flag_set(flag: String)
signal collected(id: String)

## Cred a fresh run starts with (Rhett's pocket money after the crash).
const START_CRED: int = 250

var cred: int = START_CRED
## Upgrade id -> level (ShopCatalog ids, e.g. "surge_cell": 1).
var upgrades: Dictionary = {}
## Weapons bought or picked up that later scenes should hand over (Arsenal names).
var weapons: Array[String] = []
var collectibles: Array[String] = []
var flags: Dictionary = {}


func _ready() -> void:
	get_tree().scene_changed.connect(func() -> void: apply_to_player.call_deferred())


## Back to a fresh run (tests, a new game).
func reset() -> void:
	cred = START_CRED
	upgrades.clear()
	weapons.clear()
	collectibles.clear()
	flags.clear()


func add_cred(amount: int) -> void:
	if amount == 0:
		return
	cred = maxi(cred + amount, 0)
	cred_changed.emit(cred, amount)


## Takes [param amount] if Rhett has it. Returns false (and changes nothing) otherwise.
func spend(amount: int) -> bool:
	if amount > cred:
		return false
	add_cred(-amount)
	return true


func level_of(upgrade: String) -> int:
	return int(upgrades.get(upgrade, 0))


func add_upgrade(upgrade: String) -> void:
	upgrades[upgrade] = level_of(upgrade) + 1
	upgraded.emit(upgrade)


func own_weapon(weapon: String) -> void:
	if not weapons.has(weapon):
		weapons.append(weapon)


func set_flag(flag: String, value: bool = true) -> void:
	if value:
		if not flags.has(flag):
			flags[flag] = true
			flag_set.emit(flag)
	else:
		flags.erase(flag)


func has_flag(flag: String) -> bool:
	return flags.has(flag)


func collect(id: String) -> void:
	if not collectibles.has(id):
		collectibles.append(id)
		collected.emit(id)


func has_collected(id: String) -> bool:
	return collectibles.has(id)


# --- Effects ------------------------------------------------------------------------------

## Extra max health from bionics.
func bonus_health() -> float:
	return 25.0 * level_of("vital_weave")


## Extra Surge seconds from bionics.
func bonus_surge() -> float:
	return 1.0 * level_of("surge_cell")


## Reload time multiplier (< 1 = faster).
func reload_scale() -> float:
	return pow(0.8, level_of("quick_hands"))


## Extra claw damage.
func bonus_claw() -> float:
	return 40.0 * level_of("claw_edge")


## Gives the scene's player everything owned: weapons (without drawing them) and the
## upgrade stats. Idempotent: base values are remembered on the nodes as metadata.
func apply_to_player() -> void:
	var tree: SceneTree = get_tree()
	if tree == null:
		return
	var player: Node = tree.get_first_node_in_group("player")
	if player == null:
		return
	var arsenal: Arsenal = tree.get_first_node_in_group("arsenal") as Arsenal
	if arsenal != null:
		for w: String in weapons:
			if not arsenal.has_weapon(w):
				arsenal.give(w, false)
		arsenal.melee_damage = _base(arsenal, "melee_damage") + bonus_claw()
		for c: Node in arsenal.get_children():
			if c is Weapon:
				(c as Weapon).reload_time = _base(c, "reload_time") * reload_scale()
	var max_hp: float = _base(player, "max_health") + bonus_health()
	var old_max: float = float(player.get("max_health"))
	if not is_equal_approx(max_hp, old_max):
		player.set("max_health", max_hp)
		player.set("health", minf(float(player.get("health")) + maxf(max_hp - old_max, 0.0), max_hp))
		GameEvents.player_health_changed.emit(float(player.get("health")), max_hp)
	var main: Node = tree.current_scene
	var surge_base: float = float(main.get("surge_seconds")) if main != null and main.get("surge_seconds") != null \
		else Surge.meter.drain_duration
	Surge.meter.drain_duration = surge_base + bonus_surge()


## The value a node property had before upgrades touched it.
func _base(node: Object, prop: String) -> float:
	var key: StringName = StringName("base_" + prop)
	if not node.has_meta(key):
		node.set_meta(key, float(node.get(prop)))
	return float(node.get_meta(key))


# --- Save ---------------------------------------------------------------------------------

func save_to(path: String) -> Error:
	var cfg: ConfigFile = ConfigFile.new()
	cfg.set_value("run", "cred", cred)
	cfg.set_value("run", "upgrades", upgrades)
	cfg.set_value("run", "weapons", weapons)
	cfg.set_value("run", "collectibles", collectibles)
	cfg.set_value("run", "flags", flags)
	return cfg.save(path)


func load_from(path: String) -> Error:
	var cfg: ConfigFile = ConfigFile.new()
	var err: Error = cfg.load(path)
	if err != OK:
		return err
	cred = int(cfg.get_value("run", "cred", START_CRED))
	upgrades = cfg.get_value("run", "upgrades", {})
	weapons.assign(cfg.get_value("run", "weapons", []))
	collectibles.assign(cfg.get_value("run", "collectibles", []))
	flags = cfg.get_value("run", "flags", {})
	cred_changed.emit(cred, 0)
	return OK
