"""
Edit 060: the water standing in the sink was almost invisible - pale blue-white (M_Water, shared with the
stream) over white porcelain. Sink_Water gets its own M_SinkWater: a darker grey-blue that tints the basin
like a body of water, a little more opaque, glossy so it mirrors the room. The stream keeps M_Water.
Idempotent.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/060_sink_water_visible.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
COLOUR = (0.30, 0.40, 0.46)
ALPHA = 0.62


def main():
    C.open_master()
    m = bpy.data.materials.get("M_SinkWater") or bpy.data.materials["M_Water"].copy()
    m.name = "M_SinkWater"
    b = C.principled(m)
    b.inputs["Base Color"].default_value = (*COLOUR, 1)
    b.inputs["Alpha"].default_value = ALPHA
    b.inputs["Roughness"].default_value = 0.02
    o = C.obj("Sink_Water")
    o.data.materials.clear()
    o.data.materials.append(m)
    C.log("Sink_Water ->", m.name)
    C.save_master()
    C.export_gltf()


main()
