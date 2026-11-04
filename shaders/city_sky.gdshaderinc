// Night city sky for the readability grade (docs/rendering.md section 4): light-pollution
// haze at the horizon, low clouds lit from below, two layers of distant tower silhouettes
// with lit windows and red beacons, and a few flying cars crossing. All procedural, no
// geometry. Moves in world time (Surge slows it). The radiance pass gets plain black so
// reflections and ambient are unchanged. Drawn on a camera-following dome (city_dome.gdshader):
// a Sky resource re-rendered its radiance every frame because the clouds move (~1 ms).

global uniform float world_time;

uniform vec3 haze_color : source_color = vec3(0.32, 0.12, 0.42);
uniform vec3 zenith_color : source_color = vec3(0.012, 0.008, 0.03);
uniform float haze_energy = 0.9;
uniform vec3 cloud_color : source_color = vec3(0.45, 0.18, 0.5);
uniform float cloud_amount : hint_range(0.0, 1.0) = 0.55;
uniform vec3 window_warm : source_color = vec3(1.0, 0.72, 0.42);
uniform vec3 window_cool : source_color = vec3(0.45, 0.85, 1.0);
uniform float window_energy = 1.3;
uniform float skyline_height = 0.16; // tallest near tower, in elevation (sin)

float sk_hash(vec2 p) {
	uvec2 q = uvec2(ivec2(floor(p)) + ivec2(32768));
	uint h = q.x * 1597334677u ^ q.y * 3812015801u;
	h = (h ^ (h >> 16u)) * 2246822519u;
	return float(h >> 8u) / 16777216.0;
}

float sk_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(sk_hash(i), sk_hash(i + vec2(1, 0)), u.x),
			mix(sk_hash(i + vec2(0, 1)), sk_hash(i + vec2(1, 1)), u.x), u.y);
}

float sk_fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 4; i++) {
		v += sk_noise(p) * a;
		p = p * 2.07 + vec2(5.3, 1.7);
		a *= 0.5;
	}
	return v;
}

// One skyline layer. az = azimuth (radians), el = elevation (sin). Returns
// (coverage, window glow, beacon) for towers whose cells are `cells` per full turn.
vec3 skyline(float az, float el, float cells, float hmin, float hmax, float seed, float aa) {
	float x = (az / 6.2831853 + 0.5) * cells;
	float id = floor(x);
	float fx = fract(x);
	float r = sk_hash(vec2(id, seed));
	if (r < 0.18) {
		return vec3(0.0); // gap between towers
	}
	float h = mix(hmin, hmax, pow(sk_hash(vec2(id, seed + 7.0)), 1.6));
	// Inset each tower a little so neighbours separate; some get a stepped top.
	float inset = 0.06 + 0.1 * sk_hash(vec2(id, seed + 3.0));
	float side = min(smoothstep(inset - aa, inset + aa, fx), smoothstep(inset - aa, inset + aa, 1.0 - fx));
	float step_top = sk_hash(vec2(id, seed + 11.0)) > 0.6 && abs(fx - 0.5) > 0.22 ? h * 0.85 : h;
	float cover = side * (1.0 - smoothstep(step_top - aa * 0.02, step_top + aa * 0.02, el)) * step(-0.05, el);
	if (cover <= 0.0) {
		return vec3(0.0);
	}
	// Windows: a grid in (fx, el); about a quarter lit, flickering rarely.
	float wx = fx * (14.0 + 10.0 * sk_hash(vec2(id, seed + 5.0)));
	float wy = el * 260.0;
	vec2 wid = vec2(floor(wx) + id * 31.0, floor(wy));
	float lit = step(0.74, sk_hash(wid + seed));
	lit *= step(0.12, fract(world_time * 0.02 + sk_hash(wid + 1.3)) ) ;
	vec2 wf = fract(vec2(wx, wy));
	float pane = step(0.25, wf.x) * step(wf.x, 0.75) * step(0.3, wf.y) * step(wf.y, 0.8);
	float win = lit * pane * smoothstep(0.0, 0.01, step_top - el);
	// Red beacon on the tallest towers, blinking.
	float beacon = 0.0;
	if (h > hmax * 0.75) {
		float bx = abs(fx - 0.5);
		float by = abs(el - step_top - 0.004);
		float blink = step(0.5, fract(world_time * 0.5 + r * 3.0));
		beacon = blink * (1.0 - smoothstep(0.0, 0.012, bx)) * (1.0 - smoothstep(0.0, 0.003, by));
	}
	return vec3(cover, win, beacon);
}

vec3 city(vec3 eyedir) {
	vec3 d = normalize(eyedir);
	float el = d.y;
	float az = atan(d.x, d.z);
	float aa = fwidth(az) * 1.5 + 1e-4;

	// Haze: strong at the horizon, falling off quickly upward.
	float haze = exp(-max(el, 0.0) * 9.0) * 0.75 + exp(-max(el, 0.0) * 2.2) * 0.25;
	vec3 col = mix(zenith_color, haze_color * haze_energy, haze);

	// Clouds on a plane above the city, lit from below (brighter towards the horizon).
	if (el > 0.02) {
		vec2 uv = d.xz / (el + 0.08) * 0.9 + vec2(world_time * 0.004, world_time * 0.0015);
		float c = sk_fbm(uv * 3.0);
		float dens = smoothstep(0.85 - cloud_amount * 0.6, 1.05 - cloud_amount * 0.6, c);
		float lit = 0.45 + 0.55 * exp(-el * 3.0);
		// Thin high veil: low contrast, covers most of the sky so even a narrow gap shows cloud.
		float veil = smoothstep(0.3, 0.75, sk_fbm(uv * 1.7 + 11.0));
		col = mix(col, cloud_color * lit * 0.55, veil * 0.6 * smoothstep(0.02, 0.12, el));
		col = mix(col, cloud_color * lit, dens * smoothstep(0.02, 0.12, el) * 0.85);
	}

	// Far layer (hazy, short) then near layer (dark, taller).
	vec3 far_l = skyline(az, el, 220.0, 0.02, skyline_height * 0.55, 1.0, aa * 220.0 / 6.283);
	vec3 far_col = mix(haze_color * haze_energy * 0.55, vec3(0.02, 0.012, 0.03), 0.5);
	col = mix(col, far_col + far_l.y * window_warm * window_energy * 0.25, far_l.x);
	vec3 near_l = skyline(az + 0.37, el, 120.0, 0.03, skyline_height, 2.0, aa * 120.0 / 6.283);
	vec3 win_col = mix(window_warm, window_cool, step(0.6, sk_hash(vec2(floor(az * 40.0), 9.0))));
	col = mix(col, vec3(0.008, 0.006, 0.014) + near_l.y * win_col * window_energy * 0.6, near_l.x);
	col += (far_l.z + near_l.z) * vec3(3.0, 0.15, 0.1);

	// Flying cars: a few points on fixed lanes, white head light and a short red tail.
	for (int i = 0; i < 6; i++) {
		float fi = float(i);
		float lane_el = 0.06 + 0.05 * sk_hash(vec2(fi, 21.0));
		float speed = (0.02 + 0.03 * sk_hash(vec2(fi, 22.0))) * (mod(fi, 2.0) < 1.0 ? 1.0 : -1.0);
		float car_az = fract(sk_hash(vec2(fi, 23.0)) + world_time * speed) * 6.2831853 - 3.1415926;
		float dx = az - car_az;
		dx = mod(dx + 3.1415926, 6.2831853) - 3.1415926;
		float dy = el - lane_el;
		float head = exp(-(dx * dx + dy * dy * 9.0) / 0.0000035);
		float tail_dx = dx * sign(speed);
		float tail = exp(-dy * dy / 0.0000012) * smoothstep(0.0, -0.002, tail_dx) * smoothstep(-0.012, -0.002, tail_dx);
		col += head * vec3(4.0, 3.6, 3.0) + tail * vec3(1.6, 0.1, 0.12);
	}

	// Below the horizon: dark ground glow.
	if (el < 0.0) {
		col = mix(haze_color * haze_energy * 0.6, vec3(0.0), smoothstep(0.0, -0.15, el));
	}
	return col;
}
