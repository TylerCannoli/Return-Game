// Style test B (dev only): a body made of glowing tangled threads (scripts/dev/thread_figure.gd).
// Each strand is a camera-facing ribbon, two vertices per point:
//   CUSTOM0 = strand tangent (xyz, model space) + side (-1 / +1)
//   CUSTOM1 = arc length (m), strand seed (0..1), position along the strand (0..1), brightness
//   CUSTOM2 = body surface normal under the point (zero on loose wisps)
//   COLOR   = strand colour (linear)
// Ribbons never get thinner than min_pixels on screen (thin far threads dim instead of
// aliasing away). Additive blend: crossings and the dense outline add up to white cores.
// Animation runs on world_time (Surge slows it), never TIME.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, skip_vertex_transform, shadows_disabled, fog_disabled;

global uniform float world_time;

uniform float energy : hint_range(0.0, 16.0) = 2.4;
uniform float width = 0.0022;          // metres
uniform float min_pixels = 1.2;        // screen-space floor
uniform float crawl_speed = 0.45;      // light packets travelling along the strands
uniform float crawl_gain = 1.6;
uniform float wobble = 0.0035;         // metres of sideways shimmer
uniform float face_dim = 0.4;          // brightness where the body faces the camera (rim = 1)

varying float v_side;
varying float v_bright;

void vertex() {
	vec3 p = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 t = mat3(MODELVIEW_MATRIX) * CUSTOM0.xyz;
	vec3 view = normalize(-p);
	vec3 sdir = cross(t, view);
	float sl = length(sdir);
	sdir = sl > 1e-5 ? sdir / sl : vec3(1.0, 0.0, 0.0);
	float px = 2.0 * max(-p.z, 0.01) / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
	float w = max(width, px * min_pixels);
	float s = CUSTOM1.x;
	float seed = CUSTOM1.y;
	float u = CUSTOM1.z;
	// Sideways shimmer: a slow travelling wave whose amplitude breathes per strand.
	float wob = sin(s * 21.0 - world_time * 2.3 + seed * 37.0) * sin(world_time * 0.9 + seed * 11.0);
	p += sdir * (CUSTOM0.w * 0.5 * w + wob * wobble);
	VERTEX = p;
	NORMAL = view;
	v_side = CUSTOM0.w;
	// Light packets crawling along each strand at its own speed and direction.
	float dir = seed > 0.5 ? 1.0 : -1.0;
	float ph = fract(s * 0.9 - dir * world_time * crawl_speed * (0.6 + seed) + seed * 13.0);
	float pulse = smoothstep(0.0, 0.05, ph) * (1.0 - smoothstep(0.05, 0.22, ph));
	float tips = mix(0.25, 1.0, smoothstep(0.0, 0.05, u) * smoothstep(1.0, 0.9, u));
	// Keep the light per pixel roughly constant when the ribbon is held at min_pixels.
	float thin = sqrt(width / w);
	// Outline emphasis: threads on surfaces seen edge-on are bright, those facing the
	// camera dim, so black shows through the middle of the body (as in a scribble).
	float rim = 1.0;
	if (dot(CUSTOM2.xyz, CUSTOM2.xyz) > 0.01) {
		vec3 nv = normalize(mat3(MODELVIEW_MATRIX) * CUSTOM2.xyz);
		rim = mix(face_dim, 1.0, pow(1.0 - abs(dot(nv, view)), 1.5));
	}
	v_bright = max(CUSTOM1.w, 0.0) * rim * tips * thin * (0.7 + crawl_gain * pulse);
}

void fragment() {
	// Clamped: thin ribbons extrapolate varyings past the edge (negative light otherwise).
	float edge = clamp(1.0 - v_side * v_side, 0.0, 1.0);
	ALBEDO = max(COLOR.rgb * energy * v_bright, vec3(0.0));
	ALPHA = edge;
}
