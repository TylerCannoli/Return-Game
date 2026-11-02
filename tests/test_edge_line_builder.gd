extends GdUnitTestSuite
## EdgeLineBuilder feature-edge detection. See docs/specs/01-neon-look.md.


func test_box_has_12_feature_edges() -> void:
	var edges: PackedVector3Array = EdgeLineBuilder.find_feature_edges(BoxMesh.new())
	assert_int(edges.size() / 2).is_equal(12)


func test_plane_has_4_boundary_edges() -> void:
	var edges: PackedVector3Array = EdgeLineBuilder.find_feature_edges(PlaneMesh.new())
	assert_int(edges.size() / 2).is_equal(4)


func test_subdivided_box_still_only_outlines_corners() -> void:
	var box: BoxMesh = BoxMesh.new()
	box.subdivide_width = 3
	box.subdivide_height = 2
	var edges: PackedVector3Array = EdgeLineBuilder.find_feature_edges(box)
	# Edge segments get split by the subdivisions, but every segment lies on a box edge.
	for v: Vector3 in edges:
		var on_edges: int = int(is_equal_approx(absf(v.x), 0.5)) + int(is_equal_approx(absf(v.y), 0.5)) \
				+ int(is_equal_approx(absf(v.z), 0.5))
		assert_int(on_edges).is_greater_equal(2)


func test_line_mesh_has_geometry_per_edge() -> void:
	var mesh: ArrayMesh = EdgeLineBuilder.build_for_mesh(BoxMesh.new(), 0.02)
	# 12 prisms x (4 sides + 2 caps) x 2 triangles x 3 vertices
	assert_int(mesh.surface_get_array_len(0)).is_equal(12 * 6 * 2 * 3)


func test_empty_edges_give_empty_mesh() -> void:
	assert_int(EdgeLineBuilder.build_line_mesh(PackedVector3Array(), 0.02).get_surface_count()).is_equal(0)
