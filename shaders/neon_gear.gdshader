// Character gear (armour, hats, accessories): faces, glowing edge prisms and
// the inverted-hull outline shell merged into ONE mesh and one draw call.
// Vertex COLOR flags the part: R = edge line, G = outline shell, B = glow.
// The shell is drawn by discarding its front faces (cull is disabled).
// Also the rigged character body (skinned, fill = 1; neon_body_rig.tres, spec 20).
// See docs/specs/13-gear-armour.md.
shader_type spatial;
render_mode cull_disabled;

instance uniform vec4 line_color : source_color = vec4(1.0, 0.6, 0.3, 1.0);
instance uniform vec4 glow_color : source_color = vec4(1.0, 0.9, 0.8, 1.0);
instance uniform float flash = 0.0;
// 0 = dark metallic armour faces; 1 = the body's dim fill + rim (accessories).
instance uniform float fill = 0.0;
// 1 = faces and glow hidden, only edges + outline drawn (the slow shatter's held
// facets stand in for the faces, Shatter._adopt).
instance uniform float hide_faces = 0.0;

uniform float line_energy : hint_range(0.0, 8.0) = 1.5;
uniform float glow_energy : hint_range(0.0, 16.0) = 2.4;
uniform float shell_energy : hint_range(0.0, 8.0) = 2.6;
uniform float fill_energy : hint_range(0.0, 2.0) = 0.05;
uniform float rim_energy : hint_range(0.0, 4.0) = 0.12;
uniform float armour_rim : hint_range(0.0, 4.0) = 0.05;
uniform float rim_power : hint_range(0.5, 8.0) = 3.0;
uniform vec3 armour_base : source_color = vec3(0.02, 0.02, 0.026);
uniform float width = 0.008;          // shell width, metres at close range
uniform float width_per_metre = 0.001;
uniform float max_width = 0.035;

varying vec3 v_flags;

void vertex() {
	v_flags = COLOR.rgb;
	if (COLOR.g > 0.5) {
		float dist = length((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz);
		VERTEX += normalize(NORMAL) * min(width + dist * width_per_metre, max_width);
	}
}

void fragment() {
	vec3 c = line_color.rgb;
	vec3 white = vec3(flash * 3.0);
	if (v_flags.g > 0.5) {
		if (FRONT_FACING) {
			discard;
		}
		ALBEDO = vec3(0.0);
		ROUGHNESS = 1.0;
		SPECULAR = 0.0;
		EMISSION = c * shell_energy + white;
	} else if (v_flags.r > 0.5) {
		ALBEDO = vec3(0.0);
		ROUGHNESS = 1.0;
		SPECULAR = 0.0;
		EMISSION = c * line_energy + white;
	} else if (v_flags.b > 0.5) {
		if (!FRONT_FACING || hide_faces > 0.5) {
			discard;
		}
		ALBEDO = vec3(0.0);
		ROUGHNESS = 1.0;
		SPECULAR = 0.0;
		EMISSION = glow_color.rgb * glow_energy + white;
	} else {
		if (!FRONT_FACING || hide_faces > 0.5) {
			discard;
		}
		float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), rim_power);
		ALBEDO = mix(armour_base, c * 0.03 * step(0.001, fill_energy + rim_energy), fill);
		METALLIC = mix(0.7, 0.0, fill);
		ROUGHNESS = mix(0.3, 0.35, fill);
		SPECULAR = mix(0.5, 0.0, fill);
		EMISSION = c * mix(armour_rim * fres, fill_energy + rim_energy * fres, fill) + white * mix(0.5, 1.0, fill);
	}
}
