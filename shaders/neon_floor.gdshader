// Glossy black floor with a world-space glowing grid.
// Grid colour blends from colour_a to colour_b along world X (area palette).
shader_type spatial;

uniform vec3 base_color : source_color = vec3(0.006, 0.005, 0.01);
uniform vec4 line_color_a : source_color = vec4(1.0, 0.2, 0.9, 1.0);
uniform vec4 line_color_b : source_color = vec4(0.1, 0.75, 1.0, 1.0);
uniform float gradient_start_x = -5.0;
uniform float gradient_end_x = 5.0;
uniform float line_energy : hint_range(0.0, 16.0) = 0.7;
uniform float cell_size = 2.0;
uniform float line_width = 0.035; // metres
uniform float surface_roughness : hint_range(0.0, 1.0) = 0.04;
uniform float surface_specular : hint_range(0.0, 1.0) = 1.0;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = world_pos.xz / cell_size;
	vec2 dist = abs(fract(p - 0.5) - 0.5) * cell_size; // metres to nearest grid line
	vec2 aa = fwidth(world_pos.xz);
	vec2 hw = vec2(line_width * 0.5);
	vec2 lines = 1.0 - smoothstep(hw - aa, hw + aa, dist);
	float line = max(lines.x, lines.y);

	float t = clamp((world_pos.x - gradient_start_x) / (gradient_end_x - gradient_start_x), 0.0, 1.0);
	vec3 grid_col = mix(line_color_a.rgb, line_color_b.rgb, t);

	ALBEDO = base_color;
	METALLIC = 0.0;
	SPECULAR = surface_specular;
	ROUGHNESS = surface_roughness;
	EMISSION = grid_col * line_energy * line;
}
