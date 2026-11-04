// Camera-following sky dome for the readability grade: draws city_sky.gdshaderinc behind
// everything (unshaded, no fog, no depth write). See CitySkyDome.
shader_type spatial;
render_mode unshaded, cull_front, fog_disabled, shadows_disabled;

#include "res://shaders/city_sky.gdshaderinc"

varying vec3 v_dir;

void vertex() {
	v_dir = (MODEL_MATRIX * vec4(VERTEX, 0.0)).xyz;
}

void fragment() {
	ALBEDO = city(normalize(v_dir));
}
