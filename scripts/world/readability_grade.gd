class_name ReadabilityGrade
extends Node
## Test (2026-11-03, docs/rendering.md section 4): ranks neon brightness so the
## things that matter stand out. Sets the neon_tiers / neon_fade / neon_vm global
## shader uniforms for this scene and puts them back to neutral on exit, so other
## scenes keep their look. Also raises the bloom threshold so only bright tiers bloom.
## Pass `nograde` on the command line (user args) to compare against the old look.

## Architecture lines (buildings, walls, kit pieces).
@export_range(0.0, 2.0, 0.05) var architecture: float = 0.35
## Prop outlines (bins, crates, bags, railings).
@export_range(0.0, 2.0, 0.05) var props: float = 0.15
## Glow parts: signs, lamps, tubes, solid-glow boxes.
@export_range(0.0, 2.0, 0.05) var glow: float = 1.0
## Faint panel lines on wall faces.
@export_range(0.0, 2.0, 0.05) var panels: float = 0.5
## Distance fade for architecture and props (glow is exempt).
@export var fade_near: float = 12.0
@export var fade_far: float = 45.0
@export_range(0.0, 1.0, 0.05) var fade_floor: float = 0.3
## First-person arms and gun.
@export_range(0.0, 2.0, 0.05) var viewmodel: float = 0.6
## Bloom threshold while the grade is on (the environment default is 1.0).
@export var glow_threshold: float = 1.3

const NEUTRAL_TIERS: Vector4 = Vector4(1, 1, 1, 1)
const NEUTRAL_FADE: Vector4 = Vector4(0, 0, 1, 0)

var active: bool = false
var _env: Environment
var _old_threshold: float = 1.0


func _ready() -> void:
	if "nograde" in OS.get_cmdline_user_args():
		return
	active = true
	RenderingServer.global_shader_parameter_set(&"neon_tiers", Vector4(architecture, props, glow, panels))
	RenderingServer.global_shader_parameter_set(&"neon_fade", Vector4(fade_near, fade_far, fade_floor, 1.0))
	RenderingServer.global_shader_parameter_set(&"neon_vm", viewmodel)
	_apply_bloom.call_deferred()


func _apply_bloom() -> void:
	var we: WorldEnvironment = _find_environment(get_tree().current_scene)
	if we == null or we.environment == null:
		return
	# Changed in place (SsrZone may hold a duplicate of its own) and restored on exit.
	_env = we.environment
	_old_threshold = _env.glow_hdr_threshold
	_env.glow_hdr_threshold = glow_threshold


func _exit_tree() -> void:
	if not active:
		return
	RenderingServer.global_shader_parameter_set(&"neon_tiers", NEUTRAL_TIERS)
	RenderingServer.global_shader_parameter_set(&"neon_fade", NEUTRAL_FADE)
	RenderingServer.global_shader_parameter_set(&"neon_vm", 1.0)
	if _env != null:
		_env.glow_hdr_threshold = _old_threshold


static func _find_environment(root: Node) -> WorldEnvironment:
	if root == null:
		return null
	if root is WorldEnvironment:
		return root
	for c: Node in root.get_children():
		var found: WorldEnvironment = _find_environment(c)
		if found != null:
			return found
	return null
