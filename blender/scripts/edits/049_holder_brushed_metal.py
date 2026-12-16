"""
Edit 049: the paper holder shone exactly like the mirror shards (both near-white polished metal). It gets its own
darker, brushed steel; faucet, screws and spring rod stay chrome.
- M_HolderMetal (new): base 0.5, metallic 1, roughness 0.32.
- Assigned to every M_Chrome slot of: PaperHolder_Plate, _ArmL, _ArmR, _Fallen, _FallenRest,
  Door_HolderMounted, Use_HolderWedge.
Idempotent.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/049_holder_brushed_metal.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy

OBJECTS = ["PaperHolder_Plate", "PaperHolder_ArmL", "PaperHolder_ArmR", "PaperHolder_Fallen",
           "PaperHolder_FallenRest", "Door_HolderMounted", "Use_HolderWedge"]


def holder_material():
    m = bpy.data.materials.get("M_HolderMetal") or bpy.data.materials.new("M_HolderMetal")
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (0.5, 0.5, 0.51, 1.0)
    p.inputs["Metallic"].default_value = 1.0
    p.inputs["Roughness"].default_value = 0.32
    return m


def main():
    C.open_master()
    mat = holder_material()
    chrome = bpy.data.materials["M_Chrome"]
    for n in OBJECTS:
        o = C.obj(n)
        for i, slot in enumerate(o.data.materials):
            if slot == chrome:
                o.data.materials[i] = mat
        C.log(n, [m.name for m in o.data.materials if m])
    C.save_master()
    C.export_gltf()


main()
