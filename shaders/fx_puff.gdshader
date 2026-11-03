// Soft round camera-facing particle (fire tongues, embers, steam). Colour from the
// particle COLOR (HDR allowed); bright colours bloom (fire), dim ones read as haze (steam).
// Own shader (not shared), so the billboard MODELVIEW override is safe. Spec 21.
shader_type spatial;
render_mode unshaded, depth_draw_never, cull_disabled, shadows_disabled;

uniform float energy = 2.5;
uniform float softness : hint_range(0.05, 1.0) = 0.8;
uniform float opacity : hint_range(0.0, 1.0) = 1.0;

void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
	MODELVIEW_MATRIX = MODELVIEW_MATRIX * mat4(
		vec4(length(MODEL_MATRIX[0].xyz), 0.0, 0.0, 0.0),
		vec4(0.0, length(MODEL_MATRIX[1].xyz), 0.0, 0.0),
		vec4(0.0, 0.0, length(MODEL_MATRIX[2].xyz), 0.0),
		vec4(0.0, 0.0, 0.0, 1.0));
}

void fragment() {
	float d = length(UV - vec2(0.5)) * 2.0;
	float a = 1.0 - smoothstep(1.0 - softness, 1.0, d);
	ALBEDO = COLOR.rgb * energy;
	ALPHA = clamp(a * COLOR.a * opacity, 0.0, 1.0);
}
