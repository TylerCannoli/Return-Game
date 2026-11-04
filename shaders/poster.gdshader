// Paper poster pasted on a wall (readability grade test, Alley lived-in pass).
// Procedural layout per instance seed: a coloured ground, one big shape, rows of "text"
// bars, wear, and a torn edge. Lit by the area's lamps (not emissive beyond a faint
// fill), so it reads as part of the wall, not as another neon sign.
shader_type spatial;
render_mode cull_back;

instance uniform float seed = 0.0;
instance uniform vec4 tint : source_color = vec4(1.0, 0.3, 0.6, 1.0);
uniform float fill_glow = 0.04;

float ph(vec2 p) {
	uvec2 q = uvec2(ivec2(floor(p)) + ivec2(32768));
	uint h = q.x * 1597334677u ^ q.y * 3812015801u;
	h = (h ^ (h >> 16u)) * 2246822519u;
	return float(h >> 8u) / 16777216.0;
}

float pn(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(ph(i), ph(i + vec2(1, 0)), u.x), mix(ph(i + vec2(0, 1)), ph(i + vec2(1, 1)), u.x), u.y);
}

void fragment() {
	vec2 uv = UV;
	float s = seed * 13.17;
	// Torn edges: bottom and one corner ragged.
	float tear = pn(vec2(uv.x * 18.0 + s, s)) * 0.08 + pn(vec2(uv.x * 60.0, s + 3.0)) * 0.02;
	float corner = ph(vec2(s, 1.0)) > 0.5 ? smoothstep(0.75, 1.0, uv.x) * smoothstep(0.7, 1.0, uv.y) * 0.4 : 0.0;
	if (uv.y > 1.0 - tear - corner || uv.y < pn(vec2(uv.x * 25.0, s + 9.0)) * 0.015) {
		discard;
	}
	vec3 ground = mix(vec3(0.85, 0.82, 0.75), tint.rgb, step(0.45, ph(vec2(s, 2.0))));
	vec3 ink = mix(vec3(0.05), tint.rgb * 0.6, step(0.5, ph(vec2(s, 4.0))));
	vec3 col = ground;
	// Big shape: circle or band in the upper half.
	vec2 c = vec2(0.5, 0.32 + 0.1 * ph(vec2(s, 5.0)));
	float big = ph(vec2(s, 6.0)) > 0.5
			? step(length((uv - c) * vec2(1.0, 0.8)), 0.22 + 0.08 * ph(vec2(s, 7.0)))
			: step(abs(uv.y - c.y), 0.09) * step(0.12, uv.x) * step(uv.x, 0.88);
	col = mix(col, ink, big);
	// Headline + text rows in the lower half.
	float rows = step(0.58, uv.y) * step(uv.y, 0.9);
	float row_id = floor(uv.y * 26.0);
	float bar = step(0.35, fract(uv.y * 26.0)) * step(0.1, uv.x) * step(uv.x, 0.25 + 0.65 * ph(vec2(row_id, s)));
	float head = step(0.5, uv.y) * step(uv.y, 0.56) * step(0.1, uv.x) * step(uv.x, 0.9);
	col = mix(col, ink, max(rows * bar * 0.85, head));
	// Wear: faded, water-stained patches and streaks.
	float wear = pn(uv * vec2(6.0, 4.0) + s) * 0.6 + pn(vec2(uv.x * 30.0, uv.y * 2.0) + s) * 0.4;
	col *= mix(1.0, 0.45, smoothstep(0.45, 0.85, wear));
	ALBEDO = col * 0.55;
	ROUGHNESS = mix(0.75, 0.3, smoothstep(0.5, 0.9, wear)); // wet patches catch the lamps
	SPECULAR = 0.35;
	EMISSION = col * fill_glow;
}
