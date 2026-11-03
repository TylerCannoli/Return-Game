"""Height of the park's surrounding hills (pure Python, no deps).

Shared by tools/blender/build_park_terrain.py (the mesh) and tools/gen_park.py
(tree belt placement), so trees sit exactly on the ground.

The playable park inside the hedge (|x|, |z| < 50) stays flat at y = 0. Outside
it a grassy bank rises to 6-15 m, rolls a little, then falls back to 0 before
the skyline (|x|, |z| ~ 140), hiding the bottoms of the nearest buildings.
A flat road cut leaves the car park to the south (|x| < 10, z > 40).
"""
import math

EXTENT = 150.0  # the mesh covers -EXTENT..EXTENT
STEP = 5.0      # grid spacing (m): big facets, low-poly


def _hash(ix, iz):
    h = (ix * 374761393 + iz * 668265263 + 1013904223) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def _noise(x, z):
    ix, iz = math.floor(x), math.floor(z)
    fx, fz = x - ix, z - iz
    ux, uz = fx * fx * (3 - 2 * fx), fz * fz * (3 - 2 * fz)
    a, b = _hash(ix, iz), _hash(ix + 1, iz)
    c, d = _hash(ix, iz + 1), _hash(ix + 1, iz + 1)
    return (a + (b - a) * ux) * (1 - uz) + (c + (d - c) * ux) * uz


def _smooth(e0, e1, v):
    t = min(max((v - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def height(x, z):
    d = max(abs(x), abs(z))
    rise = _smooth(52.0, 88.0, d) * (1.0 - _smooth(118.0, 142.0, d))
    if rise <= 0.0:
        return 0.0
    n = 0.65 * _noise(x / 34.0, z / 34.0) + 0.35 * _noise(x / 13.0 + 7.3, z / 13.0 - 2.1)
    h = rise * (6.0 + 9.0 * n)
    if z > 40.0:  # the road out of the car park
        h *= _smooth(10.0, 24.0, abs(x))
    return h
