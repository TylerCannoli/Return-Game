// Emissive edge lines. One shared material; colour per object via instance uniform.
// See docs/specs/01-neon-look.md.
shader_type spatial;
render_mode cull_disabled, specular_disabled;

instance uniform vec4 line_color : source_color = vec4(1.0, 0.2, 0.9, 1.0);
uniform float energy : hint_range(0.0, 16.0) = 1.8;

void fragment() {
	ALBEDO = vec3(0.0);
	ROUGHNESS = 1.0;
	EMISSION = line_color.rgb * energy;
}
