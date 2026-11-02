// Building-kit pieces (KitLibrary / StaticBatcher), drawn as MultiMeshes.
// One material for a piece's dark faces, glowing edge lines and glow parts.
// Vertex COLOR = mesh role x MultiMesh instance colour: the piece mesh stores
// faces as (0,0,0,0), lines as (1,1,1,0) and glow parts as (0,0,0,1), and the
// instance colour (linear) is the line colour, so COLOR.rgb is the line emission.
// INSTANCE_CUSTOM.rgb is the glow colour (linear, pre-scaled), weighted by COLOR.a.
// Lines are ribbons: both verts of an edge end sit on the edge, NORMAL holds the
// edge direction and UV = (side, end) in -1..1; the vertex shader turns them to
// face the camera in world space (constant width even on stretched strips).
// Faces match neon_face (base colour, roughness, specular). See docs/specs/14-building-kit.md.
shader_type spatial;
render_mode world_vertex_coords;

uniform vec3 base_color : source_color = vec3(0.012, 0.01, 0.018);
uniform float face_roughness : hint_range(0.0, 1.0) = 0.35;
uniform float energy : hint_range(0.0, 16.0) = 1.8;
uniform float line_half_width = 0.011;

varying vec3 v_emit;

void vertex() {
	v_emit = COLOR.rgb + INSTANCE_CUSTOM.rgb * COLOR.a;
	if (UV.x != 0.0) {
		vec3 dir = normalize(NORMAL);
		vec3 to_cam = normalize(CAMERA_POSITION_WORLD - VERTEX);
		vec3 side = cross(dir, to_cam);
		float sl = length(side);
		side = sl > 1e-4 ? side / sl : vec3(0.0);
		VERTEX += (side * UV.x + dir * UV.y) * line_half_width;
		NORMAL = to_cam;
	}
}

void fragment() {
	ALBEDO = base_color;
	ROUGHNESS = face_roughness;
	SPECULAR = 0.3;
	EMISSION = v_emit * energy;
}
