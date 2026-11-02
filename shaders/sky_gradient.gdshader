// Daylight sky (park only): warm sunset gradient with a soft sun disc.
shader_type sky;

uniform vec3 top_color : source_color = vec3(0.13, 0.08, 0.28);
uniform vec3 horizon_color : source_color = vec3(1.0, 0.58, 0.4);
uniform vec3 glow_color : source_color = vec3(1.0, 0.82, 0.5);
uniform vec3 ground_color : source_color = vec3(0.05, 0.035, 0.07);
uniform vec3 sun_direction = vec3(0.35, 0.16, -0.92);
uniform vec3 sun_color : source_color = vec3(1.0, 0.93, 0.78);
uniform float energy = 1.0;

void sky() {
	vec3 d = normalize(EYEDIR);
	float y = d.y;
	vec3 c;
	if (y >= 0.0) {
		c = mix(horizon_color, top_color, smoothstep(0.0, 0.55, y));
		c = mix(c, glow_color, (1.0 - smoothstep(0.0, 0.12, y)) * 0.6);
	} else {
		c = mix(horizon_color, ground_color, smoothstep(0.0, 0.15, -y));
	}
	float s = dot(d, normalize(sun_direction));
	c += sun_color * (smoothstep(0.9985, 0.9993, s) * 3.0 + pow(max(s, 0.0), 48.0) * 0.5);
	COLOR = c * energy;
}
