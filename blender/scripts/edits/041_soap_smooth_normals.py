"""
Edit 041: the soap showed hard shading seams (most visible on the soap stuck in the wall): an 8-vertex box
with a 3-segment bevel and smooth shading averages the normals of the big flat faces into the rounded
edges. Bevel with harden_normals (flat faces stay flat, the rounding carries the curve) and 4 segments;
stale sharp edges cleared.
Applies to Soap, SoapShot_Soap (edit 036 copies Soap's modifiers) and Soap_SinkFall (edit 023 copies Soap),
so re-running 036 or 023 keeps it as long as Soap has it.
Idempotent.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/041_soap_smooth_normals.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
NAMES = ("Soap", "SoapShot_Soap", "Soap_SinkFall")


def main():
    C.open_master()
    for name in NAMES:
        o = bpy.data.objects.get(name)
        if o is None:
            continue
        me = o.data
        if "sharp_edge" in me.attributes:
            me.attributes.remove(me.attributes["sharp_edge"])
        for p in me.polygons:
            p.use_smooth = True
        for m in o.modifiers:
            if m.type == "BEVEL":
                m.segments = 4
                m.harden_normals = True
        C.log(name, [(m.type, m.segments, m.harden_normals) for m in o.modifiers if m.type == "BEVEL"])
    C.save_master()
    C.export_gltf()


main()
