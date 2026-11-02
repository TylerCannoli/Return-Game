// Character body: environment-style glowing panel lines over a soft inner
// glow, plus a rim. Lines are where the part's surface crosses evenly spaced
// planes in its own (object) space, so they follow the body as it moves.
// Weighted by the normal so surfaces parallel to a plane don't smear.
shader_type spatial;
render_mode specular_disabled;

instance uniform vec4 line_color : source_color = vec4(0.62, 1.0, 0.25, 1.0);
instance uniform float flash = 0.0;
uniform float fill_energy : hint_range(0.0, 2.0) = 0.16;
uniform float rim_energy : hint_range(0.0, 4.0) = 0.9;
uniform float rim_power : hint_range(0.5, 8.0) = 3.0;
uniform float line_energy : hint_range(0.0, 8.0) = 1.8;
uniform float spacing = 0.085;
uniform float line_width = 0.0045;

varying vec3 lp;
varying vec3 ln;

void vertex() {
	lp = VERTEX;
	ln = NORMAL;
}

float gridline(float v) {
	float d = abs(fract(v / spacing - 0.5) - 0.5) * spacing;
	float aa = fwidth(v);
	return 1.0 - smoothstep(line_width - aa, line_width + aa, d);
}

void fragment() {
	vec3 n = abs(normalize(ln));
	vec3 w = clamp(1.0 - n * n * 1.15, 0.0, 1.0);
	float g = max(max(gridline(lp.x) * w.x, gridline(lp.y) * w.y), gridline(lp.z) * w.z);
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), rim_power);
	vec3 c = line_color.rgb;
	ALBEDO = c * 0.03;
	ROUGHNESS = 0.35;
	EMISSION = c * (fill_energy + rim_energy * fres + line_energy * g) + vec3(flash * 3.0);
}
