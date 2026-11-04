// Alternative ground surfaces to the glowing grid (neon_floor). Trial: the
// market floor test (2026-11-02). Same colour uniforms as neon_floor so a
// floor_plane can switch shader without new parameters.
//   pattern 0: flagstones   staggered stone slabs, faint glowing seams, per-slab sheen
//   pattern 1: wet asphalt  no lines; glossy film, near-mirror puddles with damp halos
//   pattern 2: hex tiles    hexagon seams, slightly brighter than flagstones
//   pattern 3: grass        matte, no lines; patchy green-teal tones (park lawn and hills)
// Static (no TIME / world_time) unless the rain_ripples global is on (RainFx).
shader_type spatial;

#include "res://shaders/floor_common.gdshaderinc"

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
// Asphalt (pattern 1): a faint self-lit floor tinted by the area palette, so the ground between
// lights never goes pitch black and lights don't read as isolated blobs (docs/rendering.md).
uniform float fill_glow : hint_range(0.0, 0.2) = 0.006;
uniform float wet_gloss : hint_range(0.0, 1.0) = 0.65; // asphalt film of water between the puddles
varying vec3 world_pos;
varying float v_streak; // fragment -> light(): how wet (streaky highlights)
varying float v_f0;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// Rain ripples (readability grade test, RainFx): 0 = off, the shader stays static.
global uniform float rain_ripples;
global uniform float world_time;

// Expanding rings from random drops on a jittered grid; returns the surface tilt (world xz).
vec2 ripple_tilt(vec2 p, float t) {
	vec2 tilt = vec2(0.0);
	for (int layer = 0; layer < 1; layer++) {
		float cell = 0.42 + 0.17 * float(layer);
		vec2 q = p / cell + float(layer) * 0.5;
		vec2 id = floor(q);
		for (int j = -1; j <= 1; j++) {
			for (int i = -1; i <= 1; i++) {
				vec2 c = id + vec2(float(i), float(j));
				float h = fc_hash(c + float(layer) * 17.0);
				vec2 centre = c + vec2(fc_hash(c + 3.3), fc_hash(c + 7.7));
				float age = fract(t * (0.8 + 0.4 * h) + h);
				vec2 d = (q - centre) * cell;
				float dist = length(d);
				float r = age * 0.32;
				float x = (dist - r) / 0.018;
				// Derivative of a gaussian ring: pushes the normal outward then inward.
				float slope = -x * exp(-x * x) * (1.0 - age) * (1.0 - age);
				tilt += (dist > 1e-4 ? d / dist : vec2(0.0)) * slope;
			}
		}
	}
	return tilt;
}

void fragment() {
	vec2 p = world_pos.xz;
	float px = length(fwidth(p)); // metres per pixel
	float t = clamp((world_pos.x - gradient_start_x) / (gradient_end_x - gradient_start_x), 0.0, 1.0);
	vec3 col = mix(line_color_a.rgb, line_color_b.rgb, t);
	vec3 albedo = base_color;
	float rough = 0.12;
	float line = 0.0;
	float spec = 1.0;
	vec3 emit = vec3(0.0);
	// Wet patches (flagstones, hex tiles).
	float wet = 0.0;
	if (pattern == 0 || pattern == 2) {
		wet = smoothstep(0.52, 0.6, fc_fbm(p * 0.18, px * 0.18) + puddle_amount * 0.25);
	}

	if (pattern == 0) {
		// Running-bond slabs: rows `cell_size * 0.6` deep, slabs `cell_size` long, random row offsets.
		float slab_l = cell_size * 0.6;
		float row_h = slab_l * 0.6;
		float row = floor(p.y / row_h);
		float x = p.x / slab_l + fc_hash(vec2(row, 3.1));
		float slab = floor(x);
		float dx = abs(fract(x) - 0.5);
		float dy = abs(fract(p.y / row_h) - 0.5);
		float d = min((0.5 - dx) * slab_l, (0.5 - dy) * row_h);
		line = fc_seam(d, seam_width, px);
		float h = fc_hash(vec2(slab, row));
		albedo *= 0.7 + 0.8 * h;
		rough = mix(0.08, 0.3, fc_hash(vec2(row, slab + 7.0))) + 0.08 * fc_fbm(p * 3.0, px * 3.0);
		rough = mix(rough, 0.03, wet * 0.8);
	} else if (pattern == 1) {
		// Asphalt, no seams. Three layers of wetness from one field: a thin glossy film
		// everywhere (wet_gloss * puddle_amount), darker damp halos, and near-mirror puddles
		// with soft edges (hard edges read as holes cut into the light pools).
		float grain = fc_fbm(p * 6.0, px * 6.0);
		float coarse = fc_fbm(p * 0.9 + 2.0, px * 0.9);
		float field = fc_fbm(p * 0.22 + 4.0, px * 0.22) + (puddle_amount - 0.45) * 0.4 + 0.09;
		float wetness = clamp(puddle_amount / 0.45, 0.0, 1.0);
		float puddle = smoothstep(0.50, 0.58, field) * smoothstep(0.0, 0.15, puddle_amount);
		float damp = smoothstep(0.36, 0.52, field);
		albedo *= (1.6 + 1.2 * grain) * (0.85 + 0.3 * coarse);
		albedo *= mix(1.0, 0.7, damp * wetness) * mix(1.0, 0.6, puddle);
		float dry_rough = 0.62 + 0.14 * grain;
		float film_rough = mix(dry_rough, 0.1 + 0.08 * grain + 0.06 * coarse, wet_gloss * wetness);
		rough = mix(film_rough, 0.09 + 0.04 * grain, damp * wetness);
		rough = mix(rough, 0.012, puddle);
		// Dry asphalt is a weak reflector (no blown-out sun streaks on the park road).
		spec = mix(0.35, 1.0, max(wetness * 0.6, puddle));
		emit = col * fill_glow * (0.6 + 0.8 * grain) * (1.0 - 0.6 * puddle);
		if (rain_ripples > 0.0 && px < 0.05) {
			float wet_area = max(puddle, damp * 0.5) * rain_ripples * (1.0 - smoothstep(0.02, 0.05, px));
			if (wet_area > 0.02) { // dry asphalt skips the ring maths
				vec2 tilt = ripple_tilt(p, world_time) * 0.35 * wet_area;
				NORMAL = normalize((VIEW_MATRIX * vec4(tilt.x, 1.0, tilt.y, 0.0)).xyz);
			}
		}
	} else if (pattern == 3) {
		// Grass: large soft patches plus fine mottling, fully matte.
		float patches = fc_fbm(p * 0.05, px * 0.05);
		float mottle = fc_fbm(p * 1.7 + 11.0, px * 1.7);
		albedo = grass_color * (0.6 + 0.9 * patches) * (0.85 + 0.3 * mottle);
		albedo = mix(albedo, albedo * vec3(1.4, 1.15, 0.7), smoothstep(0.55, 0.75, fc_fbm(p * 0.11 - 3.0, px * 0.11)));
		rough = 0.92;
		spec = 0.2;
		emit = albedo * grass_glow;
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
		line = fc_seam(edge * cell_size, seam_width, px);
		float hh = fc_hash(floor(id * 10.0));
		albedo *= 0.75 + 0.6 * hh;
		rough = mix(0.05, 0.2, hh);
		rough = mix(rough, 0.03, wet * 0.8);
	}

	ALBEDO = albedo;
	METALLIC = 0.0;
	SPECULAR = spec;
	v_f0 = 0.08 * spec;
	v_streak = pattern == 1 ? clamp(puddle_amount / 0.45, 0.0, 1.0) : (pattern == 3 ? -1.0 : 0.35);
	ROUGHNESS = pattern == 3 ? rough : fc_spec_aa(rough, px);
	EMISSION = col * line_energy * seam_energy * line + emit;
}

void light() {
	float ndl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0);
	DIFFUSE_LIGHT += ndl * ATTENUATION * LIGHT_COLOR / PI;
	// Two lobes: the streak (wet film / puddles) plus a broad sheen, so a lamp lights a soft pool
	// on the ground around its streak instead of floating as a lone highlight.
	// The sheen is a cheap view-independent pool (a broad GGX lobe is nearly flat anyway).
	if (v_streak >= 0.0) { // grass (v_streak < 0) is matte: diffuse only
		float streak = fc_floor_spec(NORMAL, VIEW, LIGHT, ROUGHNESS, v_streak, v_f0, 0.17);
		float sheen = v_f0 * ndl * 0.12;
		SPECULAR_LIGHT += (0.7 * streak + sheen) * ATTENUATION * LIGHT_COLOR * SPECULAR_AMOUNT;
	}
}
