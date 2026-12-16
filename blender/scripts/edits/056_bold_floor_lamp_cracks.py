"""
Edit 056: floor and lamp cracks in the style of the sink cracks (the ones that read best): few long, bold
cracks, rarely branching - instead of a fine, busy web.
- Floor_Cracks (edit 019): mesh rebuilt in place, same impact point (found as the densest spot of the old
  mesh, where all branches start), 5 cracks 0.22-0.45 m, 4 mm (seen from standing height), 1.5 mm above the tiles, branch_p 0.15. Object, material, flags kept.
- LampBreak_Cracks (edit 052): mesh rebuilt in place from the hit point of edit 028, 6 cracks 0.13-0.28 m,
  3.4 mm, branch_p 0.15, clipped to the diffuser and the hole. No concentric rings any more.
Idempotent: fixed seeds; the floor impact point is stored on the object after the first run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/056_bold_floor_lamp_cracks.py
"""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import cracks as K  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.kdtree import KDTree  # noqa: E402

LAMP_HIT = Vector((0.57, 0.46, 0))       # edit 028
LAMP_PANEL = ((0.36, 0.21), (0.94, 0.79))
LAMP_HOLE_R = 0.022


def floor_origin(o):
    """Where the old star started: the spot with the most crack vertices around it (stored after run 1)."""
    if "crack_origin" in o.keys():
        return Vector(o["crack_origin"])
    pts = [o.matrix_world @ v.co for v in o.data.vertices]
    kd = KDTree(len(pts))
    for i, p in enumerate(pts):
        kd.insert(p, i)
    kd.balance()
    best = max(pts, key=lambda p: len(kd.find_range(p, 0.012)))
    o["crack_origin"] = list(best)
    return best


def replace_mesh(o, bm, world_to_local):
    me = bpy.data.meshes.new(o.name)
    bm.transform(world_to_local)
    bm.to_mesh(me)
    bm.free()
    for m in o.data.materials:
        me.materials.append(m)
    old = o.data
    o.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return me


def main():
    C.open_master()

    floor = C.obj("Floor_Cracks")
    p = floor_origin(floor)
    p = Vector((p.x, p.y, 0.0))
    bm = bmesh.new()
    K.star(bm, random.Random(56), p, Vector((0, 0, 1)), 5, (0.22, 0.45), 0.0040,
           clip=lambda q: not (0.004 < q.x < 1.296 and 0.004 < q.y < 1.296), lift=0.0015, branch_p=0.15)
    me = replace_mesh(floor, bm, floor.matrix_world.inverted())
    C.log("Floor_Cracks at", tuple(round(c, 3) for c in p), "faces", len(me.polygons))

    panel = C.obj("Lamp_Panel")
    lamp = C.obj("LampBreak_Cracks")
    bottom = min((panel.matrix_world @ v.co).z for v in panel.data.vertices)
    hit = Vector((LAMP_HIT.x, LAMP_HIT.y, bottom))
    (x0, y0), (x1, y1) = LAMP_PANEL

    def clip(q):
        return not (x0 + 0.004 < q.x < x1 - 0.004 and y0 + 0.004 < q.y < y1 - 0.004) \
            or (q - hit).length < LAMP_HOLE_R

    bm = bmesh.new()
    K.star(bm, random.Random(560), hit, Vector((0, 0, -1)), 6, (0.13, 0.28), 0.0034, clip=clip,
           lift=0.0012, branch_p=0.15)
    me = replace_mesh(lamp, bm, panel.matrix_world.inverted())   # child of the panel (edit 028)
    C.log("LampBreak_Cracks faces", len(me.polygons))
    C.save_master()
    C.export_gltf()


main()
