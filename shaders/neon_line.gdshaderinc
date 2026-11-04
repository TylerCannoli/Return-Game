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
// Readability grade (docs/rendering.md section 4): per-tier brightness and distance fade.
// Defaults (tiers 1, fade off, vm 1) leave the look unchanged; ReadabilityGrade sets them per scene.
global uniform vec4 neon_tiers; // x architecture, y prop lines, z glow parts, w face panel lines
global uniform vec4 neon_fade;  // x near m, y far m, z multiplier at far, w on (0/1)
global uniform float neon_vm;   // first-person model brightness
#ifdef BAKED
varying float v_tier;
#endif

void vertex() {
#ifdef BAKED
	v_baked = COLOR.rgb;
	// COLOR.a marks the tier (StaticBatcher): 0 architecture, 0.5 prop lines, 1 glow.
	float a = COLOR.a;
	v_tier = a < 0.25 ? neon_tiers.x : (a < 0.75 ? neon_tiers.y : neon_tiers.z);
	if (neon_fade.w > 0.5 && a < 0.75) {
		float d = length((MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - CAMERA_POSITION_WORLD);
		v_tier *= mix(1.0, neon_fade.z, smoothstep(neon_fade.x, neon_fade.y, d));
	}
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
	EMISSION = v_baked * energy * v_tier;
#else
	EMISSION = line_color.rgb * energy;
#endif
#ifdef VIEWMODEL
	EMISSION *= neon_vm;
#endif
}
