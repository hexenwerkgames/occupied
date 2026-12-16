"""
Edit 071: the bin lid is a hollow pressed cap instead of a solid disc: thin top, rolled edge, a skirt all
round that overlaps the bin rim. Seen open from below it shows the hollow inside and its edge.
Object, origin, transform and props of TrashBin_Lid are kept; only its mesh is replaced (lathe profile).

Run once:
  blender -b --factory-startup --python blender/scripts/edits/071_bin_lid_hollow.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

CENTRE = Vector((0.18, 0.18))
SEGS = 64
DROP = 0.0115
# (radius, z) world profile from the top centre round the edge into the hollow: wall 2.5 mm
T = 0.0025
PROFILE = [
    (0.0, 0.4265), (0.100, 0.4262), (0.118, 0.4250), (0.125, 0.4230), (0.1285, 0.4195), (0.1295, 0.4150),
    (0.1295, 0.4020), (0.1290, 0.3995),                                  # skirt, rolled lip
    (0.1265, 0.3995), (0.1295 - T, 0.4020),                              # inside of the lip
    (0.1295 - T, 0.4150), (0.1285 - T, 0.4185), (0.125 - T, 0.4210), (0.118 - T * 0.6, 0.4228),
    (0.100, 0.4237), (0.0, 0.4240),
]


def main():
    C.open_master()
    lid = C.obj("TrashBin_Lid")
    global PROFILE
    # the underside of the top rests on the bin rim (z 0.40), the skirt reaches down over it
    PROFILE = [(r, z - DROP) for r, z in PROFILE]
    inv = lid.matrix_world.inverted()
    bm = bmesh.new()
    rings = []
    for k in range(SEGS):
        a = 2 * math.pi * k / SEGS
        ring = []
        for r, z in PROFILE:
            if r == 0.0:
                ring.append(None)
                continue
            ring.append(bm.verts.new(inv @ Vector((CENTRE.x + math.cos(a) * r, CENTRE.y + math.sin(a) * r, z))))
        rings.append(ring)
    top_c = bm.verts.new(inv @ Vector((CENTRE.x, CENTRE.y, PROFILE[0][1])))
    bot_c = bm.verts.new(inv @ Vector((CENTRE.x, CENTRE.y, PROFILE[-1][1])))
    n = len(PROFILE)
    for k in range(SEGS):
        a, b = rings[k], rings[(k + 1) % SEGS]
        bm.faces.new((top_c, b[1], a[1]))
        for i in range(1, n - 2):
            bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
        bm.faces.new((bot_c, a[n - 2], b[n - 2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    old = lid.data
    me = bpy.data.meshes.new("TrashBin_Lid")
    bm.to_mesh(me)
    bm.free()
    for m in old.materials:
        me.materials.append(m)
    lid.data = me
    for p in me.polygons:
        p.use_smooth = True
    for mod in [m for m in lid.modifiers if m.type == "BEVEL"]:
        lid.modifiers.remove(mod)        # the profile has its own rounded edge
    C.smooth(lid, 40)
    if old.users == 0:
        bpy.data.meshes.remove(old)
    C.log("lid rebuilt, verts", len(me.vertices))
    C.save_master()
    C.export_gltf()


main()
