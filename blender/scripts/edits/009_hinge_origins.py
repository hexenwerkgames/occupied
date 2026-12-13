"""
Edit 009: move the origins of the hinged lids onto their hinge line, so opening is a plain
rotation about the object's local axis (in any engine). Geometry stays where it is.
Also records the hinge as custom properties (hinge_axis, open_deg) for the runtime.

- Toilet_Lid: hinge at the back edge (towards the wall, +Y), rotates about X, opens upwards.
- TrashBin_Lid: hinge on the wall side (-X, pedal is on +X), rotates about Y.

Idempotent: can be re-run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/009_hinge_origins.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

bpy = C.bpy


def set_origin(o, world_point):
    """Move the object origin to world_point without moving the geometry."""
    local = o.matrix_world.inverted() @ Vector(world_point)
    o.data.transform(Matrix.Translation(-local))
    o.data.update()
    o.matrix_world = o.matrix_world @ Matrix.Translation(local)


def world_bbox(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return (Vector([min(p[i] for p in pts) for i in range(3)]),
            Vector([max(p[i] for p in pts) for i in range(3)]))


def main():
    C.open_master()

    lid = C.obj("Toilet_Lid")
    mn, mx = world_bbox(lid)
    set_origin(lid, ((mn.x + mx.x) / 2, mx.y, mn.z))
    lid["hinge_axis"] = "x"
    lid["open_deg"] = -92.0   # just past vertical would hit the wall
    C.log("Toilet_Lid hinge", tuple(round(v, 3) for v in lid.matrix_world.translation))

    blid = C.obj("TrashBin_Lid")
    mn, mx = world_bbox(blid)
    set_origin(blid, (mn.x, (mn.y + mx.y) / 2, mn.z))
    blid["hinge_axis"] = "y"
    blid["open_deg"] = -80.0  # wall behind the bin
    C.log("TrashBin_Lid hinge", tuple(round(v, 3) for v in blid.matrix_world.translation))

    C.save_master()
    C.export_gltf()


main()
