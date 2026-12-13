"""
Edit 007: chrome fittings glossy and bright; mirror frame becomes chrome (was dark brushed steel).
Affects faucet, drain ring, flush plate, paper holder, door handle, mirror frame.

Idempotent.
  blender -b --factory-startup --python blender/scripts/edits/007_shiny_chrome.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy


def main():
    C.open_master()
    chrome = bpy.data.materials["M_Chrome"]
    b = C.principled(chrome)
    b.inputs["Base Color"].default_value = (0.95, 0.95, 0.95, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.05
    chrome.diffuse_color = (0.95, 0.95, 0.95, 1)

    frame = C.obj("Mirror_Frame")
    frame.data.materials.clear()
    frame.data.materials.append(chrome)
    C.log("M_Chrome roughness 0.05; Mirror_Frame -> M_Chrome")

    C.save_master()
    C.export_gltf()


main()
