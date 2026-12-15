"""
Edit 039: the sink basin gets a squarer plan (rounded rectangle instead of an ellipse), so it matches the
rectangular outer shape. The basin vertices of Sink_pre019 (the intact sink every later edit starts from)
are moved radially in plan: the old ellipse becomes a superellipse with the same half axes (exponent
N_FRONT at the front corners, N_BACK at the tap side); the depth still follows the same profile. The middle
of the basin (drain, the lower walls where mirror shards come to rest) stays: the change fades in between
RHO_KEEP and RHO_FULL.
Idempotent: the original is kept as mesh 'Sink_pre039' (fake user) and every run starts from it.

Run once, then re-run 019 (Sink, chunk and cracks are rebuilt from Sink_pre019) and 023 (sink break):
  blender -b --factory-startup --python blender/scripts/edits/039_sink_basin_square.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
from mathutils import Vector  # noqa: E402

CENTRE = Vector((1.105, 0.425))   # basin centre (world plan)
HALF = (0.1187, 0.1682)           # half axes of the old elliptic basin at the rim (x, y)
Z_RANGE = (0.745, 0.851)          # basin floor .. rim top (the rim edge ring lies at 0.85); rho picks the basin
N_FRONT, N_BACK = 6.0, 3.4        # superellipse exponents (2 = old ellipse); back = towards the wall (+x)
RHO_KEEP = 0.50                   # inside this (normalized) radius nothing moves
RHO_FULL = 0.95                   # from here on the full squarer shape


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def square_factor(u, v):
    """Radial factor that takes the ellipse of radius rho to the superellipse of radius rho."""
    c = abs(u) / math.hypot(u, v)
    s = abs(v) / math.hypot(u, v)
    w = 0.5 + 0.5 * (u / math.hypot(u, v))          # 0 at the front, 1 at the wall
    n = N_FRONT + (N_BACK - N_FRONT) * smoothstep(0.0, 1.0, w)
    return 1.0 / (c ** n + s ** n) ** (1.0 / n)


def main():
    C.open_master()
    sink = C.obj("Sink")
    src = bpy.data.meshes.get("Sink_pre039")
    if src is None:
        src = bpy.data.meshes["Sink_pre019"].copy()
        src.name = "Sink_pre039"
        src.use_fake_user = True
    me = src.copy()
    mw, inv = sink.matrix_world, sink.matrix_world.inverted()
    moved, max_shift = 0, 0.0
    for v in me.vertices:
        p = mw @ v.co
        if not Z_RANGE[0] < p.z < Z_RANGE[1]:
            continue
        u, w = (p.x - CENTRE.x) / HALF[0], (p.y - CENTRE.y) / HALF[1]
        rho = math.hypot(u, w)
        if rho < RHO_KEEP or rho > 1.02:
            continue
        k = 1.0 + (square_factor(u, w) - 1.0) * smoothstep(RHO_KEEP, RHO_FULL, rho)
        q = Vector((CENTRE.x + (p.x - CENTRE.x) * k, CENTRE.y + (p.y - CENTRE.y) * k, p.z))
        max_shift = max(max_shift, (q - p).length)
        v.co = inv @ q
        moved += 1
    if "custom_normal" in me.attributes:          # stale after moving vertices
        me.attributes.remove(me.attributes["custom_normal"])
    old = bpy.data.meshes["Sink_pre019"]
    fake = old.use_fake_user
    old.name = "Sink_pre019_old"
    old.use_fake_user = False
    me.name = "Sink_pre019"
    me.use_fake_user = fake
    if old.users == 0:
        bpy.data.meshes.remove(old)
    C.log("basin verts moved", moved, "max shift", round(max_shift, 4))
    soap = bpy.data.objects.get("Soap")
    if soap is not None:
        inside = 0
        for v in soap.data.vertices:
            p = soap.matrix_world @ v.co
            u, w = (p.x - CENTRE.x) / HALF[0], (p.y - CENTRE.y) / HALF[1]
            if math.hypot(u, w) < 1e-6:
                continue
            if math.hypot(u, w) < square_factor(u, w):
                inside += 1
        C.log("soap verts over the basin:", inside, "of", len(soap.data.vertices))
    C.save_master()
    C.export_gltf()


main()
