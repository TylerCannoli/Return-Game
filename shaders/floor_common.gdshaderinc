// Shared helpers for the floor shaders (neon_floor, neon_paving). docs/rendering.md.
// Everything here is precision-safe far from the origin (the chase runs to z -1500):
// noise hashes integer cell ids instead of sin() of large numbers, which used to turn the
// asphalt grain into blocky squares once |x|,|z| reached a few tens of metres.

// Integer hash of a cell id -> [0, 1).
float fc_hash_cell(vec2 cell) {
	uvec2 q = uvec2(ivec2(cell) + ivec2(32768)) * uvec2(1597334673u, 3812015801u);
	uint n = (q.x ^ q.y) * 1597334673u;
	return float(n >> 8u) * (1.0 / 16777216.0);
}

// Hash of any small vec2 (cell ids, row numbers) without sin(): Dave Hoskins' hash12.
float fc_hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float fc_vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = p - i;
	vec2 u = f * f * (3.0 - 2.0 * f);
	float a = fc_hash_cell(i);
	float b = fc_hash_cell(i + vec2(1.0, 0.0));
	float c = fc_hash_cell(i + vec2(0.0, 1.0));
	float d = fc_hash_cell(i + vec2(1.0, 1.0));
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

// fbm whose octaves fade out once they get finer than ~2 pixels (px = metres per pixel
// in the noise's own units), so distant ground converges to its average instead of
// shimmering when the camera moves.
float fc_fbm(vec2 p, float px) {
	float v = 0.0;
	float a = 0.5;
	float f = 1.0;
	for (int i = 0; i < 4; i++) {
		float keep = 1.0 - smoothstep(0.25, 0.6, px * f);
		v += a * mix(0.5, fc_vnoise(p * f), keep);
		f *= 2.03;
		a *= 0.5;
	}
	return v;
}

// Antialiased grid line coverage along one axis ("pristine grid", Ben Golus): coord in cell
// units, width = line width in cell units. Converges to the line's true coverage with
// distance, so far grids neither moiré nor brighten.
float fc_line(float coord, float width) {
	float dd = max(fwidth(coord), 1e-5);
	float draw_w = clamp(width, dd, 0.5);
	float aa = dd * 1.5;
	float g = 1.0 - abs(fract(coord) * 2.0 - 1.0);
	float l = smoothstep(draw_w + aa, draw_w - aa, g);
	l *= clamp(width / draw_w, 0.0, 1.0);
	return mix(l, width, clamp(dd * 2.0 - 1.0, 0.0, 1.0));
}

// Same, but with an explicit derivative (for coordinates with jumps, e.g. offset rows).
float fc_line_d(float coord, float width, float dd) {
	dd = max(dd, 1e-5);
	float draw_w = clamp(width, dd, 0.5);
	float aa = dd * 1.5;
	float g = 1.0 - abs(fract(coord) * 2.0 - 1.0);
	float l = smoothstep(draw_w + aa, draw_w - aa, g);
	l *= clamp(width / draw_w, 0.0, 1.0);
	return mix(l, width, clamp(dd * 2.0 - 1.0, 0.0, 1.0));
}

// Antialiased seam from a distance field (metres): 1 on the line, fading to the line's
// coverage once it is thinner than a pixel.
float fc_seam(float d, float width, float px) {
	float aa = px + 0.0005;
	float l = 1.0 - smoothstep(width * 0.5 - aa, width * 0.5 + aa, d);
	return l * clamp(width / max(px * 2.0, width), 0.25, 1.0);
}

// Specular antialiasing: glossy floors get a little rougher where a pixel covers a lot of
// ground (far away, grazing angles), which removes sparkle and point-light fireflies.
float fc_spec_aa(float rough, float px) {
	return clamp(sqrt(rough * rough + min(px * 0.02, 0.0008)), 0.0, 1.0);
}

// Direct-light specular for the floors (used from their light() functions). GGX with two
// changes for night streets:
//  * analytic lights never see roughness below `min_rough`, so a near-mirror puddle doesn't
//    turn a lamp into a one-pixel firefly (SSR still gets the real roughness);
//  * `streak` stretches the lobe along the view direction projected onto the floor, so a lamp's
//    highlight on wet ground is a soft vertical streak instead of a round hot disc.
// Returns the specular term (multiply by ATTENUATION * LIGHT_COLOR * SPECULAR_AMOUNT).
float fc_floor_spec(vec3 n, vec3 v, vec3 l, float rough, float streak, float f0, float min_rough) {
	float ndl = clamp(dot(n, l), 0.0, 1.0);
	float ndv = clamp(dot(n, v), 1e-3, 1.0);
	vec3 h = normalize(l + v);
	float ndh = clamp(dot(n, h), 0.0, 1.0);
	float r = max(rough, min_rough);
	float a = r * r;
	vec3 t = v - n * dot(v, n);
	float tl = length(t);
	t = tl > 1e-4 ? t / tl : vec3(1.0, 0.0, 0.0);
	vec3 b = cross(n, t);
	float at = a * mix(1.0, 3.2, streak);
	float ab = a * mix(1.0, 0.85, streak);
	float th = dot(t, h);
	float bh = dot(b, h);
	float d = th * th / (at * at) + bh * bh / (ab * ab) + ndh * ndh;
	float dist = 1.0 / (PI * at * ab * d * d);
	float k = a * 0.5;
	float vis = 0.25 / ((ndl * (1.0 - k) + k) * (ndv * (1.0 - k) + k));
	float f = f0 + (1.0 - f0) * pow(1.0 - clamp(dot(l, h), 0.0, 1.0), 5.0);
	return dist * vis * f * ndl;
}
