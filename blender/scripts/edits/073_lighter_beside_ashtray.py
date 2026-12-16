"""
Edit 073: the lighter lay across the butts in the ashtray and cut into them. It now lies flat on its broad
side on the shelf, right next to the ashtray, turned a little. Only Ashtray_Lighter's transform changes
(mesh, props, interactable 'ashtray' are kept).

Run once (after 066):
  blender -b --factory-startup --python blender/scripts/edits/073_lighter_beside_ashtray.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
from mathutils import Matrix, Vector  # noqa: E402

GAP = 0.012              # between ashtray rim and lighter
YAW = math.radians(-70)  # long axis mostly along the shelf, a little askew


def bbox(o):
    ws = [o.matrix_world @ v.co for v in o.data.vertices]
    return (Vector((min(v.x for v in ws), min(v.y for v in ws), min(v.z for v in ws))),
            Vector((max(v.x for v in ws), max(v.y for v in ws), max(v.z for v in ws))))


def main():
    C.open_master()
    tray = C.obj("Ashtray")
    tmn, tmx = bbox(tray)
    centre = (tmn + tmx) / 2
    shelf_z = tmn.z
    lighter = C.obj("Ashtray_Lighter")
    # mesh stands at its origin, z up: lie it on its broad side (depth axis y -> up), then turn it
    rot = Matrix.Rotation(YAW, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X")
    lighter.matrix_world = rot
    bpy.context.view_layer.update()
    lmn, lmx = bbox(lighter)
    half_x = (lmx.x - lmn.x) / 2
    mid = (lmn + lmx) / 2
    target = Vector((tmx.x + GAP + half_x, centre.y - 0.01, 0))
    lighter.matrix_world = Matrix.Translation((target.x - mid.x, target.y - mid.y, shelf_z - lmn.z + 0.0003)) @ rot
    bpy.context.view_layer.update()
    lmn, lmx = bbox(lighter)
    C.log("ashtray", tuple(round(v, 3) for v in tmn), tuple(round(v, 3) for v in tmx))
    C.log("lighter", tuple(round(v, 3) for v in lmn), tuple(round(v, 3) for v in lmx))
    for o in bpy.data.objects:     # anything else on the shelf where the lighter now lies?
        if o.type != "MESH" or o.name.startswith(("Ashtray", "PreWall", "Wall")) or not o.visible_get():
            continue
        mn, mx = bbox(o)
        if mn.x < lmx.x and mx.x > lmn.x and mn.y < lmx.y and mx.y > lmn.y and mn.z < lmx.z and mx.z > lmn.z:
            C.log("overlaps:", o.name)
    C.save_master()
    C.export_gltf()


main()
