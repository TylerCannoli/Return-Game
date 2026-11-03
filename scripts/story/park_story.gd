extends StoryScript
## Beat 1: the park. Six months after the last job. See docs/specs/10-inciting-incident.md.

const NEXT_SCENE: String = "res://scenes/story/chase.tscn"
const SPEAKER_KID: String = "DAUGHTER"  ## Placeholder until she has a name.

@onready var _daughter: Daughter = %Daughter
@onready var _swing: Swing = %Level.get_node("Props/Swing")
@onready var _car: NeonCar = %Level.get_node("Props/FamilyCar")


func run() -> void:
	var player: Player = player_node() as Player
	player.armed = false
	Surge.enabled = false
	Story.set_black(1.0)
	ambience("amb_park", 3.0)
	music("park", 4.0)
	Story.title("SIX MONTHS LATER", "", 3.4)
	await wait(3.6)
	fade_in(2.5)
	_daughter.follow()
	await wait(1.5)

	await say(SPEAKER_KID, "Dad! Come push me on the swings!")
	_daughter.run_to(_swing.global_position + Vector3(0, 0, 0.4))
	objective("Push her on the swing", _swing.global_position + Vector3.UP * 1.2)
	await _daughter.arrived
	_daughter.sit_on(_swing.seat_marker, true)
	var lines: Array[String] = ["Higher!", "Higher, Dad!", "HIGHER!"]
	for line: String in lines:
		await interact(_swing.push_point, 2.4, "Push")
		_swing.push()
		say(SPEAKER_KID, line, 1.6)
		await wait(1.4)
	await say("RHETT", "Any higher and you'll be in orbit, kiddo.")
	await wait(1.0)
	await say(SPEAKER_KID, "Can we get ice cream? Pleeease?")
	await say("RHETT", "One scoop.")

	var cart: Vector3 = Vector3(4, 0, -16.6)
	_daughter.run_to(cart + Vector3(1.0, 0, 0.3))
	objective("Buy her an ice cream", cart + Vector3.UP * 1.2)
	await interact(cart, 2.5, "Buy ice cream")
	clear_objective()
	_daughter.give_ice_cream()
	Sfx.play("hit", -6.0, 0.0)
	await say(SPEAKER_KID, "Strawberry! You remembered!")
	await say("RHETT", "I always remember.")
	await wait(1.2)
	await say("RHETT", "Come on. Let's beat the traffic home.")

	_daughter.follow()
	var door: Vector3 = _car.door_point.global_position
	objective("Head back to the car", door + Vector3.UP * 1.0)
	await interact(door, 2.2, "Get in")
	clear_objective()
	stop_music(1.2)
	ambience("", 1.2)
	await go_to(NEXT_SCENE, 1.2)
