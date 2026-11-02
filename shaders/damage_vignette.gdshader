// Damage / low-health vignette. Driven by `intensity` from the HUD.
shader_type canvas_item;

uniform float intensity : hint_range(0.0, 1.0) = 0.0;
uniform vec4 tint : source_color = vec4(1.0, 0.1, 0.4, 1.0);

void fragment() {
	float r = length(UV - 0.5);
	float v = smoothstep(0.28, 0.75, r);
	COLOR = vec4(tint.rgb, v * intensity);
}
