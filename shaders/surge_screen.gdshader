// Full-screen Surge effect: chromatic fringe, partial desaturation, cool tint,
// violet vignette. Driven by `intensity` = Surge.blend. See docs/specs/03-surge.md.
shader_type canvas_item;

uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform float intensity : hint_range(0.0, 1.0) = 0.0;
uniform vec3 tint : source_color = vec3(0.7, 0.85, 1.0);
uniform vec3 vignette_color : source_color = vec3(0.08, 0.0, 0.16);
uniform float fringe = 0.012;
uniform float desaturate = 0.45;

void fragment() {
	vec2 uv = SCREEN_UV;
	vec2 c = uv - 0.5;
	float r = length(c);
	vec2 offset = c * fringe * intensity * r * 2.0;
	vec3 col = vec3(
		texture(screen_tex, uv + offset).r,
		texture(screen_tex, uv).g,
		texture(screen_tex, uv - offset).b);
	float lum = dot(col, vec3(0.299, 0.587, 0.114));
	vec3 graded = mix(col, vec3(lum), desaturate) * tint * 1.2;
	col = mix(col, graded, intensity);
	float vig = smoothstep(0.35, 0.85, r);
	col = mix(col, vignette_color, vig * 0.75 * intensity);
	COLOR = vec4(col, 1.0);
}
