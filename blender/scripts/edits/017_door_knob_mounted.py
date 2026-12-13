"""
Edit 017: the fished-out door knob, mounted on the square spindle of the lock.
- Door_KnobMounted (chrome, extras initially_hidden, interactable square_spindle): neck over the spindle and
  a flattened knob, shown by the runtime once the player puts the knob on (door_knob: mounted).
Idempotent: rebuilt on every run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/017_door_knob_mounted.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402


def main():
    C.open_master()
    old = bpy.data.objects.get("Door_KnobMounted")
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)

    sp = C.obj("Door_SquareSpindle")
    pts = [sp.matrix_world @ Vector(c) for c in sp.bound_box]
    x0 = min(p.x for p in pts)                       # room side of the lock rose
    cy = sum(p.y for p in pts) / 8
    cz = sum(p.z for p in pts) / 8

    # profile (r, distance from the rose along +x): neck, then a flattened ball
    prof = [(0.0, 0.0), (0.011, 0.0), (0.009, 0.004), (0.008, 0.02), (0.012, 0.026)]
    ball_c, ball_rx, ball_r = 0.046, 0.019, 0.026
    for i in range(1, 17):
        a = -math.pi / 2 + math.pi * i / 16          # from the neck side round to the front
        r = ball_r * math.cos(a)
        if r < prof[-1][0] and a < 0:
            continue
        prof.append((max(r, 0.0) if i < 16 else 0.0, ball_c + ball_rx * math.sin(a)))
    segs = 40
    bm = bmesh.new()
    rings = []
    for r, d in prof:
        if r < 1e-6:
            rings.append([bm.verts.new((d, 0, 0))])
        else:
            rings.append([bm.verts.new((d, r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs)))
                          for k in range(segs)])
    for a, b in zip(rings, rings[1:]):
        for k in range(segs):
            j = (k + 1) % segs
            if len(a) == 1:
                bm.faces.new((a[0], b[k], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[k], a[j], b[0]))
            else:
                bm.faces.new((a[k], a[j], b[j], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.transform(Matrix.Translation((x0, cy, cz)))
    me = bpy.data.meshes.new("Door_KnobMounted")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials["M_Chrome"])
    o = bpy.data.objects.new("Door_KnobMounted", me)
    for c in sp.users_collection:
        c.objects.link(o)
    o["interactable"] = "square_spindle"
    o["initially_hidden"] = True
    C.smooth(o, angle=50)
    C.log("door knob mounted at x", round(x0, 3), "y", round(cy, 3), "z", round(cz, 3))
    C.save_master()
    C.export_gltf()


main()
