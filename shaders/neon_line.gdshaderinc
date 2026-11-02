// Emissive edge lines. One shared material; colour per object via instance uniform.
// See docs/specs/01-neon-look.md.
render_mode cull_disabled, specular_disabled;

#ifdef BAKED
// Static-batched variant: colour in vertex COLOR.rgb (linear).
varying vec3 v_baked;
#else
instance uniform vec4 line_color : source_color = vec4(1.0, 0.2, 0.9, 1.0);
#endif
uniform float energy : hint_range(0.0, 16.0) = 1.8;

void vertex() {
#ifdef BAKED
	v_baked = COLOR.rgb;
#endif
#ifdef VIEWMODEL
	// Squash depth toward the near plane so first-person models never clip
	// into walls (reverse-Z: depth = w at the near plane). Writing POSITION
	// disables Godot's built-in transform, so this lives in a separate shader.
	POSITION = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0));
	POSITION.z = mix(POSITION.w, POSITION.z, 0.05);
#endif
}

void fragment() {
	ALBEDO = vec3(0.0);
	ROUGHNESS = 1.0;
#ifdef BAKED
	EMISSION = v_baked * energy;
#else
	EMISSION = line_color.rgb * energy;
#endif
}
