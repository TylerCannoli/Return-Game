// Enemy body: glows from within, brighter at the silhouette (fresnel), flat-shaded
// facets. Opaque so it reflects in the SSR floor. See docs/specs/05-enemies.md.
shader_type spatial;
render_mode specular_disabled;

instance uniform vec4 line_color : source_color = vec4(1.0, 0.35, 0.1, 1.0);
instance uniform float flash = 0.0;
uniform float fill_energy : hint_range(0.0, 4.0) = 0.6;
uniform float rim_energy : hint_range(0.0, 8.0) = 1.6;
uniform float rim_power : hint_range(0.5, 8.0) = 2.5;

void fragment() {
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), rim_power);
	vec3 c = line_color.rgb;
	ALBEDO = c * 0.05;
	ROUGHNESS = 0.4;
	EMISSION = c * (fill_energy + rim_energy * fres) + vec3(flash * 3.0);
}
