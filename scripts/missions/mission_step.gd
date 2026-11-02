class_name MissionStep
extends Node
## One objective in a MissionDirector. Completes when its [member encounter]
## is done, or its [member target] dies (or, with neither, when the player
## reaches [member waypoint]). Optionally opens a Door on completion.

@export_multiline var text: String = "Objective"
@export var waypoint: NodePath
@export var encounter: NodePath  ## WaveSpawner that must be cleared.
@export var target: NodePath  ## Node with a `died` signal (e.g. MissionTarget).
@export var opens: NodePath  ## Door opened when this step completes.
@export var reach_radius: float = 3.0
## Where the player respawns if they die while this step is active.
@export var checkpoint_spawn: NodePath
