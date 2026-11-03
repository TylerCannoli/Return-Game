// Glossy black floor with a world-space glowing grid: sidewalks and interiors (docs/rendering.md).
// Grid colour blends from colour_a to colour_b along world X (area palette).
//   variant 0: square grid     cells cell_size x cell_size*tile_aspect
//   variant 1: offset tiles    running bond: rows cell_size deep, tiles cell_size*tile_aspect long
//   variant 2: inset panels    big panels with a seam plus a brighter inset border inside each
//   variant 3: hex             hexagons cell_size across
//   variant 4: major/minor     bright major grid every cell_size, faint minor grid (minor_div)
// Lines are antialiased by coverage (floor_common), so distant grids don't moiré or brighten.
// Static (no TIME / world_time).
shader_type spatial;

#include "res://shaders/floor_common.gdshaderinc"

uniform vec3 base_color : source_color = vec3(0.006, 0.005, 0.01);
uniform vec4 line_color_a : source_color = vec4(1.0, 0.2, 0.9, 1.0);
uniform vec4 line_color_b : source_color = vec4(0.1, 0.75, 1.0, 1.0);
uniform float gradient_start_x = -5.0;
uniform float gradient_end_x = 5.0;
uniform float line_energy : hint_range(0.0, 16.0) = 0.7;
uniform float cell_size = 2.0;
uniform float line_width = 0.035; // metres
uniform float surface_roughness : hint_range(0.0, 1.0) = 0.04;
uniform float surface_specular : hint_range(0.0, 1.0) = 1.0;
uniform int variant : hint_range(0, 4) = 0;
uniform float tile_aspect = 1.0;        // variants 0/1: tile length along X / depth along Z
uniform float inset = 0.12;             // variant 2: inset border, fraction of the panel
uniform float minor_div = 4.0;          // variant 4: minor cells per major cell
uniform float minor_energy : hint_range(0.0, 1.0) = 0.22; // variant 4 minor lines / variant 2 seams
uniform float tile_variation : hint_range(0.0, 1.0) = 0.0;  // per-tile albedo/gloss variation
uniform float light_streak : hint_range(0.0, 1.0) = 0.25;   // lamp highlights stretched toward the viewer

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = world_pos.xz;
	float px = length(fwidth(wp)); // metres per pixel
	float line = 0.0;
	vec2 tile_id = vec2(0.0);
	if (variant == 1) {
		// Running bond: rows along X, every other row shifted half a tile.
		float depth = cell_size;
		float len = cell_size * tile_aspect;
		float rz = wp.y / depth;
		float row = floor(rz);
		float rx = wp.x / len + 0.5 * mod(row, 2.0);
		vec2 dd = fwidth(vec2(wp.x / len, rz));
		float lz = fc_line_d(rz, line_width / depth, dd.y);
		float lx = fc_line_d(rx, line_width / len, dd.x);
		line = max(lz, lx);
		tile_id = vec2(floor(rx), row);
	} else if (variant == 2) {
		vec2 q = wp / cell_size;
		float w = line_width / cell_size;
		float seams = max(fc_line(q.x, w), fc_line(q.y, w));
		vec2 f = fract(q);
		// Inset border: lines at inset and 1 - inset, only between them on the other axis.
		vec2 dd = fwidth(q);
		float bx = max(fc_line_d(q.x - inset, w, dd.x), fc_line_d(q.x + inset, w, dd.x));
		float bz = max(fc_line_d(q.y - inset, w, dd.y), fc_line_d(q.y + inset, w, dd.y));
		float mx = smoothstep(inset - w - 0.004, inset - w * 0.5, f.x) * smoothstep(1.0 - inset + w + 0.004, 1.0 - inset + w * 0.5, f.x);
		float mz = smoothstep(inset - w - 0.004, inset - w * 0.5, f.y) * smoothstep(1.0 - inset + w + 0.004, 1.0 - inset + w * 0.5, f.y);
		float border = max(bx * mz, bz * mx);
		line = max(seams * minor_energy * 2.0, border);
		tile_id = floor(q);
	} else if (variant == 3) {
		vec2 q = wp / cell_size;
		vec2 r = vec2(1.0, 1.7320508);
		vec2 h = r * 0.5;
		vec2 a = mod(q, r) - h;
		vec2 b = mod(q - h, r) - h;
		vec2 g = dot(a, a) < dot(b, b) ? a : b;
		vec2 ag = abs(g);
		float edge = 0.5 - max(dot(ag, normalize(r)), ag.x);
		line = fc_seam(edge * cell_size, line_width, px);
		tile_id = floor((q - g) * 10.0);
	} else if (variant == 4) {
		vec2 q = wp / cell_size;
		float major = max(fc_line(q.x, line_width / cell_size), fc_line(q.y, line_width / cell_size));
		vec2 m = q * minor_div;
		float mw = line_width * 0.6 * minor_div / cell_size;
		float minor = max(fc_line(m.x, mw), fc_line(m.y, mw));
		line = max(major, minor * minor_energy);
		tile_id = floor(q);
	} else {
		vec2 cell = vec2(cell_size * tile_aspect, cell_size);
		vec2 q = wp / cell;
		line = max(fc_line(q.x, line_width / cell.x), fc_line(q.y, line_width / cell.y));
		tile_id = floor(q);
	}

	float t = clamp((world_pos.x - gradient_start_x) / (gradient_end_x - gradient_start_x), 0.0, 1.0);
	vec3 grid_col = mix(line_color_a.rgb, line_color_b.rgb, t);
	float tv = (fc_hash(tile_id + 17.0) - 0.5) * tile_variation;

	ALBEDO = base_color * (1.0 + tv * 1.6);
	METALLIC = 0.0;
	SPECULAR = surface_specular;
	ROUGHNESS = fc_spec_aa(clamp(surface_roughness + tv * 0.08, 0.0, 1.0), px);
	EMISSION = grid_col * line_energy * line;
}

void light() {
	float ndl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0);
	DIFFUSE_LIGHT += ndl * ATTENUATION * LIGHT_COLOR / PI;
	SPECULAR_LIGHT += fc_floor_spec(NORMAL, VIEW, LIGHT, ROUGHNESS, light_streak, 0.08 * surface_specular, 0.14)
			* ATTENUATION * LIGHT_COLOR * SPECULAR_AMOUNT;
}
