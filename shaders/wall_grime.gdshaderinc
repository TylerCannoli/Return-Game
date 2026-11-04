// Readability grade: shader-made wall surface (docs/rendering.md section 4).
// Off by default (neon_wall.x = 0): faces keep their near-black base. When on, walls get a
// dim concrete albedo with large blotches, rain streaks running down from the top and a
// damp, glossier band at the foot, so the area's lamps paint visible pools on them.
// No lines and no textures: everything comes from world position.
global uniform vec4 neon_wall; // x albedo (0 = off), y grime 0..1, z streaks 0..1, w wet foot 0..1

float wg_hash(vec2 p) {
	uvec2 q = uvec2(ivec2(floor(p)) + ivec2(32768));
	uint h = q.x * 1597334677u ^ q.y * 3812015801u;
	h = (h ^ (h >> 16u)) * 2246822519u;
	return float(h >> 8u) / 16777216.0;
}

float wg_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(wg_hash(i), wg_hash(i + vec2(1, 0)), u.x),
			mix(wg_hash(i + vec2(0, 1)), wg_hash(i + vec2(1, 1)), u.x), u.y);
}

float wg_fbm(vec2 p) {
	return wg_noise(p) * 0.55 + wg_noise(p * 2.03 + 7.1) * 0.3 + wg_noise(p * 4.1 + 3.7) * 0.15;
}

// albedo/roughness in, graded values out. wp = world position, wn = world normal.
void wall_grime(vec3 wp, vec3 wn, inout vec3 albedo, inout float rough) {
	if (neon_wall.x <= 0.0) {
		return;
	}
	vec3 n = abs(wn);
	bool vertical = n.y < 0.6;
	// Horizontal coordinate along the face.
	float u = n.x > n.z ? wp.z : wp.x;
	vec2 fp = vertical ? vec2(u, wp.y) : wp.xz;
	float blotch = wg_fbm(fp * 0.35);
	float fine = wg_noise(fp * 3.1);
	float a = neon_wall.x * mix(1.0, 0.45 + 0.9 * blotch, neon_wall.y) * (0.9 + 0.2 * fine);
	float r = rough;
	if (vertical) {
		// Streaks: thin columns (high frequency across, low along the height) that darken.
		float col = wg_noise(vec2(u * 2.6, wp.y * 0.12 + floor(u * 2.6) * 0.37));
		float streak = smoothstep(0.55, 0.85, col) * neon_wall.z;
		a *= 1.0 - 0.55 * streak;
		// Damp foot: darker and glossier in the bottom metre, catching lamp highlights.
		float foot = (1.0 - smoothstep(0.0, 1.1 + 0.5 * blotch, wp.y)) * neon_wall.w;
		a *= 1.0 - 0.35 * foot;
		r = mix(0.55 + 0.3 * blotch, 0.12, max(foot, streak * 0.5));
	} else {
		r = 0.5 + 0.35 * blotch;
	}
	// Slightly cool concrete, so coloured lamps keep their own colour on it.
	albedo = vec3(a * 0.92, a * 0.92, a);
	rough = r;
}
