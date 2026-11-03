"""Builds the faceted hills around the park (tools/park_terrain.py) as a GLB.

Run (headless):
  blender -b --factory-startup --python tools/blender/build_park_terrain.py -- assets/models/world/park_terrain.glb

The object is named "Terrain-col", so Godot imports it with a static trimesh
collider. Only cells that rise off the ground are kept (the flat park and the
road use their own floors). Flat shaded, no material: gen_park applies the
matte grass (neon_paving pattern 3). Blender: Z up (Godot Y).
"""
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from park_terrain import EXTENT, STEP, height  # noqa: E402


def main():
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "park_terrain.glb"
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    n = int(2 * EXTENT / STEP)
    bm = bmesh.new()
    verts = {}

    def vert(i, j):
        if (i, j) not in verts:
            x, gz = -EXTENT + i * STEP, -EXTENT + j * STEP
            # Godot (x, y, z) -> Blender (x, -z, y) with export_yup.
            verts[(i, j)] = bm.verts.new((x, -gz, height(x, gz)))
        return verts[(i, j)]

    for i in range(n):
        for j in range(n):
            corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            hs = [height(-EXTENT + a * STEP, -EXTENT + b * STEP) for a, b in corners]
            if max(hs) < 0.01:
                continue
            v = [vert(a, b) for a, b in corners]
            # Alternate the diagonal for a less regular facet pattern.
            if (i + j) % 2:
                bm.faces.new((v[0], v[1], v[2]))
                bm.faces.new((v[0], v[2], v[3]))
            else:
                bm.faces.new((v[0], v[1], v[3]))
                bm.faces.new((v[1], v[2], v[3]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Normals must point up (+Z in Blender).
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    me = bpy.data.meshes.new("Terrain")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    o = bpy.data.objects.new("Terrain-col", me)
    bpy.context.collection.objects.link(o)
    print("terrain faces", len(me.polygons))
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE")
    print("exported", out)


main()
