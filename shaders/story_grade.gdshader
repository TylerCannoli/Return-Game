// Story colour grade: desaturate everything except hues near `keep_hue`
// (the daughter's yellow), plus darkening and blur-ish double vision.
shader_type canvas_item;

uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform float desaturate : hint_range(0.0, 1.0) = 0.0;
uniform float keep_hue : hint_range(0.0, 1.0) = 0.14;   // yellow
uniform float keep_width : hint_range(0.0, 0.5) = 0.06;
uniform float darken : hint_range(0.0, 1.0) = 0.0;
uniform float double_vision : hint_range(0.0, 0.05) = 0.0;
uniform float blur : hint_range(0.0, 4.0) = 0.0;

vec3 rgb2hsv(vec3 c) {
	vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
	vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
	vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
	float d = q.x - min(q.w, q.y);
	float e = 1.0e-10;
	return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + e)), d / (q.x + e), q.x);
}

void fragment() {
	vec2 uv = SCREEN_UV;
	vec3 col = textureLod(screen_tex, uv, blur).rgb;
	if (double_vision > 0.0) {
		col = mix(col, textureLod(screen_tex, uv + vec2(double_vision, double_vision * 0.3), blur).rgb, 0.4);
	}
	vec3 hsv = rgb2hsv(col);
	float hd = abs(hsv.x - keep_hue);
	hd = min(hd, 1.0 - hd);
	float keep = (1.0 - smoothstep(keep_width, keep_width * 2.0, hd)) * smoothstep(0.25, 0.45, hsv.y);
	float lum = dot(col, vec3(0.299, 0.587, 0.114));
	col = mix(col, vec3(lum), desaturate * (1.0 - keep));
	vec2 c = uv - 0.5;
	col *= 1.0 - darken * smoothstep(0.15, 0.75, length(c)) - darken * 0.25;
	COLOR = vec4(col, 1.0);
}
