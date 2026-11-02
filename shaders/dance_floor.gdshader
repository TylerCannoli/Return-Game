// PRISM dance floor: 1 m light-up tiles. Colours reshuffle every 2 beats, tiles
// flash on each beat. Driven by the `beat` global (world time, so Surge freezes it).
shader_type spatial;

global uniform float beat;
uniform vec4 color_a : source_color = vec4(0.69, 0.15, 1.0, 1.0);
uniform vec4 color_b : source_color = vec4(1.0, 0.18, 0.6, 1.0);
uniform vec4 color_c : source_color = vec4(0.3, 1.0, 0.42, 1.0);
uniform float tile_size = 1.0;
uniform float energy : hint_range(0.0, 8.0) = 1.8;

varying vec3 wp;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

void vertex() {
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 cell = floor(wp.xz / tile_size);
	vec2 f = fract(wp.xz / tile_size);
	float r = hash(cell + floor(beat / 2.0) * 13.0);
	vec3 col = r < 0.33 ? color_a.rgb : (r < 0.66 ? color_b.rgb : color_c.rgb);
	float lit = step(0.45, hash(cell * 1.7 + floor(beat) * 7.0));
	float pulse = pow(1.0 - fract(beat), 2.5);
	float inner = 1.0 - smoothstep(0.42, 0.46, max(abs(f.x - 0.5), abs(f.y - 0.5)));
	ALBEDO = vec3(0.01);
	ROUGHNESS = 0.08;
	SPECULAR = 0.8;
	EMISSION = col * energy * lit * (0.2 + 0.8 * pulse) * inner + col * 0.12 * (1.0 - inner);
}
