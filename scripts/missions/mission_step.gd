class_name MissionStep
extends Node
## One objective in a MissionDirector. Completes when its [member encounter]
## is done, its [member target] dies, or its [member condition] reports done
## (or, with none of these, when the player reaches [member waypoint]).
## Optionally opens a Door (or anything with open(), e.g. an Elevator) on completion.

@export_multiline var text: String = "Objective"
@export var waypoint: NodePath
@export var encounter: NodePath  ## WaveSpawner that must be cleared.
@export var target: NodePath  ## Node with a `died` signal (e.g. MissionTarget).
## Any node with is_done() (polled each frame), e.g. an Elevator ride.
@export var condition: NodePath
@export var opens: NodePath  ## Door (or Elevator) opened when this step completes.
@export var reach_radius: float = 3.0
## Where the player respawns if they die while this step is active.
@export var checkpoint_spawn: NodePath
