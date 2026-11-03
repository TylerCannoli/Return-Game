// Alternative ground surfaces to the glowing grid (neon_floor). Trial: the
// market floor test (2026-11-02). Same colour uniforms as neon_floor so a
// floor_plane can switch shader without new parameters.
//   pattern 0: flagstones   staggered stone slabs, faint glowing seams, per-slab sheen
//   pattern 1: wet asphalt  no lines; puddles are mirror-smooth, the rest is rough
//   pattern 2: hex tiles    hexagon seams, slightly brighter than flagstones
//   pattern 3: grass        matte, no lines; patchy green-teal tones (park lawn and hills)
// Static (no TIME / world_time), so it costs nothing per frame beyond the maths.
shader_type spatial;

uniform int pattern : hint_range(0, 3) = 0;
uniform vec3 base_color : source_color = vec3(0.012, 0.010, 0.016);
uniform vec4 line_color_a : source_color = vec4(1.0, 0.2, 0.9, 1.0);
uniform vec4 line_color_b : source_color = vec4(0.1, 0.75, 1.0, 1.0);
uniform float gradient_start_x = -5.0;
uniform float gradient_end_x = 5.0;
uniform float line_energy : hint_range(0.0, 16.0) = 0.7;
uniform float cell_size = 2.0;
uniform float seam_energy : hint_range(0.0, 4.0) = 0.16; // multiplies line_energy
uniform float seam_width = 0.03; // metres
uniform float puddle_amount : hint_range(0.0, 1.0) = 0.45; // asphalt: 0 = dry, 0.45 = after rain
uniform vec3 grass_color : source_color = vec3(0.14, 0.26, 0.16);
uniform float grass_glow : hint_range(0.0, 1.0) = 0.22; // faint self-light so the lawn reads at dusk

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 4; i++) {
		v += a * vnoise(p);
		p *= 2.03;
		a *= 0.5;
	}
	return v;
}

// Antialiased seam: 1 on the line, 0 away from it. d = distance in metres.
float seam(float d, float width) {
	float aa = fwidth(d) + 0.0005;
	return 1.0 - smoothstep(width * 0.5 - aa, width * 0.5 + aa, d);
}

void fragment() {
	vec2 p = world_pos.xz;
	float t = clamp((world_pos.x - gradient_start_x) / (gradient_end_x - gradient_start_x), 0.0, 1.0);
	vec3 col = mix(line_color_a.rgb, line_color_b.rgb, t);
	vec3 albedo = base_color;
	float rough = 0.12;
	float line = 0.0;
	// Wet patches on every pattern; strongest on asphalt.
	float wet = smoothstep(0.52, 0.6, fbm(p * 0.18) + puddle_amount * 0.25);

	if (pattern == 0) {
		// Running-bond slabs: rows `cell_size * 0.6` deep, slabs `cell_size` long, random row offsets.
		float slab_l = cell_size * 0.6;
		float row_h = slab_l * 0.6;
		float row = floor(p.y / row_h);
		float x = p.x / slab_l + hash(vec2(row, 3.1));
		float slab = floor(x);
		float dx = abs(fract(x) - 0.5);
		float dy = abs(fract(p.y / row_h) - 0.5);
		float d = min((0.5 - dx) * slab_l, (0.5 - dy) * row_h);
		line = seam(d, seam_width);
		float h = hash(vec2(slab, row));
		albedo *= 0.7 + 0.8 * h;
		rough = mix(0.08, 0.3, hash(vec2(row, slab + 7.0))) + 0.08 * fbm(p * 3.0);
		rough = mix(rough, 0.02, wet * 0.8);
	} else if (pattern == 1) {
		// Asphalt: grain plus big puddles; no seams.
		float grain = fbm(p * 6.0);
		albedo *= 1.6 + 1.2 * grain;
		float puddle = smoothstep(0.5, 0.56, fbm(p * 0.22 + 4.0) + (puddle_amount - 0.45) * 0.4 + 0.09);
		rough = mix(0.3 + 0.15 * grain, 0.01, puddle);
		albedo = mix(albedo, base_color * 0.5, puddle);
	} else if (pattern == 3) {
		// Grass: large soft patches plus fine mottling, fully matte.
		float patches = fbm(p * 0.05);
		float mottle = fbm(p * 1.7 + 11.0);
		albedo = grass_color * (0.6 + 0.9 * patches) * (0.85 + 0.3 * mottle);
		albedo = mix(albedo, albedo * vec3(1.4, 1.15, 0.7), smoothstep(0.55, 0.75, fbm(p * 0.11 - 3.0)));
		rough = 0.92;
	} else {
		// Hexagons, flat side up, `cell_size` across.
		vec2 q = p / cell_size;
		vec2 r = vec2(1.0, 1.7320508);
		vec2 h = r * 0.5;
		vec2 a = mod(q, r) - h;
		vec2 b = mod(q - h, r) - h;
		vec2 g = dot(a, a) < dot(b, b) ? a : b;
		vec2 id = q - g;
		vec2 ag = abs(g);
		float edge = 0.5 - max(dot(ag, normalize(r)), ag.x);
		line = seam(edge * cell_size, seam_width);
		float hh = hash(floor(id * 10.0));
		albedo *= 0.75 + 0.6 * hh;
		rough = mix(0.05, 0.2, hh);
		rough = mix(rough, 0.02, wet * 0.8);
	}

	ALBEDO = albedo;
	METALLIC = 0.0;
	SPECULAR = pattern == 3 ? 0.2 : 1.0;
	ROUGHNESS = rough;
	EMISSION = col * line_energy * seam_energy * line;
	if (pattern == 3) {
		EMISSION = albedo * grass_glow;
	}
}
