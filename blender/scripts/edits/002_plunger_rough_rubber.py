"""
Edit 002: plunger cup = rough, matte rubber (was too glossy).

Run once:
  blender -b --factory-startup --python blender/scripts/edits/002_plunger_rough_rubber.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402


def main():
    C.open_master()
    m = C.bpy.data.materials["M_PlungerRubber"]
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.30, 0.035, 0.03, 1)   # dull, slightly dark red
    bsdf.inputs["Roughness"].default_value = 0.92
    bsdf.inputs["Metallic"].default_value = 0.0
    # Low dielectric reflectance - rubber barely reflects (exported as KHR_materials_specular)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.2
    m.diffuse_color = (0.30, 0.035, 0.03, 1)
    C.log("M_PlungerRubber -> roughness 0.92, specular 0.2")

    C.save_master()
    C.export_gltf()


main()
