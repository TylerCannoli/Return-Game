// Canal water: glossy black with glowing ripple lines parallel to the quay.
// Uses the world_time global so ripples freeze in Surge.
shader_type spatial;

global uniform float world_time;
uniform vec3 base_color : source_color = vec3(0.0, 0.004, 0.012);
uniform vec4 ripple_color : source_color = vec4(0.12, 0.36, 1.0, 1.0);
uniform float ripple_energy = 1.2;
uniform float spacing = 1.6;
uniform float line_width = 0.05;

varying vec3 wp;

void vertex() {
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float wave = sin(wp.x * 0.35 + world_time * 1.1 + wp.z * 0.8) * 0.35
		+ sin(wp.x * 0.9 - world_time * 0.7) * 0.12;
	float z = wp.z + wave;
	float d = abs(fract(z / spacing - 0.5) - 0.5) * spacing;
	float aa = fwidth(z);
	float line = 1.0 - smoothstep(line_width - aa, line_width + aa, d);
	float broken = step(0.25, fract(wp.x * 0.07 + floor(z / spacing) * 0.37));
	ALBEDO = base_color;
	ROUGHNESS = 0.03;
	SPECULAR = 1.0;
	EMISSION = ripple_color.rgb * ripple_energy * line * broken;
}
