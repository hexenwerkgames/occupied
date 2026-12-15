"""
Edit 035: the plunger cup is a hollow rubber bell instead of a closed flattened ball.
- Plunger_Cup and ToiletPlunger_Cup (edit 016's copy): new mesh, same object transforms. Lathed profile:
  half-dome bell (open at the bottom, rounded rim, 4 mm wall) with a collar on top that the stick
  goes into. Same footprint (0.14 m) and height (0.10 m) as before, so the stick and the coin underneath
  stay where they are. Smooth shaded, material M_PlungerRubber.
Idempotent: the meshes are rebuilt on every run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/035_plunger_cup_hollow.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402

R = 0.07           # outer radius at the rim
Z_RIM = -0.05      # local: rim on the floor
DOME_H = 0.068     # height of the bell
WALL = 0.004
NECK_R = 0.017     # collar around the stick (stick radius 0.012)
Z_TOP = 0.05
SEGS = 48


def profile():
    """(r, z) from the outer rim up over the dome and collar, across the top, then down the inside."""
    outer = []
    n = 16
    t_neck = math.acos(NECK_R / R)
    for i in range(n + 1):
        t = t_neck * i / n
        outer.append((R * math.cos(t), Z_RIM + DOME_H * math.sin(t)))
    z_neck = outer[-1][1]
    outer += [(NECK_R, z_neck + (Z_TOP - z_neck) * k) for k in (0.4, 0.8)]
    outer += [(NECK_R * 0.92, Z_TOP), (0.0, Z_TOP)]
    inner = []
    ri, hi = R - WALL, DOME_H - WALL
    t_in = math.acos((NECK_R - WALL) / ri)
    for i in range(n, -1, -1):
        t = t_in * i / n
        inner.append((ri * math.cos(t), Z_RIM + hi * math.sin(t)))
    inner = [(0.0, inner[0][1] + 0.002)] + inner
    # rounded rim: two points around the lip between inner and outer edge
    lip = [(R - WALL * 0.15, Z_RIM - 0.0006), (R - WALL * 0.85, Z_RIM - 0.0006)]
    # outer goes rim -> axis (top), inner goes axis -> rim: one closed loop rim-out-top-in-lip
    return outer + inner + lip


def lathe():
    bm = bmesh.new()
    prof = profile()
    rings = []
    for r, z in prof:
        if r < 1e-6:
            rings.append(bm.verts.new((0, 0, z)))
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * k / SEGS), r * math.sin(2 * math.pi * k / SEGS), z))
                          for k in range(SEGS)])
    m = len(rings)
    for i in range(m):
        a, b = rings[i], rings[(i + 1) % m]
        if isinstance(a, list) and isinstance(b, list):
            for k in range(SEGS):
                bm.faces.new((a[k], a[(k + 1) % SEGS], b[(k + 1) % SEGS], b[k]))
        elif isinstance(a, list):
            for k in range(SEGS):
                bm.faces.new((a[k], a[(k + 1) % SEGS], b))
        elif isinstance(b, list):
            for k in range(SEGS):
                bm.faces.new((a, b[(k + 1) % SEGS], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def main():
    C.open_master()
    for name in ("Plunger_Cup", "ToiletPlunger_Cup"):
        o = C.obj(name)
        mats = list(o.data.materials)
        bm = lathe()
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for mat in mats:
            me.materials.append(mat)
        for p in me.polygons:
            p.use_smooth = True
        old = o.data
        o.data = me
        if old.users == 0:
            bpy.data.meshes.remove(old)
        C.log(name, len(me.vertices), "verts")
    C.save_master()
    C.export_gltf()


main()
