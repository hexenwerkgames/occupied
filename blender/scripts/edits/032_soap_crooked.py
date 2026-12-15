"""
Edit 032: the soap on the sink lies crooked instead of neatly square to the wall.
- Soap: moved to the rim behind the tap on the free side (CENTRE_XY) - the mirror fall (edit 013) leaves
  two glass pieces on the other side where it used to lie - and turned ANGLE_DEG about the vertical axis,
  so its long side faces the basin cut-out, a bit askew. It stays flat on the rim.
  Re-run 023 afterwards: its falling soap copy starts from this pose.
Idempotent: stores the applied angle on the object and only turns by the difference; the centre is absolute.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/032_soap_crooked.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

from mathutils import Matrix, Vector  # noqa: E402

ANGLE_DEG = -30                # long side towards the basin cut-out (which lies to the front-left here)
CENTRE_XY = (1.246, 0.571)     # free rim between tap and the rounded corner, clear of the squarer basin (039)


def centre(o):
    pts = [o.matrix_world @ v.co for v in o.data.vertices]
    return sum(pts, Vector()) / len(pts)


def main():
    C.open_master()
    soap = C.obj("Soap")
    for k in ("crooked_shift_y",):        # from an earlier version of this edit
        if k in soap:
            del soap[k]
    done = soap.get("crooked_deg", 0.0)
    c = centre(soap)
    soap.matrix_world = (Matrix.Translation(c) @ Matrix.Rotation(math.radians(ANGLE_DEG - done), 4, "Z")
                         @ Matrix.Translation(-c) @ soap.matrix_world)
    soap["crooked_deg"] = float(ANGLE_DEG)
    c = centre(soap)
    soap.matrix_world = Matrix.Translation((CENTRE_XY[0] - c.x, CENTRE_XY[1] - c.y, 0)) @ soap.matrix_world
    pts = [soap.matrix_world @ v.co for v in soap.data.vertices]
    C.log("soap bounds", [round(min(p[i] for p in pts), 3) for i in range(3)],
          [round(max(p[i] for p in pts), 3) for i in range(3)])
    C.save_master()
    C.export_gltf()


main()
