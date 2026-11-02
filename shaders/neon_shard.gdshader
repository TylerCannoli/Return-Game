// Shatter shards (MultiMesh). Colour per instance (COLOR), fade in INSTANCE_CUSTOM.x.
shader_type spatial;
render_mode cull_disabled, specular_disabled;

uniform float energy : hint_range(0.0, 8.0) = 0.9;

varying vec3 v_color;
varying float v_fade;

void vertex() {
	v_color = COLOR.rgb;
	v_fade = INSTANCE_CUSTOM.x;
}

void fragment() {
	ALBEDO = vec3(0.0);
	ROUGHNESS = 1.0;
	EMISSION = v_color * energy * v_fade;
}
