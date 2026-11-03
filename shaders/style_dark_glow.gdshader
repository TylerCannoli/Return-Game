// Style test "dark solid + selected glow": glow strips (preview, scenes/dev/style_dark.tscn).
// Blue/cyan glow that turns magenta toward the screen-right side of the figure, measured
// in view space from the object's vertical axis, so it holds while the camera moves.
shader_type spatial;
render_mode cull_disabled, specular_disabled;

uniform vec4 color_main : source_color = vec4(0.2, 0.62, 1.0, 1.0);
uniform vec4 color_side : source_color = vec4(1.0, 0.22, 0.92, 1.0);
uniform float side_start = -0.02; // metres right of the axis where magenta starts
uniform float side_end = 0.24;    // ... and is full
uniform float whiten : hint_range(0.0, 1.0) = 0.0; // hot accents: toward white
uniform float energy : hint_range(0.0, 16.0) = 2.6;

varying float side;

void vertex() {
	vec3 vp = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 axis = (MODELVIEW_MATRIX * vec4(0.0, VERTEX.y, 0.0, 1.0)).xyz;
	side = vp.x - axis.x;
}

void fragment() {
	vec3 c = mix(color_main.rgb, color_side.rgb, smoothstep(side_start, side_end, side));
	c = mix(c, vec3(0.85, 0.95, 1.0), whiten);
	ALBEDO = vec3(0.0);
	ROUGHNESS = 1.0;
	EMISSION = c * energy;
}
