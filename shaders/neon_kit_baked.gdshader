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

global uniform vec4 neon_tiers; // readability grade, see neon_line.gdshaderinc
global uniform vec4 neon_fade;
#include "res://shaders/wall_grime.gdshaderinc"

varying vec3 v_emit;
varying vec3 v_wpos;
varying vec3 v_wnrm;

void vertex() {
	float arch = neon_tiers.x;
	if (neon_fade.w > 0.5) {
		float d = length(VERTEX - CAMERA_POSITION_WORLD);
		arch *= mix(1.0, neon_fade.z, smoothstep(neon_fade.x, neon_fade.y, d));
	}
	v_emit = COLOR.rgb * arch + INSTANCE_CUSTOM.rgb * COLOR.a * neon_tiers.z;
	v_wpos = VERTEX;
	v_wnrm = NORMAL;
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
	vec3 albedo = base_color;
	float rough = face_roughness;
	wall_grime(v_wpos, normalize(v_wnrm), albedo, rough);
	ALBEDO = albedo;
	ROUGHNESS = rough;
	SPECULAR = 0.3;
	EMISSION = v_emit * energy;
}
