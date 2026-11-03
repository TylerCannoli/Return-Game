// Additive radial floor glow under a grenade explosion (scripts/combat/explosion.gd).
// Intensity is driven from script in world time; no TIME here.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec4 glow_color : source_color = vec4(1.0, 0.2, 0.8, 1.0);
uniform float intensity = 1.0;

void fragment() {
	float r = length(UV - vec2(0.5)) * 2.0;
	float core = exp(-r * r * 5.0);
	float rim = smoothstep(0.55, 0.75, r) * (1.0 - smoothstep(0.75, 0.95, r)) * 0.35;
	ALBEDO = glow_color.rgb * (core + rim) * intensity;
	ALPHA = 1.0;
}
