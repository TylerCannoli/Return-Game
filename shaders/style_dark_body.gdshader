// Style test "dark solid + selected glow" (preview, scenes/dev/style_dark.tscn).
// Near-black navy faces that still read as a solid form: real lights shade the facets,
// and a fresnel rim adds cyan on the screen-left side and magenta on the screen-right.
shader_type spatial;

uniform vec3 base_color : source_color = vec3(0.018, 0.02, 0.045);
uniform vec4 rim_left : source_color = vec4(0.15, 0.45, 1.0, 1.0);
uniform vec4 rim_right : source_color = vec4(0.85, 0.15, 1.0, 1.0);
uniform float rim_energy : hint_range(0.0, 8.0) = 1.15;
uniform float rim_power : hint_range(0.5, 8.0) = 2.6;
uniform float fill_energy : hint_range(0.0, 1.0) = 0.06; // faint facet fill from above
uniform float face_roughness : hint_range(0.0, 1.0) = 0.45;

void fragment() {
	// NORMAL and VIEW are in view space here.
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float rim = pow(1.0 - facing, rim_power);
	vec3 rim_col = mix(rim_left.rgb, rim_right.rgb, smoothstep(-0.25, 0.35, NORMAL.x));
	vec3 world_n = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz;
	float up = 0.5 + 0.5 * world_n.y;
	ALBEDO = base_color;
	ROUGHNESS = face_roughness;
	SPECULAR = 0.45;
	EMISSION = rim_col * rim * rim_energy + rim_left.rgb * up * up * fill_energy;
}
