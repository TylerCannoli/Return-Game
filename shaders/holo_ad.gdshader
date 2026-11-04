// Hologram advert (readability grade test, Alley lived-in pass): a translucent panel of
// light with a logo shape, scrolling glyph rows, scanlines and the odd glitch. Glow tier
// (scaled by neon_tiers.z). Runs on world_time, so Surge slows it.
shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;

global uniform float world_time;
global uniform vec4 neon_tiers;
instance uniform float seed = 0.0;
instance uniform vec4 tint : source_color = vec4(0.2, 1.0, 0.9, 1.0);
uniform float energy = 1.4;

float hh(vec2 p) {
	uvec2 q = uvec2(ivec2(floor(p)) + ivec2(32768));
	uint h = q.x * 1597334677u ^ q.y * 3812015801u;
	h = (h ^ (h >> 16u)) * 2246822519u;
	return float(h >> 8u) / 16777216.0;
}

void fragment() {
	vec2 uv = UV;
	float t = world_time;
	// Glitch: every few seconds a band of rows jumps sideways for a moment.
	float g_slot = floor(t * 2.0 + seed);
	float glitch = step(0.9, hh(vec2(g_slot, seed)));
	float band = step(abs(uv.y - hh(vec2(g_slot, seed + 1.0))), 0.06);
	uv.x += glitch * band * (hh(vec2(g_slot, seed + 2.0)) - 0.5) * 0.2;
	// Frame.
	float frame = 1.0 - step(0.03, uv.x) * step(uv.x, 0.97) * step(0.02, uv.y) * step(uv.y, 0.98);
	// Logo: a ring with a slash, top third.
	vec2 c = (uv - vec2(0.5, 0.22)) * vec2(1.0, 2.2 * (1.0 / max(0.01, 1.0)));
	float r = length(c);
	float ring = smoothstep(0.03, 0.0, abs(r - 0.2)) + smoothstep(0.025, 0.0, abs(c.x + c.y * 0.6)) * step(r, 0.2);
	// Glyph rows scrolling upward in the lower part.
	vec2 g = vec2(uv.x * 7.0, uv.y * 18.0 - t * 0.6);
	vec2 gid = floor(g);
	vec2 gf = fract(g);
	float glyph = step(0.45, hh(gid + seed)) * step(0.15, gf.x) * step(gf.x, 0.85) * step(0.25, gf.y) * step(gf.y, 0.75);
	glyph *= step(0.45, uv.y) * step(uv.y, 0.95) * step(0.08, uv.x) * step(uv.x, 0.92);
	// Scanlines + slow flicker.
	float scan = 0.75 + 0.25 * sin((uv.y * 160.0 - t * 4.0) * 3.14159);
	float flick = 0.85 + 0.15 * step(0.3, hh(vec2(floor(t * 12.0), seed)));
	float body = 0.06 + frame * 0.9 + ring * 1.1 + glyph * 0.7;
	vec3 col = tint.rgb * body * scan * flick * (1.0 + glitch * band * 0.8);
	// Unshaded: ALBEDO is the output colour (EMISSION is ignored in this mode).
	ALBEDO = col * energy * neon_tiers.z;
}
