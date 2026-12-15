"""
Edit 040: the tile cracks of the soap's ricochet (SoapShot_Crack_<i>, edit 021) become jagged like split
ceramic (shared generator cracks.py, same as 019 and 036). Only the meshes are replaced in place: objects,
pivots and appear animations of edit 021 stay, so 021 (which would rebuild the whole flight and needs 036
re-run after it) does not have to run again. 021 itself now uses the same generator.
Impact points, normals and tile cells are read from edit 021's constants.
Idempotent: always regenerates from a fixed seed.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/040_jagged_tile_cracks.py
"""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import cracks as K  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix  # noqa: E402

SRC_021 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "021_soap_ricochet.py")


def edit_021_constants():
    src = open(SRC_021, encoding="utf-8").read()
    src = src[:src.rindex("\nmain()")]          # definitions only, no run
    ns = {"__file__": SRC_021, "__name__": "edit_021"}
    exec(compile(src, SRC_021, "exec"), ns)
    return ns["IMPACTS"], ns["frame_basis"]


def main():
    C.open_master()
    impacts, frame_basis = edit_021_constants()
    rnd = random.Random(40)
    for i, (p, n, cell) in enumerate(impacts):
        o = bpy.data.objects.get(f"SoapShot_Crack_{i}")
        if o is None or cell is None:
            continue
        crater = bpy.data.objects.get(f"SoapShot_Crater_{i}")
        crater_r = max(v.co.length for v in crater.data.vertices) if crater else 0.012
        _, _, to2d = frame_basis(n)
        (a0, b0), (a1, b1) = cell

        def clip(q, a0=a0, b0=b0, a1=a1, b1=b1, p=p, r=crater_r):
            a, b = to2d(q)
            return not (a0 + 0.003 < a < a1 - 0.003 and b0 + 0.003 < b < b1 - 0.003) or (q - p).length < r * 0.8

        bm = bmesh.new()
        K.star(bm, rnd, p, n, rnd.randint(5, 7), (0.07, 0.16), 0.0017, clip=clip)
        bm.transform(Matrix.Translation(-p))      # pivot at the impact point (edit 021)
        bm.to_mesh(o.data)
        bm.free()
        C.log(o.name, "faces", len(o.data.polygons))
    C.save_master()
    C.export_gltf()


main()
