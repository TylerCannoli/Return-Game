"""Placement API for Blender props (docs/specs/16-props.md), on top of neon_gen.

Usage (after neon_gen.init()):
    import neon_props
    neon_props.prop("Props", "bench", (x, 0, z), rot=(0, yaw, 0), color=GOLD)
    neon_props.tree("Trees", "pine", (x, 0, z), height=6.0, color=MINT, yaw=40)

Names are checked against assets/models/props/manifest.json (written by
tools/blender/build_props.py). Each call emits one NeonProp node (faces + lines,
2 draw calls). Forward (+Y in Blender) is -Z in Godot, so rot=(0, 180, 0) turns a
prop to face +Z.
"""
import json
from pathlib import Path

import neon_gen
from neon_gen import fmt, xf

MANIFEST_PATH = Path(__file__).resolve().parent.parent / "assets/models/props/manifest.json"
_MANIFEST = None
_EXT = {}  # id(Scene) -> {"prop": id, "tree": id}
COUNT = {"props": 0}


def manifest():
    """{name: entry} from the prop manifest (size, category, glow, collision)."""
    global _MANIFEST
    if _MANIFEST is None:
        _MANIFEST = {p["name"]: p for p in json.loads(MANIFEST_PATH.read_text())["props"]}
    return _MANIFEST


def _ext(kind):
    s = neon_gen.S
    ids = _EXT.setdefault(id(s), {})
    if kind not in ids:
        path = {"prop": "res://scenes/props/neon_prop.tscn", "tree": "res://scenes/props/tree.tscn"}[kind]
        ids[kind] = s.ext_res("PackedScene", path)
    return ids[kind]


def _camel(name):
    return "".join(w.capitalize() for w in name.split("_"))


def _color(c):
    return f"Color({fmt(c[:3])}, {c[3] if len(c) > 3 else 1})"


def _xf_scaled(pos, rot, scale):
    if scale == 1.0:
        return xf(pos, rot)
    m = neon_gen.basis_rows(*rot)
    vals = [m[i][j] * scale for i in range(3) for j in range(3)] + list(pos)
    return "Transform3D(" + ", ".join(f"{v:.6g}" for v in vals) + ")"


def prop(parent, name, pos, rot=(0, 0, 0), color=(1, 0.2, 0.9), glow=None, collide=None, thickness=None,
         panel=0.0, visible_range=0.0, node_name=None, dynamic=False, scale=1.0):
    """Places prop `name` at pos (base centre) with rot (degrees, YXZ like neon_gen.xf).
    glow: separate glow colour (default: same as color, merged into the line mesh).
    collide: None = the model's own setting (hanging props have none).
    scale: uniform scale (line thickness is kept in world space by NeonProp)."""
    if name not in manifest():
        raise KeyError(f"unknown prop '{name}' (see {MANIFEST_PATH})")
    props = {"transform": _xf_scaled(pos, rot, scale), "prop": f'"{name}"', "line_color": _color(color)}
    if glow is not None:
        props["glow_color"] = _color(glow)
    if collide is False:
        props["collide"] = "false"
    if thickness:
        props["line_thickness"] = thickness
    if panel:
        props["panel_lines"] = panel
    if visible_range:
        props["visible_range"] = visible_range
    COUNT["props"] += 1
    return neon_gen.S.node(node_name or _camel(name), parent=parent, instance=_ext("prop"), props=props,
                           groups=["dynamic"] if dynamic else None)


def tree(parent, species, pos, height=5.0, color=(0.5, 0.89, 0.77), yaw=0.0, node_name="Tree"):
    """A NeonTree (species pine/round/poplar), uniformly scaled to `height` metres."""
    if f"tree_{species}" not in manifest():
        raise KeyError(f"unknown tree species '{species}'")
    COUNT["props"] += 1
    return neon_gen.S.node(node_name, parent=parent, instance=_ext("tree"), props={
        "transform": xf(pos, (0, yaw, 0)), "species": f'"{species}"', "height": round(height, 2),
        "canopy_color": _color(color)})


def size(name):
    """(x, y, z) model size in Blender axes (x right, y forward, z up)."""
    return tuple(manifest()[name]["size"])
