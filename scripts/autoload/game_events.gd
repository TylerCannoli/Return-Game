extends Node
## Global event bus. Systems emit and listen here instead of holding references.
## See docs/specs/04-weapons.md.

signal hit_confirmed(is_kill: bool, is_headshot: bool)
## A shot landed on shoot-off armour (emitted before hit_confirmed). docs/specs/13.
signal armor_hit(broke: bool)
signal enemy_killed(enemy: Node3D)
signal player_damaged(amount: float, from_position: Vector3)
signal player_health_changed(health: float, max_health: float)
signal player_died
signal ammo_changed(in_mag: int, mag_size: int)
signal wave_changed(wave: int, total: int)
## A WaveSpawner began (deferred to the end of the frame, so listeners set up in
## _ready, like Music.play_layered via Main, see autostart encounters too).
signal encounter_started
signal encounter_cleared
signal area_entered(area_name: String, color: Color)
signal objective_changed(text: String, has_waypoint: bool, waypoint: Vector3)
signal mission_complete(title: String, subtitle: String)
signal combat_hud_visible(visible: bool)
