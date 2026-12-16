"""
Edit 059: the damaged ceiling lamp hangs from one edge instead of tilting about its centre.
Lamp_Panel's origin (= runtime hinge, edit 019: hinge_axis y, open_deg 4) sat in the middle, so the east half
rose 2 cm into the ceiling and the cracks (1.2 mm below the diffuser) stuck out where the ceiling cut the
panel. The origin moves to the panel's lower east edge: that edge stays put, the west edge drops ~4 cm.
Mesh and children keep their world placement. LampBreak_Cracks are rebuilt with a small margin again (edit
058 had widened it as a stopgap).
Idempotent.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/059_lamp_hinge_edge.py
"""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
from mathutils import Matrix, Vector  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def edit_057():
    spec = importlib.util.spec_from_file_location("edit_057", os.path.join(HERE, "057_tile_break_cracks.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    C.open_master()
    panel = C.obj("Lamp_Panel")
    ws = [panel.matrix_world @ v.co for v in panel.data.vertices]
    x1 = max(w.x for w in ws)
    y = (min(w.y for w in ws) + max(w.y for w in ws)) / 2
    z0 = min(w.z for w in ws)
    pivot = Vector((x1, y, z0))
    kids = {c: c.matrix_world.copy() for c in panel.children}
    old = panel.matrix_world.copy()
    shift = old.inverted() @ pivot                      # new origin in the old local frame
    panel.data.transform(Matrix.Translation(-shift))
    panel.matrix_world = old @ Matrix.Translation(shift)
    bpy.context.view_layer.update()
    for c, mw in kids.items():
        c.matrix_world = mw
    C.log("Lamp_Panel origin ->", tuple(round(v, 3) for v in panel.matrix_world.translation))

    e57 = edit_057()
    e57.LAMP_JOINT = 0.012
    e57.lamp()
    C.save_master()
    C.export_gltf()


main()
