// Bright silhouette outline (inverted hull): the mesh pushed out along its
// normals, back faces only, drawn as pure light. Used as a next_pass on the
// character body so the outline is the brightest thing and the inside stays dim.
// Width grows with distance so the outline stays readable far away.
shader_type spatial;
render_mode cull_front, unshaded, specular_disabled;

instance uniform vec4 line_color : source_color = vec4(0.62, 1.0, 0.25, 1.0);
instance uniform float flash = 0.0;
uniform float width = 0.009;          // metres at close range
uniform float width_per_metre = 0.0011;
uniform float max_width = 0.04;
uniform float energy : hint_range(0.0, 8.0) = 3.6;

void vertex() {
	float dist = length((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz);
	VERTEX += normalize(NORMAL) * min(width + dist * width_per_metre, max_width);
}

void fragment() {
	ALBEDO = line_color.rgb * energy + vec3(flash * 3.0);
}
