"""
Edit 027: the bin pedal breaks off when it is stepped on (the lid still flies open).
- TrashBin_PedalBroken: copy of TrashBin_Pedal lying flat on the floor beside the bin, turned a little,
  initially_hidden, interactable 'trash_pedal'. The runtime hides TrashBin_Pedal and shows this one.
Idempotent: removes and rebuilds its own object.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/027_pedal_broken.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
from mathutils import Matrix, Vector  # noqa: E402

NAME = "TrashBin_PedalBroken"
SPOT = Vector((0.43, 0.12))     # floor, east of the bin, clear of the shards and the crouch spot
YAW = math.radians(-38)
TILT = math.radians(4)          # one end rests on its stub


def main():
    C.open_master()
    old = bpy.data.objects.get(NAME)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    src = C.obj("TrashBin_Pedal")
    me = src.data.copy()
    me.name = NAME
    me.transform(src.matrix_world)
    pts = [Vector(v.co) for v in me.vertices]
    centre = sum(pts, Vector()) / len(pts)
    me.transform(Matrix.Rotation(YAW, 4, "Z") @ Matrix.Rotation(TILT, 4, "X") @ Matrix.Translation(-centre))
    low = min(v.co.z for v in me.vertices)
    o = bpy.data.objects.new(NAME, me)
    o.location = (SPOT.x, SPOT.y, -low + 0.0005)
    for c in src.users_collection:
        c.objects.link(o)
    o["initially_hidden"] = True
    o["interactable"] = "trash_pedal"
    C.log(NAME, "at", tuple(round(v, 3) for v in o.location))
    C.save_master()
    C.export_gltf()


main()
