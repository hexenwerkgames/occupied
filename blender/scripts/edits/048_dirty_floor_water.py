"""
Edit 048: the flood on the floor looked light and milky (pale blue-white base, alpha 0.42). It is toilet
overflow and mop-bucket grime: darker, murky grey-brown, a bit more opaque, still glossy.
- M_FloorWater (Floor_Water, Floor_WaterToilet): base colour, alpha, roughness.
Idempotent.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/048_dirty_floor_water.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy

BASE = (0.13, 0.12, 0.085, 1.0)   # murky grey-brown
ALPHA = 0.6
ROUGHNESS = 0.06


def main():
    C.open_master()
    m = bpy.data.materials["M_FloorWater"]
    p = C.principled(m)
    p.inputs["Base Color"].default_value = BASE
    p.inputs["Alpha"].default_value = ALPHA
    p.inputs["Roughness"].default_value = ROUGHNESS
    C.log("M_FloorWater", BASE, ALPHA, ROUGHNESS)
    C.save_master()
    C.export_gltf()


main()
