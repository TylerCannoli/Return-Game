// Dark faces with optional faint panel lines (the "blueprint" detail on walls).
// Panel lines are world-aligned on each face, chosen by the face normal.

#ifdef BAKED
// Static-batched variant: colour in vertex COLOR.rgb (linear), panel strength in COLOR.a.
varying vec4 v_baked;
#else
instance uniform vec4 line_color : source_color = vec4(1.0, 0.2, 0.9, 1.0);
instance uniform float panel_strength = 0.0; // 0 = plain dark face
#endif
uniform vec3 base_color : source_color = vec3(0.012, 0.01, 0.018);
uniform float face_roughness : hint_range(0.0, 1.0) = 0.35;
uniform vec2 panel_size = vec2(2.0, 3.0); // horizontal, vertical metres
uniform float panel_line_width = 0.03;
uniform float panel_energy : hint_range(0.0, 8.0) = 0.6;
global uniform vec4 neon_tiers; // readability grade: w scales the panel lines
#include "res://shaders/wall_grime.gdshaderinc"

varying vec3 world_pos;
varying vec3 world_normal;

void vertex() {
#ifdef BAKED
	v_baked = COLOR;
#endif
#ifdef VIEWMODEL
	// Squash depth toward the near plane so first-person models never clip
	// into walls (reverse-Z: depth = w at the near plane). Writing POSITION
	// disables Godot's built-in transform, so this lives in a separate shader.
	POSITION = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0));
	POSITION.z = mix(POSITION.w, POSITION.z, 0.05);
#endif
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

float grid(vec2 p, vec2 cell) {
	vec2 dist = abs(fract(p / cell - 0.5) - 0.5) * cell;
	vec2 aa = fwidth(p);
	vec2 hw = vec2(panel_line_width * 0.5);
	vec2 l = 1.0 - smoothstep(hw - aa, hw + aa, dist);
	return max(l.x, l.y);
}

void fragment() {
	vec3 n = abs(world_normal);
	vec2 uv;
	vec2 cell;
	if (n.y > n.x && n.y > n.z) {
		uv = world_pos.xz;          // top/bottom
		cell = panel_size.xx;
	} else if (n.x > n.z) {
		uv = world_pos.zy;          // faces pointing along X
		cell = panel_size;
	} else {
		uv = world_pos.xy;          // faces pointing along Z
		cell = panel_size;
	}
#ifdef BAKED
	vec3 col = v_baked.rgb;
	float strength = v_baked.a;
#else
	vec3 col = line_color.rgb;
	float strength = panel_strength;
#endif
	float panel = strength > 0.0 ? grid(uv, cell) * strength : 0.0;
	vec3 albedo = base_color;
	float rough = face_roughness;
#ifndef VIEWMODEL
	wall_grime(world_pos, world_normal, albedo, rough);
#endif
	ALBEDO = albedo;
	ROUGHNESS = rough;
	SPECULAR = 0.3;
	EMISSION = col * panel_energy * panel * neon_tiers.w;
}
