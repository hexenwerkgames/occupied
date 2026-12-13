"""
Edit 006: bake every remaining boolean cut into its mesh and re-shade smooth by angle.
Boolean faces inherit the cutter's shading, which bent the normals around cut edges
(e.g. dark wedges on the toilet paper roll's end faces). Cutters are deleted afterwards.

Idempotent: objects without boolean modifiers are skipped.
  blender -b --factory-startup --python blender/scripts/edits/006_apply_booleans_resmooth.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy


def main():
    C.open_master()
    cutters = set()
    for o in list(bpy.data.objects):
        if o.type != "MESH" or not any(m.type == "BOOLEAN" for m in o.modifiers):
            continue
        for m in o.modifiers:
            if m.type == "BOOLEAN" and m.object:
                cutters.add(m.object.name)
                try:
                    m.solver = "EXACT"
                except TypeError:
                    pass
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        for m in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        # clear old sharp marks / custom normals, then re-derive from geometry
        if "sharp_edge" in o.data.attributes:
            o.data.attributes.remove(o.data.attributes["sharp_edge"])
        try:
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        except RuntimeError:
            pass
        C.smooth(o, angle=40)
        C.log("baked booleans + resmoothed:", o.name)

    for name in cutters:
        c = bpy.data.objects.get(name)
        if c:
            bpy.data.objects.remove(c, do_unlink=True)
    C.log("removed cutters:", sorted(cutters))

    C.save_master()
    C.export_gltf()


main()
